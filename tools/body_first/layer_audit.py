"""Additional Blender evaluated mesh tests, independent of body contacts."""
import json
import sys
from pathlib import Path
import bpy
from mathutils.bvhtree import BVHTree

scene = bpy.context.scene
shell = scene.objects.get('Coat') or scene.objects['Shirt']
items = [o for o in scene.objects if o.name.startswith(('Trouser','Scarf tail'))]
rows = {}
for f in range(scene.frame_start,scene.frame_end+1):
    scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(shell,dg)
    rows[f] = {o.name:len(tree.overlap(BVHTree.FromObject(o,dg))) for o in items}
Path(sys.argv[-1]).write_text(json.dumps(rows,indent=2))
