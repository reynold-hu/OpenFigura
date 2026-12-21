"""Open the saved raw reconstruction, display only accepted part predictions."""
from pathlib import Path
import bpy,json,sys
d=Path(sys.argv[-1])
scene=bpy.context.scene
decision=json.loads((d/'selection.json').read_text())
for k,reasons in decision.items():
    for prefix,hide in [('Holo-',bool(reasons)),('P3-',not reasons)]:
        o=bpy.data.objects[prefix+k]
        o.hide_set(hide)
        o.hide_render=hide
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(d/'screened.blend'),copy=True)
for i in range(1,18):
    scene.frame_set(i)
    scene.render.filepath=str(d/f'screened-{i:02}.png')
    bpy.ops.render.render(write_still=True)
