"""P3-SAM native masks, reduced FPS prompt count. No semantic supervision."""
import sys, time, os, json
from pathlib import Path
import numpy as np, torch, trimesh, fpsample
from scipy.spatial import cKDTree
from safetensors.torch import load_file
import infer

torch.set_num_threads(5)
torch.manual_seed(42)
model=infer.P3SAM()
print(torch.nn.Module.load_state_dict(model,load_file(str(Path(os.environ['W'])/'Hunyuan3D-Part/p3sam/p3sam.safetensors')),strict=True))
model.eval()
for case in sys.argv[1:]:
    start=time.time()
    dst=Path(os.environ['D'])/case
    dst.mkdir(exist_ok=True)
    z=np.load(Path(os.environ['B'])/case/'target.npz')
    mesh=trimesh.Trimesh(z['v'],z['f'],process=False)
    np.random.seed(42)
    torch.manual_seed(42)
    pts,tri=trimesh.sample.sample_surface(mesh,49152,seed=42)
    x=infer.normalize_pc(pts)
    with torch.inference_mode():
        feat=infer.get_feat(model,x.copy(),mesh.face_normals[tri].copy())
        print(case,feat.shape,time.time()-start,flush=True)
        prompts=fpsample.fps_sampling(x,144,start_idx=0)
        masks=[]; scores=[]
        for ids in np.array_split(prompts,48):
            *pred,iou=infer.get_mask(model,feat,x,x[ids])
            stack=np.stack(pred,-1)
            for idx,col in enumerate(iou.argmax(1)):
                masks.append(stack[:,idx,col])
                scores.append(float(iou[idx,col]))
            print(len(scores),max(scores),time.time()-start,flush=True)
    np.savez(dst/'native',masks=masks,scores=scores,pts=pts,prompts=prompts)
    label=np.full(len(x),-1)
    parts=[]
    for i in np.argsort(scores)[::-1]:
        m=masks[i]
        add=m & (label<0)
        if add.sum()<max(90,.5*m.sum()) or m.mean()>.9:continue
        label[add]=len(parts)
        parts.append(dict(prompt=int(i),area=int(add.sum()),score=scores[i]))
    if len(parts)<2:raise ValueError('insufficient masks')
    valid=label>=0
    tree=cKDTree(pts[valid])
    face_ids=label[valid][tree.query(mesh.triangles_center,k=1)[1]]
    np.save(dst/'labels',face_ids)
    (dst/'parts.json').write_text(json.dumps(dict(parts=parts,coverage=valid.mean(),elapsed=time.time()-start),indent=2))
    print(case,len(parts),valid.mean(),flush=True)
