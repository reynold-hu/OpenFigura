"""Headless variant of the upstream sphere/grid constant-weight example."""
from pathlib import Path
import sys
import numpy as np
import igl
from solve import find_matches_closest_surface, inpaint

def mesh(name):
    v, f = igl.read_triangle_mesh(str(Path(sys.argv[1]) / (name+'.obj')))
    v, f = igl.remove_unreferenced(v, f)[:2]
    return v, f, igl.per_vertex_normals(v, f)

x,t,m = mesh('sphere')
v,f,n = mesh('grid')
weights = np.tile([0.3, 0.7], (len(x), 1))
matched, guess = find_matches_closest_surface(x,t,m,v,f,n,weights,(.05*igl.bounding_box_diagonal(v))**2,30)
assert 0 < matched.sum() < len(v)
guess[~matched] = 0
w, ok = inpaint(v,f,guess,matched)
assert ok and np.allclose(w,[0.3,0.7])
print(len(v), matched.sum(), abs(w-[0.3,0.7]).max())
