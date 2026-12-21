"""Freeze baseline label correspondence and compare predictions without re-labeling."""
import os,sys,json
from pathlib import Path
import numpy as np, trimesh
from scipy.spatial import cKDTree
from screen import reject
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'third_party/robust-skin-weights/src'))
from utils import find_closest_point_on_surface,interpolate_attribute_from_bary

def compare(case,i):
    root=Path(os.environ['R'])/f'{case}-{i}'
    d=Path(os.environ['D'])/'dense'/case
    src=np.load(Path(os.environ['B'])/case/'target.npz')
    mask=np.load(d/'labels.npy')==i
    keep=np.load(root.parent/case/'visible.npy')
    v,f,w=src['v'].astype(float),src['f'].astype(np.int64),src['w']
    height=np.ptp(v[:,2])
    ref=trimesh.Trimesh(v,f[mask],process=False)
    skin=trimesh.Trimesh(v,f[mask & keep],process=False)
    aa=trimesh.sample.sample_surface(ref,12000,seed=42)[0]
    outer=trimesh.sample.sample_surface(skin,12000,seed=42)[0]
    selected=f[mask][ref.area_faces>5e-14]
    runs={'raw-12-64':d/f'complete-{i}.npz'}
    runs.update({p.stem:p for p in root.glob('*-*-*.npz') if not p.name.startswith('bound-')})
    rows={}
    for name,path in sorted(runs.items()):
        a=np.load(path)
        m=trimesh.Trimesh(a['v'],a['f'],process=False)
        bb=trimesh.sample.sample_surface(m,12000,seed=42)[0]
        comp=m.split(only_watertight=False,repair=False)
        largest=max(comp,key=lambda x:x.area)
        row=dict(original_area=float(ref.area),reconstructed_area=float(m.area),
            original_to_output_p95=float(np.percentile(cKDTree(bb).query(aa)[0],95)/height),
            output_to_original_p95=float(np.percentile(cKDTree(aa).query(bb)[0],95)/height),
            visible_to_output_p95=float(np.percentile(cKDTree(bb).query(outer)[0],95)/height),
            largest_area_fraction=float(largest.area/m.area),
            connected_components=int(m.body_count),closed=bool(m.is_watertight))
        row['reject']=reject(row)
        rows[name]=row
        print(case,i,name,m.body_count,round(m.area/ref.area,3),round(row['visible_to_output_p95'],4),row['reject'])
        dist,ids,_,bary=find_closest_point_on_surface(m.vertices,v,selected)
        weights=interpolate_attribute_from_bary(w,bary,ids,selected).clip(0,1)
        top=np.argpartition(weights,-4,axis=1)[:,-4:]
        out=np.zeros_like(weights)
        np.put_along_axis(out,top,np.take_along_axis(weights,top,axis=1),axis=1)
        out/=out.sum(axis=1,keepdims=True)
        assert np.isfinite(out).all()
        np.savez(root/f'bound-{name}',v=m.vertices,f=m.faces,w=out)
    (root/'metrics.json').write_text(json.dumps(rows,indent=2))

if __name__=='__main__':
    for item in sys.argv[1:]:
        n,i=item.split(':')
        compare(n,int(i))
