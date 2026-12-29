"""Apply only non-skin modifiers on meshes without shape keys before glTF export."""
import bpy,sys
from pathlib import Path
bpy.ops.object.select_all(action='DESELECT')
for obj in bpy.context.scene.objects:
    if obj.type in ('ARMATURE','MESH'):obj.select_set(True)
    if obj.type!='MESH' or obj.data.shape_keys:continue
    bpy.context.view_layer.objects.active=obj
    for m in list(obj.modifiers):
        if m.type in ('MASK','SUBSURF'):
            if not m.show_viewport or (m.type=="SUBSURF" and m.levels==0):continue
            bpy.ops.object.modifier_move_to_index(modifier=m.name,index=0)
            bpy.ops.object.modifier_apply(modifier=m.name)
bpy.ops.export_scene.gltf(filepath=str(Path(sys.argv[-1])/'split.glb'),use_selection=True,export_apply=False,export_morph=True,export_animations=True,export_animation_mode='SCENE',export_force_sampling=True,export_frame_range=True,export_skins=True)
