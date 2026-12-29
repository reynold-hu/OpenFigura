import bpy,sys,json
from pathlib import Path
from mathutils.bvhtree import BVHTree
s=bpy.context.scene
body,=[x for x in s.objects if x.type=='MESH' and x.vertex_groups.get('body')]
items=[o for o in s.objects if o.type=='MESH' and o.name.startswith(('Sleeve','Trouser','Shirt','Coat','Scarf','Slipper','Lapel'))]
rows={}
for f in range(1,97):
    s.frame_set(f)
    dg=bpy.context.evaluated_depsgraph_get()
    tree=BVHTree.FromObject(body,dg)
    rows[f]={o.name:len(tree.overlap(BVHTree.FromObject(o,dg))) for o in items}
summary={o.name:sum(bool(row[o.name]) for row in rows.values()) for o in items}
print(summary)
Path(sys.argv[-1]).write_text(json.dumps(dict(frames=rows,summary=summary),indent=2))
