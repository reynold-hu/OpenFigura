"""Generate candidate long-outfit labels and a connected inset underlayer."""
import sys
from pathlib import Path
import igl
import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import connected_components

src, out = map(Path, sys.argv[-2:])
out.mkdir()
z = np.load(src/'target.npz')
names = [s.split(':')[-1] for s in np.load(src/'groups.npy')]
skin = [n in ('Head','Neck') or any(k in n for k in ('Hand','ToeBase','Foot')) for n in names]
if not all(n in names for n in ('Head','LeftFoot','RightFoot','LeftHand','RightHand')):
    raise ValueError('Expected Mixamo groups')
raw = z['v']
v, inv = np.unique(raw.astype(float),axis=0,return_inverse=True)
inv = inv.ravel()
f = inv[z['f']]
w = z['w'][:,skin].sum(axis=1)
w = np.bincount(inv,weights=w)/np.bincount(inv)
a = igl.adjacency_matrix(f).astype(float)
a.resize((len(v),len(v)))
a = a + sparse.eye(len(v))
p = sparse.diags(1/np.asarray(a.sum(axis=1)).ravel()) @ a
height = np.ptp(v[:,2])
for _ in range(5):
    w = p @ w
outer = w[f].mean(axis=1)<.5
if outer.all() or not outer.any():
    raise ValueError('empty layer')
covered = np.ones(len(v),bool)
covered[f[~outer]] = False
# Smooth the covered area only. Keep a collar of shared seam positions.
t = covered.astype(float)
normal = igl.per_vertex_normals(v,f)
normal = np.nan_to_num(normal)
u = v.copy()
for _ in range(18):
    normal = p @ normal
    u = p @ u
    t = p @ t
normal /= np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1.e-9)
depth = .006 * height
inset = v + (u - v - depth*normal) * (t*covered)[:,None]
assert np.isfinite(inset).all()
print('outer',outer.sum(),'inner',len(v),'seam vertices',len(v)-covered.sum(),
      'source boundaries',len(igl.boundary_facets(f)[0]))
np.savez(out/'partition',outer=outer,positions=inset[inv].astype('f'),original=raw,triangles=z['f'])
