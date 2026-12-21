"""Reopen saved Blender scene. Test cross-part surface contacts, including seams."""
import bpy,sys,json
from pathlib import Path
from mathutils.bvhtree import BVHTree

s=bpy.context.scene
parts=[o for o in s.objects if o.type=='MESH' and o.name.startswith('Holo-')]
assert len(parts)>=2 and all(o.find_armature() for o in parts)
report={}
for i in range(1,18):
    s.frame_set(i)
    dg=bpy.context.evaluated_depsgraph_get()
    trees=[BVHTree.FromObject(o,dg) for o in parts]
    pairs={}
    for j,t in enumerate(trees):
        for k in range(j):
            count=len(t.overlap(trees[k]))
            if count:pairs[parts[j].name+'/'+parts[k].name]=count
    report[i]=pairs
print(len(parts),sum(bool(v) for v in report.values()))
Path(sys.argv[-1]).write_text(json.dumps(report,indent=2))
