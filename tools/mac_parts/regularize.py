"""Reject abrupt weight jumps on generated geometry and inpaint with upstream solver."""
from pathlib import Path
import os,sys
import numpy as np
import igl
from scipy.sparse.csgraph import connected_components
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'third_party/robust-skin-weights/src'))
from utils import inpaint

def repair(v,f,w):
    graph=igl.adjacency_matrix(f.astype(np.int64)).tocsr()
    _,labels=connected_components(graph,directed=False)
    a,b=graph.nonzero()
    jump=np.abs(w[a]-w[b]).sum(1)
    bad=np.zeros(len(v),bool)
    bad[a[jump>0.55]]=True
    for _ in range(2):
        bad|=graph@bad.astype(float)>0
    bad &= np.isin(labels,labels[~bad])
    result=w.copy()
    if bad.any():
        result,ok=inpaint(v.astype(float),f.astype(np.int64),w,~bad)
        if not ok:raise ValueError('solver failed')
        result=result.clip(0,1)
        indices=np.argpartition(result,-4,axis=1)[:,:-4]
        np.put_along_axis(result,indices,0,axis=1)
        result/=result.sum(1,keepdims=True)
    assert np.isfinite(result).all()
    return result,int(bad.sum())

if __name__=='__main__':
    for d in Path(os.environ['R']).glob('*-*'):
        if not d.is_dir():continue
        mesh=np.load(d/'bound-visible-12-128.npz')
        v,f,w=mesh['v'],mesh['f'],mesh['w']
        result,count=repair(v,f,w)
        print(d.name,count,len(v))
        np.savez(d/'bound-smooth.npz',v=v,f=f,w=result)
