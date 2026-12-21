"""Patch private, hash-verified working copies only. Do not redistribute Tencent code."""
from pathlib import Path
import shutil, sys, hashlib
d=Path(sys.argv[1])
src=d/'src'
p=d/'Hunyuan3D-Part'
h=d/'HoloPart'
for repo in (p,h):
    for row in (d/(repo.name+'.sha256')).read_text().splitlines():
        digest,name=row.split('  ',1)
        if hashlib.sha256((repo/name).read_bytes()).hexdigest()!=digest:
            raise ValueError(name)
notice='# OpenFigura modified this file for local CPU/Metal inference. See tools/mac_parts.\n'
shutil.copytree(p/'XPart/partgen/models/sonata',src/'sonata',dirs_exist_ok=True)
for f in (src/'sonata').glob('*.py'):
    s=f.read_text()
    t=s.replace('import spconv.pytorch as spconv','import sparse_cpu as spconv').replace('import torch_scatter','import sparse_cpu as torch_scatter').replace('from timm.layers import DropPath','from sparse_cpu import DropPath')
    if t!=s:f.write_text(notice+t)
m=(p/'P3-SAM/model.py').read_text()
m=m[m.index('def build_P3SAM'):m.index('self.iou_criterion')].rstrip()
m=m.replace(next(x for x in m.splitlines() if 'sonata.load(' in x),'''    self.sonata = sonata.model.PointTransformerV3(in_channels=9,order=("z","z-trans","hilbert","hilbert-trans"),enable_flash=False,enc_mode=True,traceable=True,mask_token=True)''')
a=(p/'P3-SAM/demo/auto_mask_no_postprocess.py').read_text()
a=a[a.index('class P3SAM'):a.index('def cal_iou')]
a=a[:a.index('    def load_state_dict')]+a[a.index('    def forward'):]
a=a.replace('.cuda()', '.cpu()')
(src/'infer.py').write_text(notice+'import sonata, torch, numpy as np\nimport torch.nn as nn\n'+m+'\n'+a)
shutil.copytree(h/'holopart',src/'holopart',dirs_exist_ok=True)
for f in (src/'holopart').rglob('*.py'):
    s=f.read_text()
    t=s.replace('from torch_cluster import fps','from fps_cpu import fps').replace('from transformers import CLIPModel','')
    if s!=t:f.write_text(notice+t)
s=(h/'scripts/inference_holopart.py').read_text()
s=s[s.index('NUM_SURFACE_SAMPLES ='):s.index('def simplify_mesh')]
s=s.replace('nearest(whole_surface_points_tensor, part_pcd[:, :3])','cKDTree(part_pcd[:, :3].cpu().numpy()).query(whole_surface_points_tensor.cpu().numpy())[1]')
s=s.replace('part_mesh.sample(NUM_SURFACE_SAMPLES, return_index=True)','trimesh.sample.sample_surface(part_mesh, NUM_SURFACE_SAMPLES, seed=42+i)')
s=s.replace('whole_mesh.sample(NUM_SURFACE_SAMPLES, return_index=True)','trimesh.sample.sample_surface(whole_mesh, NUM_SURFACE_SAMPLES, seed=42)')
s=s.replace('parts_mesh.dump(concatenate=True)','parts_mesh.to_geometry()')
(src/'holo_data.py').write_text(notice+'import torch, trimesh, numpy as np\nfrom scipy.spatial import cKDTree\n'+s)
f=src/'holopart/inference_utils.py'
s=f.read_text().replace('from diso import DiffDMC','')
s=s.replace('vertices / (2**hierarchical_octree_depth)', 'vertices / (2**hierarchical_octree_depth - 1)')
f.write_text(notice+s)
f=src/'holopart/models/part_encoders.py'
f.write_text(f.read_text().replace('np.random.default_rng(seed)','np.random.default_rng(42 if seed is None else seed)'))
