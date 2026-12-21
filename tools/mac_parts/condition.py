"""Condition HoloPart on the entire P3-SAM segmentation and cache upstream tensors."""
import sys, os
from pathlib import Path
import numpy as np, trimesh, torch
from scipy.spatial import cKDTree
from holo_data import prepare_data

for n in sys.argv[1:]:
    root=Path(os.environ['D'])/'dense'/n
    z=np.load(Path(os.environ['B'])/n/'target.npz')
    labels=np.load(root/'labels.npy')
    v=z['v']
    center=(v.max(0)+v.min(0))/2
    scale=np.ptp(v,axis=0).max()/1.9
    mesh=trimesh.Trimesh((v-center)/scale,z['f'],process=False)
    parts=trimesh.Scene()
    for i in np.unique(labels):
        part=mesh.submesh([np.flatnonzero(labels==i)],append=True,repair=False)
        parts.add_geometry(part,geom_name=f'part{i}',node_name=f'part{i}')
    path=root/'parts.glb'
    parts.export(path)
    a=prepare_data(str(path),device='cpu')
    print(n,a['part_id_list'],a['part_cond'].shape)
    np.savez(root/'conditions',**{k:np.array(v) if not torch.is_tensor(v) else v.numpy() for k,v in a.items()},center=center,scale=scale)
