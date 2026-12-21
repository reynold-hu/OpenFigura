"""Compare the same remeshed triangles, with and without weight inpainting."""
import bpy,sys,json,numpy as np
from pathlib import Path
d=Path(sys.argv[-1])
s=bpy.context.scene
h=next(o for o in s.objects if o.type=='MESH' and o.find_armature() and not o.name.startswith(('visible','smooth','raw','P3-'))).dimensions.z
def lengths(m):
    v=np.empty((len(m.vertices),3),np.float32)
    f=np.empty((len(m.polygons),3),np.int32)
    m.vertices.foreach_get('co',v.ravel())
    m.polygons.foreach_get('vertices',f.ravel())
    pts=v[f]
    return np.linalg.norm(pts-np.roll(pts,1,axis=1),axis=-1)
stats={}
for frame in range(1,18):
    s.frame_set(frame)
    dg=bpy.context.evaluated_depsgraph_get()
    stats[frame]={}
    for o in s.objects:
        if o.type!='MESH' or not o.name.startswith(('visible-12-128-','smooth-')):continue
        o.hide_set(False)
        dg.update()
        before=lengths(o.data)
        after=lengths(o.evaluated_get(dg).data)
        stats[frame][o.name]=int(((after>before*2)&(after-before>h*.002)).any(1).sum())
print(stats[17])
(d/(Path(bpy.data.filepath).stem+'-strain.json')).write_text(json.dumps(stats,indent=2))
