"""Blender comparison of source, P3 labels, exploded parts and HoloPart."""
import bpy, numpy as np, sys, json, os, colorsys
from pathlib import Path
from mathutils import Vector,Quaternion
from math import radians
root=Path(sys.argv[-1])
scene=bpy.context.scene
obj,=[o for o in scene.objects if o.type=='MESH' and o.find_armature()]
arm=obj.find_armature()
arm.animation_data_clear()
for bone in arm.pose.bones:
    for c in bone.constraints:c.mute=True
    bone.matrix_basis=Quaternion().to_matrix().to_4x4()
for other in scene.objects:
    if other.type=='MESH' and other!=obj:
        other.hide_set(True)
        other.hide_render=True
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
z=np.load(Path(os.environ['B'])/root.name/'target.npz')
labels=np.load(root/'labels.npy')
obj.data.calc_loop_triangles()
faces=np.empty((len(labels),3),np.int32)
obj.data.loop_triangles.foreach_get('vertices',faces.ravel())
assert np.array_equal(faces,z['f'])
groups=np.load(Path(os.environ['B'])/root.name/'groups.npy')
assert list(groups)==[g.name for g in obj.vertex_groups]
weights=z['w']
positions=z['v']
mats=[]
def build(v,f,w,k,prefix):
    mesh=bpy.data.meshes.new(prefix+str(k))
    mesh.from_pydata(v.tolist(),[],f.tolist())
    mesh.materials.append(mats[k])
    mesh.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    mesh.update()
    item=bpy.data.objects.new(mesh.name,mesh)
    scene.collection.objects.link(item)
    item.parent=arm
    item.modifiers.new('Rig','ARMATURE').object=arm
    for name,column in zip(groups,w.T):
        ids=np.flatnonzero(column>0)
        if len(ids):
            g=item.vertex_groups.new(name=name)
            for i in ids:g.add([int(i)],float(column[i]),'REPLACE')
    return item
parts=[]
completed=[]
for i in range(labels.max()+1):
    mat=bpy.data.materials.new('Part %02d'%i)
    mat.diffuse_color=(*colorsys.hsv_to_rgb((.53+i*.618)%1,.77,.85),1)
    mats.append(mat)
    ids,inv=np.unique(faces[labels==i],return_inverse=True)
    parts.append(build(positions[ids],inv.reshape(-1,3),weights[ids],i,'P3-'))
    file=root/f'bound-{i}.npz'
    if file.exists():
        part=np.load(file)
        completed.append(build(part['v'],part['f'],part['w'],i,'Holo-'))
if completed and len(parts)!=len(completed):raise ValueError('partial reconstruction')
scene.render.resolution_x=scene.render.resolution_y=576
def show(objs):
    for o in [obj]+parts+completed:
        o.hide_render=o not in objs
        o.hide_set(o not in objs)
    scene.display.shading.color_type='TEXTURE' if obj in objs else 'MATERIAL'
def render(objs,mode,f):
    show(objs)
    scene.render.filepath=str(root/f'{mode}-{f:02}.png')
    bpy.ops.render.render(write_still=True)
scene.frame_set(1)
show(completed or parts)
bpy.ops.wm.save_as_mainfile(filepath=str(root/('complete.blend' if completed else 'parts.blend')),copy=True)
for f in range(1,18):
    scene.frame_set(f)
    if completed:
        render(completed,'holo',f)
    else:
        render([obj],'original',f)
        render(parts,'seg',f)
        for p in parts:
            center=sum((Vector(c) for c in p.bound_box),Vector())/8
            p.location=.34*(center-target)
        cam.data.ortho_scale=height*1.74
        render(parts,'split',f)
        cam.data.ortho_scale=height*1.4
        for p in parts:p.location=(0,0,0)
