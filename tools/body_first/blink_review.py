"""Render a tracked blink close-up from a saved OpenFigura review scene.

blender -b --disable-autoexec motion.blend --python-exit-code 1 \
    -P tools/body_first/blink_review.py -- FRESH_DIR
"""

import argparse
import sys
from pathlib import Path

import bpy
from mathutils import Vector

parser = argparse.ArgumentParser()
parser.add_argument("out", type=Path)
parser.add_argument(
    "--side-light",
    action="store_true",
    help="Test closure and temple shading under a single key",
)
parser.add_argument(
    "--both-sides",
    action="store_true",
    help="Repeat each side-light pose with the key mirrored across the character",
)
parser.add_argument(
    "--blink-window",
    action="store_true",
    help="Track frames 16 through 31 under fixed side light for animation review",
)
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
if args.both_sides and not args.side_light:
    parser.error("--both-sides requires --side-light")
if args.blink_window and not args.side_light:
    parser.error("--blink-window requires --side-light")
out = args.out.resolve()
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
frames = [*range(42), 72, 98]
if args.side_light:
    frames = range(16, 32) if args.blink_window else [23, 72]
    scene.cycles.samples = 8
    for obj in scene.objects:
        if obj.type == "LIGHT":
            obj.hide_render = True
    if not scene.world or not scene.world.node_tree:
        raise ValueError("Missing studio world")
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.26
    bpy.ops.object.light_add(type="AREA")
    key = bpy.context.object
    key.data.shape = "SQUARE"
    scene.frame_set(0)
    bpy.context.view_layer.update()
    # A normalized scene uses unit height. Scale the key and its power
    # together so raw review scenes also work at their original size.
    body = next(o for o in scene.objects if o.type == "MESH" and o.find_armature())
    height = body.dimensions.z
    if not height > 0:
        raise ValueError("Missing body height")
    key.data.size = 1.6 * height
    key.data.energy = 215 * height**2

for frame in frames:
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
    directions = (1, -1) if args.both_sides else (1,)
    for direction in directions:
        prefix = "eye"
        if args.side_light:
            x = -3 if frame == 72 else 2.5
            key.location = center + Vector((direction * x, 2.3, 1.5)) * height
            key.rotation_euler = (
                (center - key.location).to_track_quat("-Z", "Y").to_euler()
            )
            prefix = "light" if direction == 1 else "reverse"
        scene.render.filepath = str(out / f"{prefix}-{frame}.png")
        bpy.ops.render.render(write_still=True)
