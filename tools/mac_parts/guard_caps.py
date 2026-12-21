"""Reject entire candidate disks touching non-neighbor source triangles in any pose."""
import bpy,sys,numpy as np,json
from pathlib import Path
from mathutils.bvhtree import BVHTree
root=Path(sys.argv[-1])
out=root.parent/'guard'/root.name
out.mkdir(parents=True)
s=bpy.context.scene
obj,=[o for o in s.objects if o.type=='MESH' and o.find_armature() and not o.name.startswith('Part ')]
obj.hide_set(False)
obj.data.calc_loop_triangles()
poly=np.empty(len(obj.data.loop_triangles),np.int32)
obj.data.loop_triangles.foreach_get('polygon_index',poly)
idx=np.load(root/'vertex_ids.npy')
f=np.load(root/'faces.npy')
patches=sorted(root.glob('patch-*.npy'))
arrays=[np.load(p) for p in patches]
caps=np.vstack(arrays)
ids,inv=np.unique(caps,return_inverse=True)
local=inv.reshape(-1,3).tolist()
bad=set()
adj={}
for i,t in enumerate(caps):
    for j in t:adj.setdefault(int(j),set()).add(i)
lookup={}
def shares(row,col):
    if col not in lookup:
        lo,hi=np.searchsorted(poly,[col,col+1])
        lookup[col]=set(f[lo:hi].ravel())
    return any(x in lookup[col] for x in caps[row])
for frame in range(1,18):
    s.frame_set(frame)
    dg=bpy.context.evaluated_depsgraph_get()
    v=np.empty((len(obj.data.vertices),3),np.float32)
    obj.evaluated_get(dg).data.vertices.foreach_get('co',v.ravel())
    test=BVHTree.FromPolygons(v[idx[ids]].tolist(),local,all_triangles=True)
    tree=BVHTree.FromObject(obj,dg)
    for row,col in test.overlap(tree):
        if not shares(row,col):bad.add(row)
    for a,b in test.overlap(test):
        if not set(caps[a]).intersection(caps[b]):bad.update((a,b))
    del tree
    print(frame,len(bad),flush=True)
queue=list(bad)
while queue:
    row=queue.pop()
    for j in caps[row]:
        new=adj[j]-bad
        bad.update(new)
        queue.extend(new)
start=0
for p,a in zip(patches,arrays):
    keep=~np.isin(np.arange(start,start+len(a)),list(bad))
    np.save(out/p.name,a[keep])
    start+=len(a)
print(len(caps),len(caps)-len(bad))
