"""Identical world-space arm abduction per rig, evaluated by Blender."""
import bpy
import numpy as np
from mathutils import Vector, Quaternion
from math import radians
from pathlib import Path
import sys
import json

root = Path(sys.argv[-1])
scene = bpy.context.scene
obj, = [o for o in scene.objects if o.type == 'MESH' and o.find_armature()]
arm = obj.find_armature()
arm.animation_data_clear()
for bone in arm.pose.bones:
    for constraint in bone.constraints:
        constraint.mute = True

    bone.matrix_basis = Quaternion().to_matrix().to_4x4()
for other in scene.objects:
    if other.type == 'MESH' and other != obj:
        other.hide_render = True
        other.hide_set(True)
left = arm.pose.bones['mixamorig:LeftArm']
right = arm.pose.bones['mixamorig:RightArm']
axis = left.bone.head_local - right.bone.head_local
axis.z = 0
axis.normalize()
front = Vector((0,0,-1)).cross(axis)
for frame, angle in [(1,0),(9,45),(17,90),(25,45),(33,0)]:
    for bone, sign in [(left,1),(right,-1)]:
        rot = bone.bone.matrix_local.to_quaternion()
        bone.rotation_mode = 'QUATERNION'
        bone.rotation_quaternion = rot.inverted() @ Quaternion(front, radians(sign*angle)) @ rot
        bone.keyframe_insert('rotation_quaternion', frame=frame)
scene.frame_start, scene.frame_end = 1, 33
scene.render.fps = 16
scene.frame_set(1)
height = obj.dimensions.z
target = obj.matrix_world @ (sum((Vector(p) for p in obj.bound_box),Vector()) / 8)
cam = bpy.data.objects.new('Benchmark', bpy.data.cameras.new('Benchmark'))
scene.collection.objects.link(cam)
scene.camera = cam
cam.location = target + height*(3*front+axis*.8+Vector((0,0,.25)))
cam.rotation_euler = (target-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.type = 'ORTHO'
cam.data.ortho_scale = height*1.4
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.color_type = 'TEXTURE'
scene.display.shading.light = 'STUDIO'
scene.display.shading.show_specular_highlight = False
scene.render.resolution_x = scene.render.resolution_y = 512
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.view_settings.exposure = 0
scene.view_settings.view_transform = 'Standard'
scene.display.render_aa = '8'
with np.load(root/'target.npz') as z:
    f = z['f']
    rest = z['v']
edges = f[:,[0,1,2]].ravel(), f[:,[1,2,0]].ravel()
def lengths(v):
    return np.linalg.norm(v[edges[0]]-v[edges[1]],axis=1)
baseline = lengths(rest)
stats = {}
for mode in ('original','nearest','inpaint'):
    if mode != 'original':
        w = np.load(root/(mode+'.npy'))
        assert w.shape == (len(rest),len(obj.vertex_groups))
        obj.vertex_groups.clear()
        for group in np.load(root/'groups.npy'):
            obj.vertex_groups.new(name=str(group))
        for i,j in zip(*np.nonzero(w)):
            obj.vertex_groups[int(j)].add([int(i)],float(w[i,j]),'REPLACE')
        obj.data.update()
    else:
        np.save(root/'groups',[g.name for g in obj.vertex_groups])
    stats[mode] = {}
    for frame in range(1, 18):
        scene.frame_set(frame)
        m = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        v = np.empty_like(rest)
        m.vertices.foreach_get('co',v.ravel())
        if mode=='original':
            np.save(root/f'ref-{frame}',v)
        diff = np.linalg.norm(v-np.load(root/f'ref-{frame}.npy'),axis=1)/height
        l = lengths(v)
        stats[mode][frame] = dict(mean=float(diff.mean()),p99=float(np.percentile(diff,99)),
          max=float(diff.max()), stretched=int(((l>baseline*2)&(l-baseline>height*.002)).reshape(-1,3).any(1).sum()))
        if (root/f"{mode}-{frame}.png").exists(): continue
        scene.render.filepath = str(root/f'{mode}-{frame}.png')
        bpy.ops.render.render(write_still=True)
        print(mode,frame,stats[mode][frame],flush=True)
    if mode=="inpaint" and not (root/"diagnostic.blend").exists():
        bpy.ops.wm.save_as_mainfile(filepath=str(root/'diagnostic.blend'),copy=True)
(root/'motion.json').write_text(json.dumps(stats,indent=2))
