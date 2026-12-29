"""Render a continuous preview of the re-opened Blender animation."""
import bpy,sys,math
from pathlib import Path
from mathutils import Vector
s=bpy.context.scene
out=Path(sys.argv[-1])
s.render.resolution_x=420
s.render.resolution_y=560
s.render.resolution_percentage=100
s.cycles.samples=5
s.render.use_persistent_data=True
for f in range(120):
    s.frame_set(f)
    angle=math.radians(39 if f<86 else 16)
    s.camera.location=(-4*math.sin(angle),4*math.cos(angle),.60)
    s.camera.rotation_euler=(Vector((0,0,.50))-s.camera.location).to_track_quat('-Z','Y').to_euler()
    s.render.filepath=str(out/f'frame-{f:03}.png')
    bpy.ops.render.render(write_still=True)
