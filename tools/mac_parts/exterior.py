"""Resample only outward-visible triangles as HoloPart inputs, never edit the asset."""
import os,sys
from pathlib import Path
import numpy as np
import trimesh
from igl.embree import ambient_occlusion

def exterior(mesh):
    v,f=mesh.vertices.astype(float),mesh.faces.astype(np.int64)
    normals=mesh.face_normals.copy()
    points=mesh.triangles_center+normals*1e-5
    score=ambient_occlusion(v,f,points,normals,24)
    return (score<.975)&(mesh.area_faces>1e-13)

def prepare(case):
    src=Path(os.environ['D'])/'dense'/case
    root=Path(os.environ['R'])/case
    root.mkdir()
    z=np.load(src/'conditions.npz')
    labels=np.load(src/'labels.npy')
    orig=np.load(Path(os.environ['B'])/case/'target.npz')
    mesh=trimesh.Trimesh((orig['v']-z['center'])/z['scale'],orig['f'],process=False)
    keep=exterior(mesh)
    np.save(root/'visible',keep)
    scene=trimesh.Scene()
    for i in np.unique(labels):
        selected=(labels==i)&keep
        print(case,i,selected.sum(),(labels==i).sum(),flush=True)
        if not selected.any():raise ValueError('no visible area')
        part=mesh.submesh([np.flatnonzero(selected)],append=True,repair=False)
        scene.add_geometry(part,geom_name=f'part{i}',node_name=f'part{i}')
    scene.export(root/'visible.glb')
    from holo_data import prepare_data
    a=prepare_data(str(root/'visible.glb'),device='cpu')
    assert list(a['part_id_list'])==list(z['part_id_list'])
    local=a['part_cond'].numpy().copy()
    local[:,:,:3]=(local[:,:,:3]-z['part_center_list'][:,None,:])/z['part_scale_list'][:,None,None]
    np.savez(root/'visible.npz',part=a['part_cond'].numpy(),whole=a['whole_cond'].numpy(),local=local)

def encode(case,indices):
    from encode import network, PartEncoder, torch
    root=Path(os.environ['R'])
    z=np.load(root/case/'visible.npz')
    model=network(PartEncoder,'part_encoder')
    with torch.inference_mode():
        for i in indices:
            out=root/f'{case}-{i}'
            out.mkdir(exist_ok=True)
            a,b=model(*(torch.from_numpy(z[k][i:i+1]).to('mps',dtype=torch.float16) for k in ('part','whole','local')))
            assert torch.isfinite(a).all() and torch.isfinite(b).all()
            np.savez(out/'cond-visible',whole=a.cpu().numpy(),part=b.cpu().numpy())

if __name__=='__main__':
    if sys.argv[1]=='prepare':prepare(sys.argv[2])
    elif sys.argv[1]=='encode':encode(sys.argv[2],map(int,sys.argv[3:]))
