"""Audit sampled non-adjacent mesh regions of the fullbody preview in Blender."""
import json
import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

out=Path(sys.argv[-1])
scene=bpy.context.scene
scene.render.fps=24
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.fps=24
bpy.ops.import_scene.gltf(filepath=str(out/'motion.glb'))
scene.frame_start=0
scene.frame_end=119
scene.frame_set(0)
o,=[obj for obj in scene.objects if obj.type=='MESH' and obj.find_armature()]
rig=o.find_armature()
if len(rig.data.bones)!=19 or tuple(rig.animation_data.action.frame_range)!=(0.,120.):
    raise ValueError('Unexpected skeleton or clip')
m=o.data
def xyz(mesh):
    v=np.empty((len(mesh.vertices),3),'f')
    mesh.vertices.foreach_get('co',v.ravel())
    return v

rest=xyz(m)
height=np.ptp(rest[:,2])
tri=np.empty((len(m.loop_triangles),3),'i')
m.loop_triangles.foreach_get('vertices',tri.ravel())
edges=np.empty((len(m.edges),2),'i')
m.edges.foreach_get('vertices',edges.ravel())
i,j=edges.T
length=np.linalg.norm(rest[i]-rest[j],axis=1)
valid=length>height*.0005
i,j,length=i[valid],j[valid],length[valid]
groups=[g.name for g in o.vertex_groups]
primary=np.array([max(v.groups,key=lambda g:g.weight).group for v in m.vertices])
regions={'head':['Head'],'trunk':['Chest','Spine','Pelvis']}
for side in ['L','R']:
    regions['arm'+side]=['Forearm.'+side,'Hand.'+side]
    regions['leg'+side]=[b+'.'+side for b in ['Thigh','Shin','Foot','Toe']]
pairs=[('legL','legR'),('armL','armR'),('head','trunk')]
for side in ['L','R']:
    pairs.extend([('arm'+side,k) for k in ['trunk','head','legL','legR']])
faces={}
for name,names in regions.items():
    member=np.isin(primary,[groups.index(n) for n in names])
    faces[name]=tri[member[tri].all(1)]
    if len(faces[name])==0:raise ValueError('Empty region: '+name)


frozen = {}
if (out/'labels.npz').is_file():
    with np.load(out/'labels.npz', allow_pickle=False) as labels:
        expected = labels['position'][:,[0,2,1]] * [1,-1,1]
        if rest.shape != expected.shape or not np.allclose(rest,expected,atol=1e-6):
            raise ValueError('Cannot align pre-conditioning labels with Blender import')
        fixed = labels['labels']
    for name,names in regions.items():
        member=np.isin(fixed,[groups.index(n) for n in names])
        frozen[name]=tri[member[tri].all(1)]
        if not len(frozen[name]):
            raise ValueError('Empty original region: '+name)


def bounds(p):
    return p.min(1),p.max(1)


def overlaps(v,first,second,faces,boxes):
    # Cull only when axis-aligned bounds exclude intersection.
    a,b=faces[first],faces[second]
    lo,hi=boxes[first]
    left,right=boxes[second]
    low,high=np.maximum(lo,left),np.minimum(hi,right)
    if np.any(low>high):return 0
    trees=[]
    for region in (a,b):
        p=v[region]
        keep=np.ones(len(p),bool)
        for axis in range(3):
            vals=p[:,:,axis]
            keep&=(vals.max(1)>=low[axis])&(vals.min(1)<=high[axis])
        if not keep.any():return 0
        ids,remap=np.unique(region[keep],return_inverse=True)
        trees.append(BVHTree.FromPolygons(v[ids].tolist(),remap.reshape(-1,3).tolist(),all_triangles=True))
    return len(trees[0].overlap(trees[1]))

ids={k:np.unique(f) for k,f in faces.items()}
fixed_ids={k:np.unique(f) for k,f in frozen.items()}
# The generated clip holds three closures for three frames each.
# Check the evaluated mesh, not the value of the animation channel.
closed_frames = {start + offset for start in (23, 63, 98) for offset in range(3)}


def closure_gaps(scene):
    deps = bpy.context.evaluated_depsgraph_get()
    gaps = {}
    for side in ("L", "R"):
        inv = scene.objects["Eye." + side].matrix_world.inverted()
        margins = []
        for prefix in ("UpperLid.", "LowerLid."):
            obj = scene.objects[prefix + side].evaluated_get(deps)
            points = xyz(obj.data)
            # Our exported strips start with the shared margin. Fail
            # closed if an importer changed the expected grid order.
            if len(points) != 29 * 97 or not np.all(np.diff(points[:97, 0]) > 0):
                raise ValueError("Unsupported lid topology")
            transform = np.asarray(inv @ obj.matrix_world)
            margins.append(points[:97] @ transform[:3, :3].T + transform[:3, 3])
        width = np.linalg.norm(margins[0][0] - margins[0][-1])
        delta = np.linalg.norm(margins[0] - margins[1], axis=1)
        if not np.isfinite(delta).all() or not width > 0:
            raise ValueError("Invalid lid geometry")
        gaps[side] = float(delta.max() / width)
    return gaps


