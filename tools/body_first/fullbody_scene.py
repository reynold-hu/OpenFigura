"""Render the actual generated GLB with fixed views and preserve an editable Blend."""
import bpy,json,hashlib,sys
from pathlib import Path
from mathutils import Vector
OUT=Path(sys.argv[-1])
SOURCE=Path(sys.argv[-2])
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.context.scene.render.fps=24; bpy.ops.import_scene.gltf(filepath=str(SOURCE))
meshes=[o for o in bpy.context.scene.objects if o.type=='MESH' and not o.hide_render and o.name!="Icosphere"]
assert meshes,'Generated GLB has no meshes'
bpy.context.view_layer.update()
points=[o.matrix_world@Vector(c) for o in meshes for c in o.bound_box]
lo=Vector(tuple(min(v[i] for v in points) for i in range(3)));hi=Vector(tuple(max(v[i] for v in points) for i in range(3)))
height=hi.z-lo.z
assert height>0
parent=bpy.data.objects.new('Presentation normalization',None);bpy.context.collection.objects.link(parent)
for obj in list(bpy.context.scene.objects):
 if obj!=parent and obj.parent is None and obj.name!="Icosphere":obj.parent=parent
parent.scale=(1/height,)*3;parent.location=(-(hi.x+lo.x)/2/height,-(hi.y+lo.y)/2/height,-lo.z/height)
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=8;scene.cycles.use_denoising=True
scene.render.resolution_x=768;scene.render.resolution_y=1024;scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX'
world=bpy.data.worlds.new('Neutral studio');scene.world=world;world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.8,.8,.8,1);world.node_tree.nodes['Background'].inputs[1].default_value=.5
for loc,energy,size in [((-2,-3,4),180,4),((2,-1,2),90,3),((0,2,3),120,3)]:
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=energy;o.data.size=size;o.rotation_euler=(Vector((0,0,.5))-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.002));floor=bpy.context.object;floor.name='Review floor'
bpy.ops.object.camera_add(location=(0,-4,.5));camera=bpy.context.object;scene.camera=camera;camera.data.type='ORTHO';camera.data.sensor_fit='HORIZONTAL';camera.data.ortho_scale=.9

scene.frame_start=0
scene.frame_end=119
scene.frame_set(0)
camera.location=(0,4,.5)
camera.rotation_euler=(Vector((0,0,.5))-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.ortho_scale=.9
scene.render.resolution_x=480
scene.render.resolution_y=640
animated=any(o.type=='ARMATURE' for o in scene.objects)
scene.render.filepath=str(OUT/('rest.png' if animated else 'static.png'))
bpy.ops.render.render(write_still=True)
if animated:
    scene.render.filepath='//preview/'
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'motion.blend'),copy=True)
    scene.render.resolution_percentage=80
    scene.cycles.samples=4
    for f in [9,66,102]:
        scene.frame_set(f)
        for label,pos in [('front',(0,4,.5)),('oblique',(-3,2.7,.62))]:
            camera.location=pos
            camera.rotation_euler=(Vector((0,0,.5))-camera.location).to_track_quat('-Z','Y').to_euler()
            scene.render.filepath=str(OUT/f'{label}-{f}.png')
            bpy.ops.render.render(write_still=True)
