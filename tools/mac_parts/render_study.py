"""Render one fixed part in the same posed coordinates as its original P3 segment."""
import sys,json
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

out=Path(sys.argv[-1])
idx=int(out.name.split('-')[-1])
s=bpy.context.scene
source=bpy.data.objects['P3-'+str(idx)]
rig=source.find_armature()
names=[g.name for g in next(o for o in s.objects if o.type=='MESH' and not o.name.startswith('P3-') and o.find_armature()).vertex_groups]
items={'source':source}
for path in sorted(out.glob('bound-*.npz')):
    part=np.load(path)
    name=path.stem[6:]
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(part['v'].tolist(),[],part['f'].tolist())
    mesh.materials.append(source.data.materials[0])
    mesh.polygons.foreach_set('use_smooth',np.ones(len(part['f']),bool))
    mesh.update()
    o=bpy.data.objects.new(name,mesh)
    s.collection.objects.link(o)
    o.parent=rig
    o.modifiers.new('Rig','ARMATURE').object=rig
    assert len(names)==part['w'].shape[1]
    for group,weights in zip(names,part['w'].T):
        ids=np.flatnonzero(weights>0)
        if len(ids):
            g=o.vertex_groups.new(name=group)
            for j in ids:g.add([int(j)],float(weights[j]),'REPLACE')
    items[name]=o
s.frame_set(1)
for o in s.objects:
    if o.type=='MESH':o.hide_render=True
s.display.shading.color_type='MATERIAL'
s.render.resolution_x=s.render.resolution_y=480
cam=s.camera
center=sum((Vector(x) for x in source.bound_box),Vector())/8
cam.location += center-(cam.location+cam.rotation_euler.to_quaternion()@Vector((0,0,-3*cam.data.ortho_scale/1.4)))
cam.data.ortho_scale=max(source.dimensions)*1.45
cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
for name,o in items.items():
    o.hide_render=False
    o.hide_set(False)
    for frame in (1,17):
        s.frame_set(frame)
        s.render.filepath=str(out/f'{name}-{frame}.png')
        bpy.ops.render.render(write_still=True)
    o.hide_render=True
    o.hide_set(True)
