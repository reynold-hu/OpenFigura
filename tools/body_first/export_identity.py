import bpy,sys
from pathlib import Path
d=Path(sys.argv[-1])
bpy.ops.object.select_all(action='DESELECT')
for o in bpy.context.scene.objects:
    if o.type in ('ARMATURE','MESH'):o.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(d/'base.glb'),use_selection=True,export_apply=True,export_animations=True,export_animation_mode='SCENE',export_force_sampling=True,export_frame_range=True,export_skins=True)
