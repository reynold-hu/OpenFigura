"""Blender batch repair for a skinned humanoid. Writes a new review candidate."""
import bpy
import bmesh
import json
import sys
from pathlib import Path


def clean_junctions(bm, scale):
    """Remove only ambiguous face junctions on the disposable candidate."""
    before = len(bm.faces)
    for _ in range(8):
        vertices = {v for e in bm.edges if len(e.link_faces)>2 for v in e.verts}
        vertices.update(v for v in bm.verts if v.is_boundary and
                        sum(e.is_boundary for e in v.link_edges)>2)
        if not vertices:
            break
        bmesh.ops.delete(bm,geom=list(vertices),context="VERTS")
    # An isolated triangle cannot be closed by adding a duplicate face.
    islands = []
    visited = set()
    for e in bm.edges:
        if not e.is_boundary or e.link_faces[0] in visited:
            continue
        component = {e.link_faces[0]}
        queue = list(component)
        while queue and len(component)<=3:
            face = queue.pop()
            for edge in face.edges:
                for neighbor in edge.link_faces:
                    if neighbor not in component:
                        component.add(neighbor)
                        queue.append(neighbor)
        visited.update(component)
        if len(component)<=3 and max(edge.calc_length() for f in component for edge in f.edges) < .01 * scale:
            islands.extend(component)
    if islands:
        bmesh.ops.delete(bm,geom=islands,context="FACES")
    loose = [e for e in bm.edges if not e.link_faces]
    if loose:
        bmesh.ops.delete(bm,geom=loose,context="EDGES")
    if len(bm.faces) < .94*before:
        raise ValueError("Ambiguous junctions exceed repair budget")
    return before-len(bm.faces)


