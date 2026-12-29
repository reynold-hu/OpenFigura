"""Correct a linearly skinned wardrobe against the evaluated body, in metres."""
import json
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

out = Path(sys.argv[-1])
cfg = json.loads((out/'request.json').read_text())
scene = bpy.context.scene
body = scene.objects[cfg['body']]
items = [scene.objects[n] for n in cfg['garments']]
frames = range(scene.frame_start,scene.frame_end+1)
if not 1 <= len(frames) <= 240 or frames.start < 1:
    raise ValueError('Expected 1–240 frames, starting at a positive frame')
if any(o.type!='MESH' for o in [body,*items]):
    raise ValueError('Expected mesh objects')


def coords(mesh):
    v = np.empty((len(mesh.vertices),3),dtype='f')
    mesh.vertices.foreach_get('co',v.ravel())
    return v.astype(float)


def key_coords(key):
    v = np.empty((len(key.data),3),dtype="f")
    key.data.foreach_get("co",v.ravel())
    return v.astype(float)


def surface(o,dg):
    mesh = o.evaluated_get(dg).data
    v = coords(mesh)
    transform = np.array(o.evaluated_get(dg).matrix_world)
    return v@transform[:3,:3].T+transform[:3,3], [tuple(p.vertices) for p in mesh.polygons]


def bvh(x,faces):
    return BVHTree.FromPolygons(x.tolist(),faces)


def inverse(o,dg):
    mods = [m for m in o.modifiers if m.show_viewport]
    world = np.array(o.evaluated_get(dg).matrix_world.to_3x3())
    if not mods:
        return np.linalg.inv(world)
    if len(mods)!=1 or mods[0].type!='ARMATURE' or mods[0].use_deform_preserve_volume or mods[0].vertex_group or mods[0].use_bone_envelopes:
        raise ValueError('Use a single linear armature or unmodified garment')
    rig = mods[0].object
    rotations = {}
    for group in o.vertex_groups:
        bone = rig.pose.bones.get(group.name)
        if bone and bone.bone.use_deform:
            rotations[group.index] = np.array((rig.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted() @ rig.matrix_world.inverted()).to_3x3())
    matrices = np.zeros((len(o.data.vertices),3,3))
    for v in o.data.vertices:
        weight = 0.
        for g in v.groups:
            if g.group in rotations:
                matrices[v.index] += rotations[g.group]*g.weight
                weight += g.weight
        matrices[v.index] = matrices[v.index]/weight if weight else np.eye(3)
    return np.linalg.pinv(matrices@world,rcond=.15)


def fit(x,faces,tree):
    original = x.copy()
    edges = np.array([(a,b) for f in faces for a,b in zip(f,f[1:]+f[:1])])
    i,j = np.vstack((edges,edges[:,::-1])).T
    degree = np.maximum(1,np.bincount(i,minlength=len(x)))[:,None]
    best, count = x.copy(), float('inf')
    for step in range(9):
        pairs = bvh(x,faces).overlap(tree)
        if step == 0:
            initial = len(pairs)
        if len(pairs)<count:
            count,best = len(pairs),x.copy()
        if not pairs or step == 8:
            break
        delta = np.zeros_like(x)
        norm = np.zeros((len(x),1))
        for idx in sorted({a for a,_ in pairs}):
            face = list(faces[idx])
            pts = x[face]
            center = pts.mean(0)
            q,n,_,_ = tree.find_nearest(Vector(center))
            gap = (pts-np.array(q))@np.array(n)
            delta[face] += np.clip(.007-gap,0,.016)[:,None]*np.array(n)
            norm[face] += 1
        delta /= np.maximum(norm,1)
        for _ in range(2):
            avg = np.zeros_like(x)
            np.add.at(avg,i,delta[j])
            delta = .6*delta+.4*avg/degree
        change = x+delta-original
        change *= np.minimum(1,.036/np.maximum(np.linalg.norm(change,axis=1,keepdims=True),1e-8))
        x = original+change
    return best-original, initial


def bake(o,keys):
    # Replace only on the in-memory copy. Preserve evaluated source shape at every sample.
    if o.data.shape_keys:
        o.shape_key_clear()
    o.shape_key_add(name='Basis')
    for f,v in zip(frames,keys):
        key = o.shape_key_add(name=f'Fit_{f:03}',from_mix=False)
        key.data.foreach_set('co',v.astype('f').ravel())
        for t in (f-1,f,f+1):
            key.value = float(t==f)
            key.keyframe_insert('value',frame=t)


for o in items:
    if o.matrix_world != body.matrix_world:
        raise ValueError('Body and garment must share object transforms')
    if o.data.users!=1 or o.data.shape_keys and not o.data.shape_keys.use_relative:
        raise ValueError('Expected single-user mesh with relative morphs')
data = {o:[] for o in items}
before = {}
previous = {}


for f in frames:
    scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    body_v,body_faces = surface(body,dg)
    tree = bvh(body_v,body_faces)
    before[f] = {}
    audit_tree = BVHTree.FromObject(body,dg)
    for o in items:
        v,faces = surface(o,dg)
        # Suppress small chatter against a fixed reference, not the prior
        # sample, so cumulative movement is never mistaken for a hold. The
        # contact set is discrete, so a fresh solve can jump between minima.
        old = previous.get(o)
        if (old and old[0].shape == v.shape and old[1].shape == body_v.shape
                and np.max(np.linalg.norm(v-old[0],axis=1)) < .002
                and np.max(np.linalg.norm(body_v-old[1],axis=1)) < .000001):
            correction = old[2]+(old[0]-v)
        else:
            correction,_ = fit(v,faces,tree)
            previous[o] = v,body_v,correction
        before[f][o.name] = len(audit_tree.overlap(BVHTree.FromObject(o,dg)))
        local = (inverse(o,dg)@correction[...,None])[...,0]
        base = coords(o.data)
        if o.data.shape_keys:
            ref = o.data.shape_keys.reference_key
            for k in o.data.shape_keys.key_blocks:
                if k!=ref and k.value and not k.mute:
                    if k.vertex_group:
                        raise ValueError('Masked morph unsupported')
                    base += k.value*(key_coords(k)-key_coords(k.relative_key))
        if not np.isfinite(local).all():
            raise ValueError('Nonfinite displacement')
        data[o].append(base+local)
for o in items:
    bake(o,data[o])
scene.frame_set(frames.start)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'candidate.blend'),copy=True)
rows = {}
for f in frames:
    scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(body,dg)
    rows[f] = {o.name:len(tree.overlap(BVHTree.FromObject(o,dg))) for o in items}
(out/'audit.json').write_text(json.dumps(dict(before=before,after=rows),indent=2))
