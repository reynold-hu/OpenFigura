"""Blender evidence renderer. Fixed framing for a Z-up humanoid facing +Y."""
import bpy
import sys
from pathlib import Path
from mathutils import Vector
from math import radians

scene = bpy.context.scene
root = Path(sys.argv[-1]).resolve()
root.mkdir(exist_ok=False)
scene.frame_set(1)
mesh, = [o for o in scene.objects if o.type=="MESH" and o.find_armature()]
bounds = [mesh.matrix_world @ Vector(p) for p in mesh.bound_box]
height = max(p.z for p in bounds)-min(p.z for p in bounds)
target = sum(bounds,Vector())/8
cam = scene.camera
cam.data.type="ORTHO"
cam.data.ortho_scale = height*1.16
cam.location = target+Vector((0,3,.03))*height
cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
scene.render.engine="CYCLES"
scene.cycles.samples=5
scene.cycles.use_denoising=True
scene.render.resolution_x=480
scene.render.resolution_y=640
scene.render.resolution_percentage=100
scene.render.film_transparent=True
scene.render.image_settings.color_mode="RGBA"
scene.render.image_settings.file_format="PNG"
scene.view_settings.view_transform="AgX"
scene.view_settings.exposure=0
world=bpy.data.worlds.new("Neutral")
world.color=(.42,.42,.42)
scene.world=world
for pos,w in [((1.4,2,2.1),85),((-1.8,1.4,.65),48),((.3,-2,1.6),72)]:
    light=bpy.data.lights.new("Studio","AREA")
    light.energy=w*height**2
    light.shape="DISK"
    light.size=height*2
    obj=bpy.data.objects.new("Studio",light)
    scene.collection.objects.link(obj)
    obj.location=target+Vector(pos)*height
    obj.rotation_euler=(target-obj.location).to_track_quat("-Z","Y").to_euler()
def render(name):
    scene.render.filepath=str(root/(name+".png"))
    bpy.ops.render.render(write_still=True)
render("static")
cam.location=target+Vector((-.95,3,.08))*height
cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
bpy.ops.wm.save_as_mainfile(filepath=str(root/"review.blend"),copy=True)
for f in [1,17,37,81]+[i for i in range(1,97) if i not in (1,17,37,81)]:
    scene.frame_set(f)
    render(f"{f:03d}")
