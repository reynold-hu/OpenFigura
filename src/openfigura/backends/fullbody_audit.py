"""Audit sampled non-adjacent mesh regions of the fullbody preview in Blender."""
import json
import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

out=Path(sys.argv[-1])
scene=bpy.context.scene
scene.render.fps=24
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.fps=24
bpy.ops.import_scene.gltf(filepath=str(out/'motion.glb'))
scene.frame_start=0
scene.frame_end=119
scene.frame_set(0)
o,=[obj for obj in scene.objects if obj.type=='MESH' and obj.find_armature()]
rig=o.find_armature()
if len(rig.data.bones)!=19 or tuple(rig.animation_data.action.frame_range)!=(0.,120.):
    raise ValueError('Unexpected skeleton or clip')
m=o.data
def xyz(mesh):
    v=np.empty((len(mesh.vertices),3),'f')
    mesh.vertices.foreach_get('co',v.ravel())
    return v

rest=xyz(m)
height=np.ptp(rest[:,2])
tri=np.empty((len(m.loop_triangles),3),'i')
m.loop_triangles.foreach_get('vertices',tri.ravel())
edges=np.empty((len(m.edges),2),'i')
m.edges.foreach_get('vertices',edges.ravel())
i,j=edges.T
length=np.linalg.norm(rest[i]-rest[j],axis=1)
valid=length>height*.0005
i,j,length=i[valid],j[valid],length[valid]
groups=[g.name for g in o.vertex_groups]
primary=np.array([max(v.groups,key=lambda g:g.weight).group for v in m.vertices])
regions={'head':['Head'],'trunk':['Chest','Spine','Pelvis']}
for side in ['L','R']:
    regions['arm'+side]=['Forearm.'+side,'Hand.'+side]
    regions['leg'+side]=[b+'.'+side for b in ['Thigh','Shin','Foot','Toe']]
pairs=[('legL','legR'),('armL','armR'),('head','trunk')]
for side in ['L','R']:
    pairs.extend([('arm'+side,k) for k in ['trunk','head','legL','legR']])
faces={}
for name,names in regions.items():
    member=np.isin(primary,[groups.index(n) for n in names])
    faces[name]=tri[member[tri].all(1)]
    if len(faces[name])==0:raise ValueError('Empty region: '+name)


def bounds(p):
    return p.min(1),p.max(1)


def overlaps(v,first,second):
    # Cull only when axis-aligned bounds exclude intersection.
    a,b=faces[first],faces[second]
    lo,hi=boxes[first]
    left,right=boxes[second]
    low,high=np.maximum(lo,left),np.minimum(hi,right)
    if np.any(low>high):return 0
    trees=[]
    for region in (a,b):
        p=v[region]
        keep=np.ones(len(p),bool)
        for axis in range(3):
            vals=p[:,:,axis]
            keep&=(vals.max(1)>=low[axis])&(vals.min(1)<=high[axis])
        if not keep.any():return 0
        ids,remap=np.unique(region[keep],return_inverse=True)
        trees.append(BVHTree.FromPolygons(v[ids].tolist(),remap.reshape(-1,3).tolist(),all_triangles=True))
    return len(trees[0].overlap(trees[1]))

ids={k:np.unique(f) for k,f in faces.items()}
rows=[]
for frame in range(121):
    scene.frame_set(frame)
    v=xyz(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
    if not np.isfinite(v).all():raise ValueError("Nonfinite geometry")
    boxes={name:(v[index].min(0),v[index].max(0)) for name,index in ids.items()}
    counts={a+'_'+b:overlaps(v,a,b) for a,b in pairs}
    ratio=np.linalg.norm(v[i]-v[j],axis=1)/length
    shift=np.linalg.norm(v-rest,axis=1)/height
    rows.append(dict(frame=frame,contacts=counts,peak_motion=float(shift.max()),
        doubled_edges=int((ratio>2).sum()),max_edge_ratio=float(ratio.max()),
        max_extension=float(((ratio-1)*length).max()/height),
        floor=float((v[:,2].min()-rest[:,2].min())/height)))
    if frame%10==0:print(frame,counts,rows[-1]['doubled_edges'],flush=True)
summary=dict(samples=len(rows),pairs=len(pairs),triangles={k:len(v) for k,v in faces.items()},
    tested_triangles=sum(map(len,faces.values())),total_triangles=len(tri),
    collision_frames=sum(any(row['contacts'].values()) for row in rows[:-1]),
    max_extension=max(row['max_extension'] for row in rows),
    peak_doubled_edges=max(row['doubled_edges'] for row in rows),
    rest=rows[0]['peak_motion'],loop=rows[-1]['peak_motion'])
(out/'audit.json').write_text(json.dumps(dict(summary=summary,frames=rows),indent=2))
if max(summary['rest'],summary['loop'])>1e-5:raise ValueError('Rest mismatch')
