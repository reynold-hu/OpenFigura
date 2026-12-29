"""Render the actual asset against the locked Pixal3D reference camera."""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

asset, calibration, output = (Path(p).resolve() for p in sys.argv[-3:])
if output.exists():
    raise FileExistsError(output)
if asset.suffix == ".glb":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(asset))
elif asset.suffix == ".blend":
    bpy.ops.wm.open_mainfile(filepath=str(asset), load_ui=False, use_scripts=False)
else:
    raise ValueError("Expected GLB or Blender asset")
scene = bpy.context.scene
scene.frame_set(1)
meta = json.loads(calibration.read_text())
view, = meta["frames"]
cam = bpy.data.cameras.new("Reference")
scene.camera = bpy.data.objects.new(cam.name, cam)
scene.collection.objects.link(scene.camera)
# glTF to Blender rotates Y up into Z up. Pixal's view basis then flips X,Y.
camera = Matrix(view["transform_matrix"])
camera.translation *= float(meta.get("mesh_scale", 1))
scene.camera.matrix_world = Matrix.Rotation(3.141592653589793,4,"Z") @ camera
cam.angle = view.get("camera_angle_x") or meta["camera_angle_x"]
cam.clip_start = .001
scene.render.engine = "CYCLES"
scene.cycles.samples = 4
scene.cycles.use_denoising = False
scene.render.resolution_x = scene.render.resolution_y = 1024
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.view_settings.exposure = 0
scene.view_settings.gamma = 1
scene.render.use_compositing = False
scene.render.use_sequencer = False
if asset.suffix == ".glb" and any(o.type=="ARMATURE" for o in scene.objects):
    target = output.with_suffix(".blend")
    if target.exists():
        raise FileExistsError(target)
    bpy.ops.wm.save_as_mainfile(filepath=str(target), copy=True)
# Isolate base color for image comparison; never save the diagnostic shader.
for material in bpy.data.materials:
    tree = material.node_tree
    if not tree:
        continue
    for out in [n for n in tree.nodes if n.type=="OUTPUT_MATERIAL"]:
        if not out.inputs["Surface"].links:
            continue
        shader = out.inputs["Surface"].links[0].from_node
        if shader.type!="BSDF_PRINCIPLED":
            raise ValueError("Unsupported surface shader")
        emission = tree.nodes.new("ShaderNodeEmission")
        socket = shader.inputs["Base Color"]
        if socket.is_linked:
            tree.links.new(socket.links[0].from_socket, emission.inputs["Color"])
        else:
            emission.inputs["Color"].default_value=socket.default_value
        tree.links.new(emission.outputs[0],out.inputs["Surface"])
scene.render.filepath=str(output)
bpy.ops.render.render(write_still=True)