def eye_test(scene):
    # Test the actual triangulated surfaces, including the interpolated
    # shape keys, in eye-local coordinates. Body tests deliberately keep
    # the original 11 pairs and the independently preserved regions.
    deps=bpy.context.evaluated_depsgraph_get()
    def tree(obj,matrix):
        mesh=obj.evaluated_get(deps).data
        return BVHTree.FromPolygons([matrix @ point.co for point in mesh.vertices],
                                   [tuple(f.vertices) for f in mesh.polygons],all_triangles=True)
    counts={}
    for side in ("L","R"):
        ball=scene.objects["Eye."+side]
        inv=ball.matrix_world.inverted()
        globe=tree(ball,inv@ball.matrix_world)
        for prefix in ("UpperLid.","LowerLid."):
            lid=scene.objects[prefix+side]
            counts[lid.name]=len(globe.overlap(tree(lid,inv@lid.matrix_world)))
    return counts


# Surface blink uses the existing skin. Compare the actual deformed patch
# against all nearby triangles including hair and brow. UV splits at one
# rest point count as adjacent, never weld points that merely approach.
blink = m.shape_keys.key_blocks.get("Blink") if m.shape_keys else None
if blink is not None:
    target = np.empty_like(rest)
    blink.data.foreach_get("co",target.ravel())
    moving = (target != rest).any(1)
    if not moving.any() or not np.isfinite(target).all():
        raise ValueError("Empty surface blink")
    active = moving[tri].any(1)
    _, point_ids = np.unique(rest,axis=0,return_inverse=True)
    welded = point_ids.ravel()[tri]


def blink_contacts(v):
    moving_points = v[moving]
    low, high = moving_points.min(0), moving_points.max(0)
    keep = np.ones(len(tri),bool)
    for axis in range(3):
        selected = np.flatnonzero(keep)
        values = v[tri[selected],axis]
        keep[selected] = (values.min(1)<=high[axis]) & (values.max(1)>=low[axis])
    idx, remap = np.unique(tri[keep],return_inverse=True)
    tree = BVHTree.FromPolygons(v[idx].tolist(),remap.reshape(-1,3).tolist(),all_triangles=True)
    local, changed = welded[keep], active[keep]
    return sum(1 for a,b in tree.overlap(tree)
               if a<b and (changed[a] or changed[b]) and not set(local[a]).intersection(local[b]))


has_eyes = any(obj.name.startswith(("Eye.","UpperLid.","LowerLid.")) for obj in scene.objects)
rows=[]
for frame in range(121):
    scene.frame_set(frame)
    v=xyz(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
    if not np.isfinite(v).all():raise ValueError("Nonfinite geometry")
    boxes={name:(v[index].min(0),v[index].max(0)) for name,index in ids.items()}
    counts={a+'_'+b:overlaps(v,a,b,faces,boxes) for a,b in pairs}
    fixed_counts={}
    if frozen:
        fixed_boxes={name:(v[index].min(0),v[index].max(0)) for name,index in fixed_ids.items()}
        fixed_counts={a+'_'+b:overlaps(v,a,b,frozen,fixed_boxes) for a,b in pairs}
    ratio=np.linalg.norm(v[i]-v[j],axis=1)/length
    shift=np.linalg.norm(v-rest,axis=1)/height
    rows.append(dict(frame=frame,contacts=counts,peak_motion=float(shift.max()),
        doubled_edges=int((ratio>2).sum()),max_edge_ratio=float(ratio.max()),
        max_extension=float(((ratio-1)*length).max()/height),
        floor=float((v[:,2].min()-rest[:,2].min())/height)))
    if frozen:
        rows[-1]['baseline_contacts']=fixed_counts
        rows[-1]['eye_contacts']=eye_test(scene) if has_eyes else {}
        if has_eyes and frame in closed_frames:
            rows[-1]["lid_gap_ratio"] = closure_gaps(scene)
    if blink is not None:
        rows[-1].update(blink_weight=float(blink.value), blink_intersections=blink_contacts(v))
    if frame%10==0:print(frame,counts,rows[-1]['doubled_edges'],flush=True)
summary=dict(samples=len(rows),pairs=len(pairs),triangles={k:len(v) for k,v in faces.items()},
    tested_triangles=sum(map(len,faces.values())),total_triangles=len(tri),
    collision_frames=sum(any(row['contacts'].values()) for row in rows[:-1]),
    max_extension=max(row['max_extension'] for row in rows),
    peak_doubled_edges=max(row['doubled_edges'] for row in rows),
    rest=rows[0]['peak_motion'],loop=rows[-1]['peak_motion'])
if frozen:
    summary['baseline_collision_frames']=sum(any(row['baseline_contacts'].values()) for row in rows[:-1])
    summary['eye_collision_frames']=sum(any(row['eye_contacts'].values()) for row in rows) if has_eyes else None
    if has_eyes:
        gaps = [max(row["lid_gap_ratio"].values()) for row in rows if "lid_gap_ratio" in row]
        summary["closure_samples"] = len(gaps)
        summary["max_lid_gap_ratio"] = max(gaps)
    summary['baseline_triangles']={k:len(v) for k,v in frozen.items()}
if blink is not None:
    weights = np.array([r["blink_weight"] for r in rows])
    expected = np.zeros(121)
    for start in (23,63,98):
        expected[start-2:start+7] = (0,.45,1,1,1,.78,.41,.13,0)
    summary.update(blink_samples=len(rows),
        blink_closed_samples=sum(bool(abs(w-1)<1e-5) for w in weights),
        blink_restored=bool(np.allclose(weights,expected,atol=1e-6)),
        blink_intersection_frames=sum(bool(r["blink_intersections"]) for r in rows))
(out/'audit.json').write_text(json.dumps(dict(summary=summary,frames=rows),indent=2))
if max(summary['rest'],summary['loop'])>1e-5:raise ValueError('Rest mismatch')
