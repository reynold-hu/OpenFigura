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

import bmesh
from mathutils.bvhtree import BVHTree
z = np.load(root.parent.parent/root.name/'partition.npz')
mesh = obj.data
mesh.calc_loop_triangles()
faces = np.empty((len(mesh.loop_triangles),3),np.int32)
mesh.loop_triangles.foreach_get('vertices',faces.ravel())
coords = np.empty((len(mesh.vertices),3),np.float32)
mesh.vertices.foreach_get('co',coords.ravel())
if not np.array_equal(faces,z['triangles']) or not np.array_equal(coords,z['original']):
    raise ValueError('stale partition')
polygon = np.empty(len(faces),np.int32)
mesh.loop_triangles.foreach_get('polygon_index',polygon)
selected = np.bincount(polygon,weights=z['outer']) >= .5*np.bincount(polygon)
mat = bpy.data.materials.new('Inferred inner suit')
mat.diffuse_color = (.06,.39,.39,1)
def copy(name):
    item = obj.copy()
    item.data = mesh.copy()
    item.name = name
    scene.collection.objects.link(item)
    return item

def split(name, keep):
    layer = copy(name)
    bm = bmesh.new()
    bm.from_mesh(layer.data)
    bmesh.ops.delete(bm,geom=[face for face in bm.faces if not keep[face.index]],context='FACES')
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=height*1.e-7)
    print(name,'cut edges',sum(e.is_boundary for e in bm.edges),flush=True)
    bm.to_mesh(layer.data)
    bm.free()
    layer.data.update()
    return layer

body = split('Exposed regions',~selected)
cloth = split('Outfit shell',selected)
proxy = np.load(root/'core.npz')
core = bpy.data.objects.new('Inferred body proxy',bpy.data.meshes.new('Closed inner suit'))
scene.collection.objects.link(core)
core.data.from_pydata(proxy['v'].tolist(),[],proxy['f'].tolist())
core.data.materials.append(mat)
core.data.polygons.foreach_set('use_smooth',np.ones(len(proxy['f']),bool))
core.data.update()
core.parent = arm
core.modifiers.new('Rig','ARMATURE').object = arm
for n,col in zip(proxy['bones'],proxy['w'].T):
    key = 'mixamorig:'+n
    if key not in arm.data.bones:
        raise ValueError(key)
    group=core.vertex_groups.new(name=key)
    for i in np.flatnonzero(col):
        group.add([int(i)],float(col[i]),'REPLACE')
shell = cloth.modifiers.new('Lining and rim','SOLIDIFY')
shell.thickness = height*.0012
shell.offset = -1
shell.use_rim = True
cloth.modifiers.move(len(cloth.modifiers)-1,0)

def show(items):
    for item in (obj,body,cloth,core):
        item.hide_render = item not in items
        item.hide_set(item not in items)
def render(label,items,frame):
    show(items)
    scene.render.filepath = str(root/f'{label}-{frame:02}.png')
    bpy.ops.render.render(write_still=True)
scene.frame_set(1)
show([body,cloth,core])
bpy.ops.wm.save_as_mainfile(filepath=str(root/'layers.blend'),copy=True)
stats = {}
for f in [17,1,9]+[k for k in range(2,17) if k!=9]:
    scene.frame_set(f)
    render('source',[obj],f)
    render('combined',[body,cloth,core],f)
    if f in (1,9,17):
        dg = bpy.context.evaluated_depsgraph_get()
        bvh = BVHTree.FromObject(core,dg)
        shell_bvh = BVHTree.FromObject(cloth,dg)
        pairs = bvh.overlap(shell_bvh)
        stats[f] = dict(pairs=len(pairs),proxy_faces=len({p[0] for p in pairs}))
        print(stats,flush=True)
        del bvh,shell_bvh,pairs
        (root/'contacts.json').write_text(json.dumps(stats,indent=2))
    render('proxy',[body,core],f)
    render('outfit',[cloth],f)