def grid_patch(bm, ring, verts):
    """Select opposite rails with minimal cross-gap cost for Blender grid_fill."""
    import numpy as np
    n = len(ring)
    if n < 12 or n % 2:
        return []
    xyz = np.array([v.co[:] for v in verts])
    # Fit the rail ends to each other instead of using an arbitrary seam index.
    half = n//2
    width = max(2, min(half//3, round(half*.1)))
    if half*width > 100000:
        raise ValueError("Boundary exceeds local grid budget")
    candidates = np.arange(half)[:,None]
    steps = np.arange(0, half-width+1, max(1,half//64))
    gap = xyz[candidates+steps] - xyz[(candidates-width-steps)%n]
    cost = (gap*gap).sum(axis=2)
    offset = int((cost.mean(axis=1)+cost.max(axis=1)).argmin())
    loop = ring[offset:]+ring[:offset]
    rails = loop[:half-width] + loop[half:n-width]
    donor = next(iter(rails[0].link_faces))
    return bmesh.ops.grid_fill(bm, edges=rails, mat_nr=donor.material_index,
                               use_smooth=True, use_interp_simple=True)["faces"]


def close_rings(bm, edges):
    """Fill simple boundary cycles with rails, retaining fans for short loops."""
    grid = []
    pending = set(edges)
    caps = []
    uv = bm.loops.layers.uv.active
    while pending:
        first = min(pending, key=lambda e: e.index)
        pending.remove(first)
        ring = [first]
        v = first.verts[1]
        while v != first.verts[0]:
            more = [e for e in v.link_edges if e in pending]
            if len(more)!=1:
                break
            edge = more[0]
            pending.remove(edge)
            ring.append(edge)
            v = edge.other_vert(v)
        if v != first.verts[0] or len(ring)<3:
            continue
        verts = [e.verts[0] if e.verts[0] in ring[i-1].verts else e.verts[1] for i,e in enumerate(ring)]
        if len(set(verts))!=len(verts):
            continue
        if len(verts)>=13 and len(verts)%2:
            j = max(range(len(ring)), key=lambda j:ring[j].calc_length())
            e = ring[j]
            start = verts[j]
            segment, extra = bmesh.utils.edge_split(e,start,.5)
            verts.insert(j+1,extra)
            ring[j:j+1] = [segment,e] if start in segment.verts else [e,segment]
        patch = grid_patch(bm, ring, verts)
        if patch:
            grid.extend(patch)
            continue
        try:
            face = bm.faces.new(verts)
        except ValueError:
            continue
        if face.normal.length==0:
            face.normal_update()
        if uv:
            # The original ring may span many atlas islands. Use a nearby
            # face as a temporary swatch until an actual rebake.
            donor = next(f for f in first.link_faces if f!=face)
            sample = donor.loops[0][uv].uv.copy()
            for loop in face.loops:
                loop[uv].uv = sample
        face.material_index = next(f for f in first.link_faces if f!=face).material_index
        caps.append(face)
    return caps, grid


def transfer_surface(bm, obj, caps, edge_verts, weights, zone, groups):
    """Project from nearby original surface within each separated region."""
    import numpy as np
    from mathutils.kdtree import KDTree
    uv = bm.loops.layers.uv.active
    if not caps or not uv or len(obj.data.materials) != 1:
        return False
    base = obj.data.materials[0]
    if not base or not base.node_tree:
        return False
    source = next((l.from_node.image for l in base.node_tree.links
                   if l.to_socket.name=="Base Color" and l.from_node.type=="TEX_IMAGE"),None)
    if not source:
        return False
    pixels = np.empty(source.size[0]*source.size[1]*4,dtype=np.float32)
    source.pixels.foreach_get(pixels)
    pixels = pixels.reshape(source.size[1],source.size[0],4)
    new = set(caps)
    samples = {}
    # Only use original UVs, never interpolate coordinates across atlas islands.
    for v in edge_verts:
        loops = [l for l in v.link_loops if l.face not in new]
        if loops:
            x,y = loops[0][uv].uv
            rgb = pixels[int(y*len(pixels))%len(pixels),int(x*pixels.shape[1])%pixels.shape[1],:3]
            samples.setdefault(v[zone],[]).append((v,rgb))
    fields = {}
    for label, rows in samples.items():
        tree = KDTree(len(rows))
        for i,(v,_) in enumerate(rows):
            tree.insert(v.co,i)
        tree.balance()
        fields[label] = tree,rows
    colors = {}
    for v in {v for f in caps for v in f.verts}:
        if v[zone] not in fields:
            raise ValueError("No donor region for patch")
        tree,rows = fields[v[zone]]
        near = tree.find_n(v.co,min(12,len(rows)))
        colors[v] = np.median([rows[i][1] for _,i,_ in near],axis=0)
        if v not in edge_verts:
            blend = {}
            for _,i,dist in near:
                for k,b in rows[i][0][weights].items():
                    if k in groups and b>0:
                        blend[k] = blend.get(k,0.) + b/max(dist,1e-7)
            total = sum(blend.values())
            if not total:
                raise ValueError("No weighted donor for patch")
            v[weights].clear()
            for k,b in blend.items():
                v[weights][k]=b/total
    # A separate packed, padded atlas keeps existing texture bytes intact.
    import math
    side = math.ceil(math.sqrt(len(caps)))
    size = side*6
    atlas = np.ones((size,size,4),dtype=np.float32)
    for idx,f in enumerate(caps):
        x,y = idx%side*6,idx//side*6
        atlas[y:y+6,x:x+6,:3] = np.mean([colors[v] for v in f.verts],axis=0)
        for j,l in enumerate(f.loops):
            dx,dy = ((2,2),(4,2),(4,4),(2,4))[j]
            l[uv].uv = ((x+dx)/size,(y+dy)/size)
    im = bpy.data.images.new("Repair diffuse",width=size,height=size,float_buffer=True)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(atlas.ravel())
    im.update()
    im.pack()
    mat = bpy.data.materials.new("Repair surface")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = im
    shader = next(n for n in nodes if n.type=="BSDF_PRINCIPLED")
    mat.node_tree.links.new(tex.outputs["Color"],shader.inputs["Base Color"])
    shader.inputs["Roughness"].default_value = .65
    obj.data.materials.append(mat)
    for f in caps:
        f.material_index = len(obj.data.materials)-1
    return True


def fit_sides(bm, obj, rig, roots, zone):
    """Separate paired, hanging arms from trunk in a rig-relative frame.

    Use opposing surface envelopes below the shoulder, leaving raised or
    asymmetric rigs untouched. Preserve the hand silhouette by translating
    whole cross-sections instead of compressing fingers.
    """
    import numpy as np
    if (len(roots)!=2 or roots[0].parent is None or roots[1].parent is None or
            not all("arm" in root.name.lower() for root in roots)):
        return {"applied":False}
    matrix = obj.matrix_world.inverted() @ rig.matrix_world
    heads = np.array([tuple(matrix @ b.head_local) for b in roots])
    limbs = np.array([tuple(matrix @ b.tail_local) for b in roots])-heads
    span = np.linalg.norm(heads[1]-heads[0])
    if span<=1e-8 or np.min(np.linalg.norm(limbs,axis=1))<1e-8:
        return {"applied":False}
    right = (heads[1]-heads[0])/span
    down = limbs.mean(axis=0)
    down -= right*down.dot(right)
    if np.linalg.norm(down)<1e-8:
        return {"applied":False}
    down /= np.linalg.norm(down)
    if np.min(limbs@down/np.linalg.norm(limbs,axis=1))<.86:
        return {"applied":False}
    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    pos = (np.array([v.co[:] for v in bm.verts])-heads.mean(axis=0))/span
    region = np.array([v[zone] for v in bm.verts])
    depth = pos@down
    report = []
    for label,sign in [(1,-1),(2,1)]:
        lateral = (pos@right)*sign
        arm = region==label
        trunk = (region==0)&(lateral>0)
        if not arm.any() or not trunk.any():
            continue
        length = np.quantile(depth[arm],.995)
        if not 1.1<length<4:
            continue
        levels = np.linspace(.04*length,length,48)
        conflicts = []
        limits = []
        for z in levels:
            band = abs(depth-z)<.028*length
            xs = lateral[band&arm]
            ys = lateral[band&trunk]
            if min(len(xs),len(ys))<10:
                conflicts.append(0.)
                limits.append(.5)
                continue
            low = np.quantile(xs,.005)
            high = np.quantile(ys,.995)
            conflicts.append(np.clip(high-low+.035,0,.19))
            limits.append(high)
        def profile(samples):
            kernel = np.array([1,2,3,4,3,2,1])/16
            smoothed = np.convolve(np.pad(samples,3,mode="edge"),kernel,mode="valid")
            return np.interp(depth,levels,smoothed)
        taper = np.clip((depth/length-.06)/.25,0,1)
        taper *= np.clip((1.13-depth/length)/.13,0,1)
        overlap = profile(conflicts)*taper
        outer = profile(limits)
        share = np.clip((depth/length-.56)*3,0,1)
        shrink = overlap*(.55-.43*share)
        move = arm*(overlap-shrink) - trunk*shrink*np.clip((lateral-outer+.23)/.23,0,1)
        for idx in np.flatnonzero(abs(move)>1e-7):
            v = bm.verts[int(idx)]
            v.co = tuple(np.array(v.co[:])+right*(move[idx]*span*sign))
        report.append(dict(root=roots[label-1].name, peak_offset=float(abs(move).max()*span)))
    return {"applied":bool(report),"sides":report}


def fair_patch(bm, caps, scale):
    """Relax local folds without allowing isolated fans to drag the main surface."""
    for v in [v for v in bm.verts if not v.is_manifold and v.link_edges]:
        bmesh.utils.vert_separate(v, [])
    loose = [v for v in bm.verts if not v.link_edges]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    patch = {v for f in caps for v in f.verts}
    fringe = set(patch)
    for _ in range(4):
        fringe.update(w for v in list(fringe) for e in v.link_edges for w in e.verts)
    original = {v:v.co.copy() for v in fringe}
    verts = list(fringe)
    for _ in range(18):
        bmesh.ops.smooth_vert(bm, verts=verts, factor=.65,
                              use_axis_x=True,use_axis_y=True,use_axis_z=True)
    for v,co in original.items():
        delta = v.co-co
        local = min(((original.get(e.other_vert(v),e.other_vert(v).co)-co).length
                     for e in v.link_edges),default=0.)
        limit = min(scale*(.005 if v in patch else .001), local*.28)
        if delta.length>limit:
            v.co = co+delta.normalized()*limit
    return len(loose)


def smooth_sibling_weights(bm, weights, groups):
    """Regularize shared proximal leg weights without changing the motion."""
    siblings = [i for i,b in groups.items() if b and b.use_deform and
                b.name.rsplit(":",1)[-1].lower() in ("leftupleg","rightupleg")]
    if len(siblings)!=2:
        return 0
    a,b=siblings
    if groups[a].parent != groups[b].parent:
        return 0
    def pair(v):
        w = v[weights]
        return w.get(a,0.),w.get(b,0.)
    shared = [v for v in bm.verts if min(pair(v))>.06 and v.link_edges]
    for _ in range(16):
        updates = []
        for v in shared:
            x,y = pair(v)
            near = [pair(e.other_vert(v)) for e in v.link_edges]
            total = sum(u+w for u,w in near)
            if total:
                factor = min(1.,(min(x,y)-.06)/.2)
                target = (x+y)*sum(u for u,_ in near)/total
                updates.append((v,x+factor*(target-x),x+y))
        for v,x,total in updates:
            v[weights][a] = x
            v[weights][b] = total-x
    return len(shared)


def repair(obj, rig, roots, *, preserve_shape=False):
    groups = {g.index: rig.data.bones.get(g.name) for g in obj.vertex_groups}
    labels = {}
    for idx, bone in groups.items():
        if bone and bone.use_deform:
            labels[idx] = next((i for i, root in enumerate(roots, 1)
                                if root == bone or root in bone.parent_recursive), 0)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    weights = bm.verts.layers.deform.active
    if weights is None or obj.data.shape_keys:
        raise ValueError("Expected a weighted mesh without shape keys")
    scale = max(obj.dimensions) / max(obj.scale)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=scale * 1e-6)
    if not roots or any(parent in roots for root in roots for parent in root.parent_recursive):
        raise ValueError("Expected disjoint bone subtrees")
    before = dict(boundary=sum(e.is_boundary for e in bm.edges),
                  multi_face=sum(len(e.link_faces)>2 for e in bm.edges))
    zone = bm.verts.layers.int.new("repair_region")
    for v in bm.verts:
        w = v[weights]
        scores = [0.] * (len(roots)+1)
        for i, value in w.items():
            if i in labels:
                scores[labels[i]] += value
        v[zone] = scores.index(max(scores))
    for _ in range(5):
        changes = []
        for v in bm.verts:
            counts = [0] * (len(roots)+1)
            for e in v.link_edges:
                counts[e.other_vert(v)[zone]] += 1
            if max(counts) > len(v.link_edges)/2:
                changes.append((v, counts.index(max(counts))))
        for v, label in changes:
            v[zone] = label
    regions = bm.faces.layers.int.new("region")
    for f in bm.faces:
        values = [v[zone] for v in f.verts]
        f[regions] = max(values,key=values.count)
    seam = [e for e in bm.edges if len({f[regions] for f in e.link_faces})>1]
    if not seam:
        raise ValueError("No shared region found")
    prev = {e for e in bm.edges if e.is_boundary}
    bmesh.ops.split_edges(bm, edges=seam)
    removed = clean_junctions(bm, scale)
    edges = {e for e in bm.edges if e.is_boundary and e not in prev}
    for v in bm.verts:
        if v.link_faces:
            v[zone] = v.link_faces[0][regions]
    # Finish a cycle interrupted by an existing boundary, leaving unrelated holes alone.
    pending = list(edges)
    while pending:
        for v in pending.pop().verts:
            for edge in v.link_edges:
                if edge.is_boundary and edge not in edges:
                    edges.add(edge)
                    pending.append(edge)
    for v in bm.verts:
        w = v[weights]
        for i in list(w.keys()):
            if i in labels and labels[i] != v[zone]:
                del w[i]
        total = sum(w[i] for i in w.keys() if i in labels)
        if total:
            for i in w.keys():
                if i in labels:
                    w[i] /= total
        else:
            candidates = [e.other_vert(v) for e in v.link_edges]
            scores = [(b,i) for u in candidates for i,b in u[weights].items()
                      if labels.get(i)==v[zone]]
            if not scores:
                pos = rig.matrix_world.inverted() @ obj.matrix_world @ v.co
                scores = [(-(pos-groups[i].head_local).length,i) for i in labels if labels[i]==v[zone]]
            w[max(scores)[1]]=1.
    # Smooth along original edges only. A cap hub links distant joints.
    bm.verts.index_update()
    bm.to_mesh(obj.data)
    obj.data.update()
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.object.vertex_group_smooth(group_select_mode="BONE_DEFORM", factor=.9, repeat=14)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="BONE_DEFORM",lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    if len(obj.data.vertices)!=len(bm.verts):
        raise ValueError("Topology changed while smoothing")
    for v in bm.verts:
        source = obj.data.vertices[v.index]
        if (source.co-v.co).length > 1e-7:
            raise ValueError("Vertex order changed while smoothing")
        w = v[weights]
        w.clear()
        for item in source.groups:
            w[item.group]=item.weight
    bm.edges.index_update()
    edge_verts = {v for e in edges for v in e.verts}
    new, grid = close_rings(bm, edges)
    caps = (bmesh.ops.poke(bm, faces=new)["faces"] if new else []) + grid
    print("grid",len(grid), "fans",len(new),flush=True)
    for f in caps:
        f.smooth = True
    if caps:
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    boundary = {v for f in caps for v in f.verts}
    if boundary:
        for _ in range(2):
            bmesh.ops.smooth_vert(bm, verts=list(boundary), factor=.5,
                                  use_axis_x=True, use_axis_y=True, use_axis_z=True)
    result = dict(split_edges=len(seam), cap_faces=len(caps), open_edges=sum(e.is_boundary for e in edges),
                  total_boundary_edges=sum(e.is_boundary for e in bm.edges),
                  multi_face_edges=sum(len(e.link_faces)>2 for e in bm.edges))
    result["before_split"] = before
    result["removed_faces"] = removed
    result["grid_faces"] = len(grid)
    result["patch_atlas"] = transfer_surface(bm,obj,caps,edge_verts,weights,zone,labels)
    result["orphan_vertices"] = fair_patch(bm,caps,scale)
    frozen = bm.verts.layers.int.new("before_leg_smooth")
    for v in bm.verts:
        w = v[weights]
        v[frozen] = max(w.keys(),key=w.get) if w else -1
    result["shared_vertices"] = smooth_sibling_weights(bm,weights,groups)
    result["nonmanifold_vertices"] = sum(not v.is_manifold for v in bm.verts)
    result["max_valence"] = max(len(v.link_edges) for v in bm.verts)
    result["invalid_weight_count"] = sum(
        not abs(sum(b for i,b in v[weights].items() if i in labels)-1.) < 1e-4
        for v in bm.verts)
    if result["invalid_weight_count"]:
        raise ValueError("Invalid deform weights on repair candidate")
    result["fit"] = ({"applied": False, "reason": "locked rest silhouette"}
                     if preserve_shape else fit_sides(bm,obj,rig,roots,zone))
    result["requires_rebake"] = bool(caps)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return result


if __name__ == "__main__":
    out, *names = sys.argv[sys.argv.index("--")+1:]
    if "--preserve-shape" in names:
        names.remove("--preserve-shape")
    dest = Path(out).resolve()
    dest.mkdir()
    obj, = [m for m in bpy.context.scene.objects if m.type=="MESH" and m.find_armature()]
    rig = obj.find_armature()
    roots = [rig.data.bones[n] for n in names]
    report = repair(obj,rig,roots, preserve_shape="--preserve-shape" in sys.argv)
    report.update(visual_approval="pending", collision_checked=False,
                  status="rejected" if report["total_boundary_edges"] or report["multi_face_edges"] or report["nonmanifold_vertices"] else "review")
    (dest/"report.json").write_text(json.dumps(report,indent=2))
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/"candidate.blend"))
