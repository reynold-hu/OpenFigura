"""Offline garment dynamics for ring-cut MPFB clothing. No clip or pose labels."""
# Workflow adapted from blender-skills cloth-sim (357fc8f), see BLENDER_SKILLS_LICENSE.
import sys
import json
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

scene = bpy.context.scene
rig, = [o for o in scene.objects if o.type == 'ARMATURE']
body, = [o for o in scene.objects if o.type == 'MESH' and o.vertex_groups.get('body')]
out = Path(sys.argv[-1])


def positions(mesh):
    v = np.empty((len(mesh.vertices),3), dtype='f')
    mesh.vertices.foreach_get('co', v.ravel())
    return v.astype(float)


def cut(o, n):
    """Grade the pattern, open the front coat vent or two shirt side vents."""
    mesh = o.data
    rows = positions(mesh).reshape(-1,n,3)
    center = rows.mean(axis=1,keepdims=True)
    length = len(rows)
    if o.name in ('Coat', 'Shirt'):
        coat = o.name == 'Coat'
        start = 7 if coat else 6
        flare = np.clip((np.arange(length)-start)/(length-start-1),0,1)
        rows += (rows-center)*(.025+.14*flare[:,None,None])
        rows[:,:,2] -= .014*flare[:,None]
        # Redistribute closely spaced hip rings over the panel length.
        if coat:
            rows[7:,:,2] = np.linspace(rows[7,:,2], rows[-1,:,2], length-7)
        vents = [0] if coat else [n//4, 3*n//4]
        # Flute the free panels, tapering to zero at the seam apex.
        rows += (rows-center)*(.035*flare[:,None,None]*np.cos(np.arange(n)*16*np.pi/n)[None,:,None])
        mesh.vertices.foreach_set('co',rows.astype('f').ravel())
        bm = bmesh.new()
        bm.from_mesh(mesh)
        seam = [e for e in bm.edges if abs(e.verts[0].index-e.verts[1].index)==n
                and min(v.index for v in e.verts)//n >= start
                and e.verts[0].index%n in vents]
        if len(seam) != len(vents)*(length-start-1):
            raise ValueError('Unexpected pattern topology')
        bmesh.ops.split_edges(bm,edges=seam)
        bm.to_mesh(mesh)
        bm.free()
    elif o.name.startswith(('Trouser','Sleeve')):
        # Add ease around flexion zones, keep cuff size.
        ease = .025+.09*np.exp(-((np.arange(length)-5)/2.3)**2)
        rows += (rows-center)*ease[:,None,None]
        mesh.vertices.foreach_set('co',rows.astype('f').ravel())
    mesh.update()


class Panel:
    def __init__(self,o,n):
        self.obj = o
        self.n = n
        cut(o,n)
        mesh = o.data
        self.rest = positions(mesh)
        self.weights = np.zeros((len(self.rest),len(o.vertex_groups)))
        for v in mesh.vertices:
            for g in v.groups:
                self.weights[v.index,g.group] = g.weight
        if not np.allclose(self.weights.sum(axis=1),1,atol=1e-4):
            raise ValueError(o.name)
        # Structural edges and both shear diagonals.
        pairs = [tuple(e.vertices) for e in mesh.edges]
        for p in mesh.polygons:
            a,b,c,d = p.vertices
            pairs.extend([(a,c),(b,d)])
        self.i,self.j = np.array(pairs).T
        self.length = np.linalg.norm(self.rest[self.j]-self.rest[self.i],axis=1)
        self.degree = np.bincount(np.r_[self.i,self.j])[:,None]
        z = self.rest[:,2]
        t = (z.max()-z)/np.ptp(z)
        if o.name.startswith('Scarf tail'):
            free = np.clip((t-.05)*2,0,1)
        elif o.name == 'Shirt' or o.name == 'Coat':
            free = np.clip((t-.44)*2.2,0,1)
        else:
            free = .32*np.sin(np.pi*t)**2+.12*t
        self.free = (free*free*(3-2*free))[:,None]
        self.bend = .38 if o.name == 'Coat' else .18
        self.edges = np.array([tuple(e.vertices) for e in mesh.edges])
        self.valence = np.bincount(self.edges.ravel())[:,None]
        if (self.valence == 0).any() or not np.allclose(o.scale,(1,1,1)):
            raise ValueError(f"{o.name}: apply scale and remove loose vertices")
        self.keys = []
        self.faces = [list(face.vertices) for face in mesh.polygons]
        self.previous = None
        self.velocity = np.zeros_like(self.rest)
        self.stats = []

    def solve(self,dg,tree,legs,dt,outer,trousers):
        o = self.obj
        goal = positions(o.evaluated_get(dg).data)
        if o.name == 'Coat':
            # Carry each lower panel with the adjacent thigh. Back panels
            # remain supported by the pelvis as the knee moves forward.
            p = self.rest
            def carried(name):
                m = rig.pose.bones[name].matrix @ rig.data.bones[name].matrix_local.inverted()
                return p@np.array(m.to_3x3()).T + np.array(m.translation)
            pelvis = carried('pelvis')
            side = np.clip(.5+p[:,0:1]/.16,0,1)
            front = np.clip(.5-p[:,1:2]/.29,0,1)
            hip = rig.data.bones['thigh_l'].head_local.z
            blend = np.clip((hip+.115-p[:,2:3])/.16,0,1)
            legs_goal = side*carried('thigh_l')+(1-side)*carried('thigh_r')
            goal = goal*(1-blend)+(pelvis+(legs_goal-pelvis)*front)*blend
        if self.previous is None:
            self.previous = goal
        x = self.previous.copy()
        vel = self.velocity
        free = self.free
        # In tight armpits the nearest body surface can alternate between
        # the upper arm and chest. Anchor the contact plane to the skinned
        # point for low-mobility vertices and still audit the full mesh.
        anchors = {j:tree.find_nearest(Vector(goal[j])) for j in np.flatnonzero(free[:,0]<.45)}
        substeps = 4
        for step in range(substeps):
            pin = self.previous+(goal-self.previous)*((step+1)/substeps)
            old = x.copy()
            x += vel*.91
            x[:,2] -= 9.81*(dt/substeps)**2*free[:,0]
            x += (pin-x)*(.85-.78*free)
            for _ in range(4):
                diff = x[self.j]-x[self.i]
                corr = diff*(1-self.length/np.maximum(np.linalg.norm(diff,axis=1),1e-7))[:,None]
                total = np.zeros_like(x)
                np.add.at(total,self.i,corr)
                np.add.at(total,self.j,-corr)
                x += .78*total/self.degree
            # Dampen changes in discrete curvature relative to the moving
            # target. Mesh neighbours do not bridge the cut vents.
            left,right = self.edges.T
            shift = x-pin
            avg = np.zeros_like(x)
            np.add.at(avg,left,shift[right])
            np.add.at(avg,right,shift[left])
            x += self.bend*(avg/self.valence-shift)
            if o.name == 'Shirt' or o.name == 'Coat':
                for a,b,radius in legs:
                    ab = b-a
                    near = a+np.clip(((x-a)@ab)/(ab@ab),0,1)[:,None]*ab
                    offset = x-near
                    dist = np.linalg.norm(offset,axis=1,keepdims=True)
                    direction = offset/np.maximum(dist,1e-6)
                    # Keep front cloth on the anterior side of the leg.
                    normal = np.array([0.,ab[2],-ab[1]])
                    normal /= np.linalg.norm(normal)
                    depth = offset@normal
                    height = ((goal-a)@ab)/(ab@ab)
                    weight = np.clip((height+.075)/.075,0,1)*np.clip((1.115-height)/.075,0,1)*np.clip((radius+.02-abs(goal[:,0]-a[0]))/.02,0,1)*np.clip((-.065-self.rest[:,1])/.02,0,1)
                    direction += weight[:,None]*(normal-direction)
                    dist[:,0] += weight*(depth-dist[:,0])
                    x += direction*np.clip(radius-dist,0,.039)*np.clip(free*3,0,1)
            if outer and o.name.startswith(('Scarf tail','Button')):
                # Move cross sections as a unit; pointwise projection
                # collapses the thickness of the scarf against the coat.
                if o.name.startswith('Button'):
                    # Sew to a fixed triangle in rest space even when a
                    # moving hem no longer crosses the original button ray.
                    idx, bary = self.anchor
                    tri = self.shirt.previous[idx]
                    normal = np.cross(tri[1]-tri[0],tri[2]-tri[0])
                    normal /= max(1e-8,np.linalg.norm(normal))
                    x = goal-goal.mean(axis=0)+bary@tri+.005*normal
                else:
                    rings = x.reshape(-1,self.n,3)
                    shifts = []
                    for ring in rings:
                        shift = 0.
                        for p in ring:
                            hit = outer.ray_cast(Vector((p[0],-.85,p[2])),Vector((0,1,0)),.85)[0]
                            if hit:
                                shift = min(shift,hit.y-.012-p[1])
                        shifts.append(shift)
                    for _ in range(3):
                        a = np.pad(shifts,1,mode='edge')
                        shifts = np.minimum(shifts,(a[2:]+a[:-2])*.5)
                    rings[:,:,1] += np.asarray(shifts)[:,None]
            if step in (1,3) and not o.name.startswith('Button'):
                for j,p in enumerate(x):
                    q,normal,_,dist = anchors.get(j) or tree.find_nearest(Vector(p))
                    gap = (Vector(p)-q).dot(normal)
                    if gap < .007:
                        x[j] += np.array(normal)*min(.007-gap,.023)
            vel = (x-old)*(.4+.55*free)
            vel *= np.minimum(1,.022/np.maximum(np.linalg.norm(vel,axis=1,keepdims=True),1e-7))
        if o.name == 'Shirt':
            # Keep the hem outside the actual moving trouser surfaces.
            for idx in np.flatnonzero(free[:,0]>.3):
                for pants in trousers:
                    hit,normal,_,dist = pants.find_nearest(Vector(x[idx]),.045)
                    if hit is not None:
                        gap = (Vector(x[idx])-hit).dot(normal)
                        if gap < .009:
                            x[idx] += np.array(normal)*min(.009-gap,.022)
            # Probe face interiors too: vertex-only checks miss an edge
            # crossing between adjacent samples at an open leg.
            for pants in trousers:
                # A binary overlap switch can create a three-frame cycle
                # even at rest. Use continuous clearance before crossing.
                crossings = [i for i,face in enumerate(self.faces)
                             if free[face,0].mean() > .3]
                corrections = np.zeros_like(x)
                counts = np.zeros((len(x),1))
                for f in sorted(crossings):
                    face = self.faces[f]
                    q = x[face]
                    for sample in [q.mean(0),*((q+np.roll(q,1,axis=0))*.5)]:
                        pt,normal,_,distance = pants.find_nearest(Vector(sample),.045)
                        if pt is None:
                            continue
                        gap = (Vector(sample)-pt).dot(normal)
                        if gap < .009:
                            corrections[face] += np.array(normal)*min(.009-gap,.014)
                            counts[face] += 1
                x += corrections/np.maximum(counts,1)
        self.velocity = vel
        self.previous = x
        delta = x-positions(o.evaluated_get(dg).data)
        rot = np.array([np.array((rig.pose.bones[g.name].matrix @
                       rig.data.bones[g.name].matrix_local.inverted()).to_3x3()) for g in o.vertex_groups])
        mats = (self.weights @ rot.reshape(-1,9)).reshape(-1,3,3)
        local = (np.linalg.pinv(mats,rcond=.18)@delta[...,None])[...,0]
        if not np.isfinite(local).all():
            raise ValueError(o.name)
        self.stats.append(float(np.linalg.norm(delta,axis=1).max()))
        self.keys.append(local)

    def bake(self,frames):
        o = self.obj
        o.shape_key_add(name='Basis')
        for frame,local in zip(frames,self.keys):
            key = o.shape_key_add(name='Fit_%03d'%frame,from_mix=False)
            key.data.foreach_set('co',(self.rest+local).astype('f').ravel())
            for k in (frame-1,frame,frame+1):
                key.value = float(k==frame)
                key.keyframe_insert('value',frame=k)
        for layer in o.data.shape_keys.animation_data.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        for p in curve.keyframe_points:
                            p.interpolation = 'LINEAR'


panels = []
for obj in scene.objects:
    if obj.name in ('Shirt','Coat'):
        panels.append(Panel(obj,72))
    elif obj.name.startswith(('Sleeve','Trouser')):
        panels.append(Panel(obj,32))
    elif obj.name.startswith('Button '):
        panels.append(Panel(obj,16))
    elif obj.name.startswith('Scarf tail'):
        panels.append(Panel(obj,24))
for panel in panels:
    if panel.obj.name.startswith('Button'):
        shirt, = [p for p in panels if p.obj.name == 'Shirt']
        triangles = [list(t.vertices) for t in shirt.obj.data.loop_triangles]
        tree = BVHTree.FromPolygons(shirt.rest.tolist(),triangles,all_triangles=True)
        q,_,face,_ = tree.find_nearest(Vector(panel.rest.mean(axis=0)))
        idx = triangles[face]
        a,b,c = shirt.rest[idx]
        u,v = np.linalg.lstsq(np.stack([b-a,c-a],axis=1),np.array(q)-a,rcond=None)[0]
        panel.anchor = idx,np.array([1-u-v,u,v])
        panel.shirt = shirt
frames = range(scene.frame_start,scene.frame_end+1)
settle = 24
history = []
for tick in range(-settle,len(frames)):
    frame = frames[max(0,tick)]
    scene.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(body,dg)
    legs = []
    for side in ('_l','_r'):
        thigh = rig.pose.bones['thigh'+side]
        legs.append((np.array(thigh.head),np.array(thigh.tail),.121))
    outer = None
    trousers = []
    residuals = {}
    for panel in sorted(panels,key=lambda p:0 if p.obj.name.startswith('Trouser') else
                        1 if p.obj.name in ('Coat','Shirt') else 2):
        prior = panel.previous
        panel.solve(dg,tree,legs,scene.render.fps_base/scene.render.fps,outer,trousers)
        if panel.obj.name.startswith('Trouser'):
            trousers.append(BVHTree.FromPolygons(panel.previous.tolist(),panel.faces))
        if tick < 0:
            if prior is not None:
                residuals[panel.obj.name] = float(np.linalg.norm(panel.previous-prior,axis=1).max())
            panel.keys.pop()
            panel.stats.pop()
        if panel.obj.name in ('Coat','Shirt'):
            outer = BVHTree.FromPolygons(panel.previous.tolist(),panel.faces)
    if tick < 0:
        history.append(residuals)
    if frame%10 == 0:
        print(frame,flush=True)
for panel in panels:
    assert len(panel.keys) == len(frames)
    panel.bake(frames)
(out/'settle.json').write_text(json.dumps(dict(preroll=settle,frame_delta_m=history,
    bending={p.obj.name:p.bend for p in panels})))
(out/'displacements.json').write_text(json.dumps({p.obj.name:p.stats for p in panels}))
scene.frame_set(scene.frame_start)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'candidate.blend'),copy=True)
