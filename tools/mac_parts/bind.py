"""Transfer weights within each corresponding part using upstream barycentric interpolation."""
from pathlib import Path
import sys,os
import numpy as np, trimesh
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'third_party/robust-skin-weights/src'))
from utils import find_closest_point_on_surface,interpolate_attribute_from_bary

for n in sys.argv[1:]:
    d=Path(os.environ['D'])/'dense'/n
    src=np.load(Path(os.environ['B'])/n/'target.npz')
    labels=np.load(d/'labels.npy')
    v,f,w=src['v'].astype(float),src['f'].astype(np.int64),src['w']
    for i in np.unique(labels):
        path=d/f'complete-{i}.npz'
        if not path.exists():continue
        dest=d/f'bound-{i}.npz'
        if dest.exists():continue
        mesh=np.load(path)
        target=mesh['v'].astype(float)
        selected=f[labels==i]
        tri=v[selected]
        good=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)>1.e-13
        selected=selected[good]
        dist,ids,_,bary=find_closest_point_on_surface(target,v,selected)
        transferred=interpolate_attribute_from_bary(w,bary,ids,selected).clip(0,1)
        keep=np.argpartition(transferred,-4,axis=1)[:,-4:]
        result=np.zeros_like(transferred)
        np.put_along_axis(result,keep,np.take_along_axis(transferred,keep,1),1)
        result/=result.sum(1,keepdims=True)
        assert np.isfinite(result).all()
        np.savez(dest,v=target,f=mesh['f'],w=result,dist=np.sqrt(dist))
        print(n,i,len(target),np.percentile(np.sqrt(dist),95)/np.ptp(v[:,2]))
