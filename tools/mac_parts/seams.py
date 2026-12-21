"""Regularize face labels on welded adjacency. Never move source vertices."""
from pathlib import Path
import numpy as np
import igl
from scipy import sparse
from scipy.sparse.csgraph import connected_components

def loops(f):
    e=igl.boundary_facets(f)[0]
    if not len(e):return [],0
    ids,pairs=np.unique(e,return_inverse=True)
    edges=pairs.reshape(-1,2)
    graph=sparse.coo_matrix((np.ones(len(e)),edges.T),shape=(len(ids),)*2)
    n,c=connected_components(graph,directed=False)
    deg=np.bincount(edges.ravel())
    good=np.bincount(c,weights=deg!=2)==0
    return [ids[c==i] for i in np.flatnonzero(good)],len(e)

def segment(v,f,labels,steps=12):
    _,inv=np.unique(v,axis=0,return_inverse=True)
    faces=inv.ravel()[f]
    if len(igl.boundary_facets(faces)[0])>.1*len(f):
        raise ValueError('input has extensive open boundaries')
    a=igl.adjacency_matrix(faces).astype('f')
    a.resize((inv.max()+1,)*2)
    a=a+sparse.eye(len(a.indptr)-1,dtype='f')
    a=sparse.diags(1/np.asarray(a.sum(axis=1)).ravel())@a
    scores=np.zeros((a.shape[0],labels.max()+1),np.float32)
    for k in range(3):np.add.at(scores,(faces[:,k],labels),1)
    scores/=np.maximum(1,scores.sum(1,keepdims=True))
    for _ in range(steps):scores=a@scores
    refined=sum(scores[x] for x in faces.T).argmax(1)
    return refined,faces

if __name__=='__main__':
    import os,sys
    for n in sys.argv[1:]:
        z=np.load(Path(os.environ['B'])/n/'target.npz')
        labels=np.load(Path(os.environ['D'])/'dense'/n/'labels.npy')
        out=Path(os.environ['A'])/n
        out.mkdir()
        try:new,f=segment(z['v'],z['f'],labels)
        except ValueError as exc:
            print(n,exc)
            (out/'rejected.txt').write_text(str(exc))
            continue
        print(n,np.mean(new!=labels))
        for i in np.unique(labels):
            rings,b=loops(f[new==i])
            print(i,(new==i).sum(),b,len(rings),sorted(map(len,rings),reverse=True)[:8])
        np.save(out/'labels',new)
