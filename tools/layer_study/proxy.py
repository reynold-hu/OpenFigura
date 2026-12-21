"""Build a watertight clothed mannequin from a Z-up Mixamo rig, independent of shell normals."""
import json
from pathlib import Path
import sys
import numpy as np
from scipy.ndimage import gaussian_filter
from skimage.measure import marching_cubes
import trimesh

src,out = map(Path,sys.argv[-2:])
out.mkdir()
j = {k:np.array(v) for k,v in json.loads((src/'joints.json').read_text()).items()}
s = np.linalg.norm(j['Hips']-j['Neck'])
segments = [('Hips','Spine',.20,.17),('Spine','Spine1',.17,.18),
            ('Spine1','Spine2',.18,.20),('Spine2','Neck',.19,.08),
            ('Neck','Head',.073,.074)]
for side in ('Left','Right'):
    segments.extend([('Hips',side+'UpLeg',.16,.128),('Spine2',side+'Shoulder',.154,.105)])
    for a,b,r,t in [('UpLeg','Leg',.128,.088),('Leg','Foot',.09,.066),
                    ('Shoulder','Arm',.105,.094),('Arm','ForeArm',.094,.073),
                    ('ForeArm','Hand',.073,.052)]:
        segments.append((side+a,side+b,r,t))
step = s/39
pts = np.array([j[a] for pair in segments for a in pair[:2]])
lo = pts.min(0)-s*.28
shape = np.ceil((pts.max(0)+s*.28-lo)/step).astype(int)
if shape.prod()>12000000 or step<1e-7:
    raise ValueError('bad rig scale')
field = np.full(shape,s)
def distance(x,a,b,r,t):
    u = j[b]-j[a]
    h = np.clip(((x-j[a])*u).sum(-1) / max(u@u,1.e-14),0,1)
    return np.linalg.norm(x-j[a]-h[...,None]*u,axis=-1) - s*(r+(t-r)*h)
for a,b,r,t in segments:
    start=np.floor((np.minimum(j[a],j[b])-lo-s*.265)/step).astype(int)
    stop=np.ceil((np.maximum(j[a],j[b])-lo+s*.265)/step).astype(int)
    sl=tuple(map(slice,start,stop))
    x=lo+(np.indices(stop-start).transpose(1,2,3,0)+start)*step
    field[sl]=np.minimum(field[sl],distance(x,a,b,r,t))
v,f,_,_=marching_cubes(gaussian_filter(field,1.15),level=0,allow_degenerate=False)
v=v*step+lo
mesh=trimesh.Trimesh(v,f,process=False)
mesh.fix_normals()
if not mesh.is_volume or mesh.body_count!=1:
    raise ValueError('proxy is not a single closed solid')
d=np.stack([distance(v,*seg) for seg in segments],axis=1)
w=np.exp(-(d-d.min(axis=1,keepdims=True))/(.024*s))
bones=list(dict.fromkeys(a for a,*_ in segments))
weights=np.stack([w[:,[a==b for a,*_ in segments]].sum(1) for b in bones],axis=1)
weights[weights<np.partition(weights,-4,axis=1)[:,[-4]]]=0
weights/=weights.sum(1,keepdims=True)
np.savez(out/'core',v=v,f=mesh.faces,w=weights,bones=bones)
print('solid',mesh.is_volume,'parts',mesh.body_count,'triangles',len(f),'volume',mesh.volume)
