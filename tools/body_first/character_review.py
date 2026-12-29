"""Render side-by-side Blender frames and save the finished scene. Use -- DIAGNOSTIC_DIR FRESH_OUT."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

out = Path(sys.argv[-1])
src = Path(sys.argv[-2])
out.mkdir(parents=True)
s = bpy.context.scene
s.render.fps = 24
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)


def load(name):
    old = set(s.objects)
    bpy.ops.import_scene.gltf(filepath=str(src / name))
    objects = set(s.objects) - old
    model = next(o for o in objects if o.type == "MESH" and o.find_armature())
    rig = model.find_armature()
    bpy.context.view_layer.update()
    return rig, model, objects


rig, model, objects = load("motion.glb")
eyes = sorted([o for o in objects if o.name.startswith("Eye.")], key=lambda o: o.name)
assert len(eyes) == 2
lids = [o for o in objects if "Lid." in o.name]
assert len(lids) == 4
s.frame_start = 0
s.frame_end = 119
s.frame_set(0)
points = [model.matrix_world @ Vector(c) for c in model.bound_box]
lo = Vector(tuple(min(v[i] for v in points) for i in range(3)))
hi = Vector(tuple(max(v[i] for v in points) for i in range(3)))
h = hi.z - lo.z
s.render.engine = "CYCLES"
s.cycles.samples = 3
s.cycles.use_denoising = True
s.cycles.max_bounces = 2
s.render.use_persistent_data = True
s.view_settings.view_transform = "AgX"
w = bpy.data.worlds.new("Neutral studio")
s.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.8, 0.8, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.5
for loc, energy, size in [
    ((-2, -3, 4), 180, 4),
    ((2, -1, 2), 90, 3),
    ((0, 2, 3), 120, 3),
]:
    bpy.ops.object.light_add(type="AREA", location=Vector(loc) * h)
    o = bpy.context.object
    o.data.energy = energy * h * h
    o.data.size = size * h
    o.rotation_euler = (
        (Vector((0, 0, 0.5 * h)) - o.location).to_track_quat("-Z", "Y").to_euler()
    )
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, lo.z - 0.002))
bpy.context.object.name = "Review floor"
bpy.ops.object.camera_add(location=(0, 4, 0))
cam = bpy.context.object
s.camera = cam
cam.data.type = "ORTHO"


def frame(f, face, sep=0):
    s.frame_set(f)
    bpy.context.view_layer.update()
    center = (eyes[0].matrix_world.translation + eyes[1].matrix_world.translation) * 0.5
    dist = (eyes[0].matrix_world.translation - eyes[1].matrix_world.translation).length
    if face:
        center.x += sep * 0.5
        center.z += dist * 0.18
        cam.data.ortho_scale = sep * 2
        s.render.resolution_x = 832
        s.render.resolution_y = 416
    else:
        center = (lo + hi) * 0.5
        center.x += sep * 0.5
        cam.data.ortho_scale = sep * 2 if sep else h * 1.19
        s.render.resolution_x = 720 if sep else 384
        s.render.resolution_y = 480
    cam.location = center + Vector((0, 4, 0))
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()


frame(0, False)
s.render.filepath = "//preview/"
bpy.ops.wm.save_as_mainfile(filepath=str(out / "motion.blend"), copy=True)
dist = (eyes[0].matrix_world.translation - eyes[1].matrix_world.translation).length
r, m, base = load("base.glb")
for o in list(base):
    if not o.parent:
        o.location.x += h * 0.85
roots = [o for o in base if not o.parent]


def shift(delta):
    for obj in roots:
        obj.location.x += delta


def render(kind, f):
    s.render.filepath = str(out / f"{kind}-{f:03}.png")
    bpy.ops.render.render(write_still=True)


# Opposite sides share the same lighting setup. Only the baseline root moves.
for f in [0, 8, 66, 102]:
    frame(f, False, h * 0.85)
    render("body", f)
sep = dist * 3.6
shift(sep - h * 0.85)
rows = []
for f in range(42):
    frame(f, True, sep)
    rows.append(
        [
            f,
            eyes[0].matrix_world.translation[:],
            eyes[0].matrix_world.to_quaternion()[:],
            *[o.data.shape_keys.key_blocks["Blink"].value for o in lids],
        ]
    )
    if f in [0, 9, 12, 15, 18, 21, 22, 23, 25, 27, 28, 29, 32, 35, 38, 41]:
        render("face", f)
(out / "eye-track.json").write_text(json.dumps(rows))
shift(h * 0.85 - sep)
for f in range(0, 120, 3):
    if f == 0 or f == 66 or f == 102:
        continue
    frame(f, False, h * 0.85)
    render("body", f)
