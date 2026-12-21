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
from mathutils.bvhtree import BVHTree
scene.render.resolution_x=scene.render.resolution_y=576
z=np.load(Path(os.environ['B'])/root.name/'target.npz')
data=obj.data
data.calc_loop_triangles()
def attr(seq,key,shape,dtype=np.int32):
    a=np.empty((len(seq),shape),dtype)
    seq.foreach_get(key,a.ravel())
    return a
tri=attr(data.loop_triangles,'vertices',3)
assert np.array_equal(tri,z['f'])
loops=attr(data.loop_triangles,'loops',3)
uv=attr(data.uv_layers.active.data,'uv',2,np.float32)[loops]
normals=attr(data.corner_normals,'vector',3,np.float32)[loops]
materials=attr(data.loop_triangles,'material_index',1).ravel()
idx=np.load(root/'vertex_ids.npy')
v=z['v'][idx]
w=z['w'][idx]
f=np.load(root/'faces.npy')
labels=np.load(root/'labels.npy')
assert np.array_equal(v[f],z['v'][tri])
groups=[g.name for g in obj.vertex_groups]
assert list(np.load(Path(os.environ['B'])/root.name/'groups.npy'))==groups
liner=bpy.data.materials.new('New seam faces')
liner.diffuse_color=(.96,.39,.055,1)
parts=[]
maps=[]
counts=[]
for k in np.unique(labels):
    mask=labels==k
    patch=np.load(root/f'patch-{k}.npy')
    ids,sub=np.unique(np.vstack((f[mask],patch)),return_inverse=True)
    mesh=bpy.data.meshes.new('Part %02d'%k)
    mesh.from_pydata(v[ids].tolist(),[],sub.reshape(-1,3).tolist())
    for mat in data.materials:mesh.materials.append(mat)
    mesh.materials.append(liner)
    mesh.polygons.foreach_set('material_index',np.concatenate((materials[mask],np.full(len(patch),len(data.materials),np.int32))))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),bool))
    layer=mesh.uv_layers.new(name=data.uv_layers.active.name)
    tex=np.vstack((uv[mask].reshape(-1,2),np.zeros((3*len(patch),2),np.float32)))
    layer.data.foreach_set('uv',tex.ravel())
    mesh.update()
    assert np.array_equal(attr(layer.data,'uv',2,np.float32),tex)
    mesh.normals_split_custom_set(np.vstack((normals[mask].reshape(-1,3),np.zeros((3*len(patch),3),np.float32))))
    item=bpy.data.objects.new(mesh.name,mesh)
    scene.collection.objects.link(item)
    item.parent=arm
    for mod in obj.modifiers:
        if mod.type=='ARMATURE':
            skin=item.modifiers.new('Rig','ARMATURE')
            skin.object=arm
            skin.use_deform_preserve_volume=mod.use_deform_preserve_volume
    for name,col in zip(groups,w[ids].T):
        g=item.vertex_groups.new(name=name)
        for j in np.flatnonzero(col):g.add([int(j)],float(col[j]),'REPLACE')
    parts.append(item)
    maps.append(ids)
    counts.append(int(mask.sum()))
    print(k,len(ids),len(patch),flush=True)

def show(source):
    obj.hide_render=not source
    for item in parts:item.hide_render=source

def render(name,frame):
    scene.render.filepath=str(root/f'{name}-{frame:02}.png')
    bpy.ops.render.render(write_still=True)

show(False)
obj.hide_set(True)
bpy.ops.wm.save_as_mainfile(filepath=str(root/'seams.blend'),copy=True)
obj.hide_set(False)
poly=attr(data.loop_triangles,'polygon_index',1).ravel()
lookup={}
def check_pair(cap,col):
    if col not in lookup:
        lo,hi=np.searchsorted(poly,[col,col+1])
        lookup[col]=set(f[lo:hi].ravel())
    return not any(x in lookup[col] for x in cap)
stats={}
for frame in range(1,18):
    scene.frame_set(frame)
    show(True)
    render('input',frame)
    show(False)
    render('patched',frame)
    dg=bpy.context.evaluated_depsgraph_get()
    original=attr(obj.evaluated_get(dg).data.vertices,'co',3,np.float32)
    errors=[]
    stretched=0
    hits=0
    for item,ids,count in zip(parts,maps,counts):
        ev=item.evaluated_get(dg).data
        posed=attr(ev.vertices,'co',3,np.float32)
        errors.append(float(np.linalg.norm(posed-original[idx[ids]],axis=1).max()))
        tris=attr(ev.polygons,'vertices',3)[count:]
        if len(tris):
            def lengths(x):
                p=x[tris]
                return np.linalg.norm(p-np.roll(p,1,axis=1),axis=-1)
            before=lengths(v[ids])
            after=lengths(posed)
            stretched+=int(((after>2*before)&(after-before>.002*height)).any(1).sum())
    # Count intersections with original surfaces excluding direct vertex neighbours.
    if any(len(item.data.polygons)>count for item,count in zip(parts,counts)):
        tree=BVHTree.FromObject(obj,dg)
        for item,ids,count in zip(parts,maps,counts):
            ev=item.evaluated_get(dg).data
            cap=ids[attr(ev.polygons,'vertices',3)[count:]]
            if not len(cap):continue
            uniq,local=np.unique(cap,return_inverse=True)
            test=BVHTree.FromPolygons(original[idx[uniq]].tolist(),local.reshape(-1,3).tolist(),all_triangles=True)
            pairs=test.overlap(tree)
            if pairs:
                rows,cols=np.array(pairs).T
                hits+=sum(check_pair(cap[row],col) for row,col in zip(rows,cols))
        del tree
    stats[frame]=dict(max_position_error=max(errors),stretched=stretched,cap_surface_contacts=hits)
    (root/'stats.json').write_text(json.dumps(stats,indent=2))
    for item in parts:
        center=sum((Vector(p) for p in item.bound_box),Vector())/8
        item.location=.34*(center-target)
    cam.data.ortho_scale=height*1.74
    render('split',frame)
    cam.data.ortho_scale=height*1.4
    for item in parts:item.location=(0,0,0)
