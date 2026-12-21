"""Extract joint heads without modifying the source file."""
import bpy
import json
from pathlib import Path
import sys

o, = [o for o in bpy.context.scene.objects if o.type=='MESH' and o.find_armature()]
joints = {b.name.split(':')[-1]:list(b.head_local) for b in o.find_armature().data.bones}
with Path(sys.argv[-1]).open('x') as file:
    json.dump(joints,file)
