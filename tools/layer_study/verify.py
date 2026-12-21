"""Reopen the saved project and measure every evaluated ascending pose."""
import bpy
from pathlib import Path
from mathutils.bvhtree import BVHTree
import json
import sys

s = bpy.context.scene
core = bpy.data.objects['Inferred body proxy']
cloth = bpy.data.objects['Outfit shell']
assert core.find_armature() == cloth.find_armature() and core.find_armature()
out=Path(sys.argv[-1])
stats={}
for frame in range(1,18):
    s.frame_set(frame)
    graph=bpy.context.evaluated_depsgraph_get()
    a=BVHTree.FromObject(core,graph)
    b=BVHTree.FromObject(cloth,graph)
    hits=a.overlap(b)
    stats[frame]={'proxy_faces':len({i for i,j in hits}),'pairs':len(hits)}
    del a,b,hits
    print(frame,stats[frame],flush=True)
for frame,data in json.loads((out.parent/'contacts.json').read_text()).items():
    assert stats[int(frame)]==data
with out.open('x') as stream:
    json.dump(stats,stream,indent=2)
