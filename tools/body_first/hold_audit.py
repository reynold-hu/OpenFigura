"""Measure actual vertex displacement during the stationary start of holdout."""
import sys,json,bpy
import numpy as np
from pathlib import Path
s=bpy.context.scene
prev={}
rows=[]
for f in range(1,6):
    s.frame_set(f)
    dg=bpy.context.evaluated_depsgraph_get()
    row={}
    for o in s.objects:
        if o.type!='MESH' or not o.name.startswith(('Sleeve','Trouser','Shirt','Coat','Scarf','Slipper','Lapel')):continue
        mesh=o.evaluated_get(dg).data
        v=np.empty((len(mesh.vertices),3),np.float32)
        mesh.vertices.foreach_get('co',v.ravel())
        if f>1:row[o.name]=float(np.linalg.norm(v-prev[o.name],axis=1).max()*1000)
        prev[o.name]=v
    if row:rows.append(row)
Path(sys.argv[-1]).write_text(json.dumps(rows))
print('MAX',max((v,k) for row in rows for k,v in row.items()))
