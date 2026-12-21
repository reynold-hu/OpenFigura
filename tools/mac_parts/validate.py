"""Coverage and geometric fidelity are different. Compare corresponding surfaces."""
import numpy as np
from scipy.spatial import cKDTree
import trimesh,os,json
from pathlib import Path
for case in ('xiaoman','bunny','scifi'):
    root=Path(os.environ['D'])/'dense'/case
    z=np.load(Path(os.environ['B'])/case/'target.npz')
    labels=np.load(root/'labels.npy')
    height=np.ptp(z['v'][:,2])
    data=[]
    for i in np.unique(labels):
        p=root/f'complete-{i}.npz'
        if not p.exists():continue
        a=np.load(p)
        before=trimesh.Trimesh(z['v'],z['f'][labels==i],process=False)
        after=trimesh.Trimesh(a['v'],a['f'],process=False)
        aa,bb=[trimesh.sample.sample_surface(m,12000,seed=42)[0] for m in (before,after)]
        data.append(dict(part=int(i),original_area=float(before.area),reconstructed_area=float(after.area),
            original_to_output_p95=float(np.percentile(cKDTree(bb).query(aa)[0],95)/height),
            output_to_original_p95=float(np.percentile(cKDTree(aa).query(bb)[0],95)/height),
            connected_components=int(after.body_count),closed=bool(after.is_watertight)))
    print(case,len(data),[(x['part'],round(x['reconstructed_area']/x['original_area'],2),x['connected_components']) for x in data])
    if len(data)==len(np.unique(labels)):
        (root/'geometry.json').write_text(json.dumps(data,indent=2))
