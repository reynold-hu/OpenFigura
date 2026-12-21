"""Close simple new cut loops only. Keep UV corners, weights and vertex positions."""
from pathlib import Path
import numpy as np, os, sys, json, igl
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from seams import loops

def cap(v,f,w,labels,part,old,existing):
    sub=f[labels==part]
    rings,total=loops(sub)
    edges=igl.boundary_facets(sub)[0]
    nxt=dict(edges.tolist())
    triangles=[]
    accepted=0
    for ring in rings:
        ids=[int(ring[0])]
        for _ in range(len(ring)-1):
            if ids[-1] not in nxt:break
            ids.append(nxt[ids[-1]])
        if len(set(ids))!=len(ring) or nxt.get(ids[-1])!=ids[0]:continue
        if any(tuple(sorted((i,nxt[i]))) in old for i in ids):continue
        pts=v[ids]
        center=pts.mean(0)
        axes=np.linalg.svd(pts-center,full_matrices=False)[2]
        projected=(pts-center)@axes[:2].T
        radius=np.linalg.norm(pts-center,axis=1).max()
        if radius==0 or np.abs((pts-center)@axes[-1]).max()>.45*radius:continue
        if np.linalg.norm(w[ids]-w[ids].mean(0),ord=1,axis=1).max()>.8:continue
        import mapbox_earcut
        indices=mapbox_earcut.triangulate_float64(projected,np.array([len(ids)],dtype='uint32')).reshape(-1,3)
        if len(indices)!=len(ids)-2:continue
        if not any(a==1 and b==0 for tri in indices for a,b in zip(tri,np.roll(tri,-1))):
            indices=indices[:,::-1]
        patch=np.array(ids)[indices]
        if igl.doublearea(v,patch).min()<1e-13:continue
        # Avoid introducing a third incident face or bridging an existing triangle.
        inner=np.unique(np.sort(np.concatenate([patch[:,[0,1]],patch[:,[1,2]],patch[:,[2,0]]]),axis=1),axis=0,return_counts=True)
        if any(tuple(e) in existing for e in inner[0][inner[1]==2]):continue
        triangles.extend(patch)
        accepted+=len(ids)
    return np.asarray(triangles,dtype=int).reshape(-1,3),total,accepted

if __name__=='__main__':
    for case in sys.argv[1:]:
        d=Path(os.environ['A'])/case
        z=np.load(Path(os.environ['B'])/case/'target.npz')
        v,f,w=z['v'].astype(float),z['f'].astype(np.int64),z['w']
        labels=np.load(d/'labels.npy')
        # UV seams may duplicate vertices. Join only identical positions AND weights.
        _,idx,inv=np.unique(np.column_stack((v,w)),axis=0,return_index=True,return_inverse=True)
        f=inv.ravel()[f]
        v,w=v[idx],w[idx]
        np.save(d/'vertex_ids',idx)
        np.save(d/'faces',f)
        old={tuple(sorted(e)) for e in igl.boundary_facets(f)[0]}
        for i in np.unique(labels):
            selected=f[labels==i]
            ringids=np.unique(igl.boundary_facets(selected)[0])
            near=selected[np.isin(selected,ringids).sum(1)>=2]
            existing={tuple(sorted((a,b))) for t in near for a,b in zip(t,[t[1],t[2],t[0]])}
            patch,total,closed=cap(v,f,w,labels,i,old,existing)
            remain=len(igl.boundary_facets(np.vstack([selected,patch]))[0])
            assert total-closed==remain
            print(case,i,total,closed,remain,len(patch),flush=True)
            np.save(d/f'patch-{i}',patch)
