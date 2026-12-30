"""Render a tracked blink close-up from a saved OpenFigura review scene.

blender -b --disable-autoexec motion.blend --python-exit-code 1 \
    -P tools/body_first/blink_review.py -- FRESH_DIR
"""

import sys
from pathlib import Path

import bpy
from mathutils import Vector

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
scene = bpy.context.scene
cam = scene.camera
eyes = [scene.objects["Eye." + side] for side in ("L", "R")]
if not cam or cam.data.type != "ORTHO" or scene.render.fps != 24:
    raise ValueError("Expected a 24 fps OpenFigura orthographic review scene")
out.mkdir(parents=True, exist_ok=False)
scene.render.engine = "CYCLES"
scene.cycles.samples = 5
scene.cycles.use_denoising = True
scene.render.use_persistent_data = True
scene.render.image_settings.file_format = "PNG"
scene.render.resolution_x = scene.render.resolution_y = 480
scene.render.resolution_percentage = 100
for frame in [*range(42), 72, 98]:
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    left, right = [eye.matrix_world.translation for eye in eyes]
    separation = (left - right).length
    if not separation > 0:
        raise ValueError("Missing eye separation")
    center = (left + right) * 0.5
    center.z += separation * 0.18
    cam.data.ortho_scale = separation * 3.65
    cam.location = center + Vector((-2.6 if frame == 72 else 0, 4, 0))
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out / f"eye-{frame}.png")
    bpy.ops.render.render(write_still=True)
