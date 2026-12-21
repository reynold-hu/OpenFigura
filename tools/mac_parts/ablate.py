"""One factor at a time, same P3 masks, random seed and part frame."""
import os,sys,time,json
from pathlib import Path
import numpy as np,torch,trimesh
from complete import CachedPipeline,RectifiedFlowScheduler,hierarchical_extract_geometry
from encode import network,TripoSGVAEModel,TripoSGDiTModel,weights

@torch.inference_mode()
def run(case,index,jobs):
    src=Path(os.environ['D'])/'dense'/case
    out=Path(os.environ['R'])/f'{case}-{index}'
    out.mkdir(exist_ok=True)
    z=np.load(src/'conditions.npz')
    assert z['part_id_list'][index]==f'part{index}'
    vae=network(TripoSGVAEModel,'vae')
    pipe=None
    for job in jobs:
        mode,steps,size=job.split('-')
        steps,size=int(steps),int(size)
        assert size in (64,128)
        dest=out/(job+'.npz')
        if dest.exists():raise FileExistsError(dest)
        cache=out/f'{mode}-{steps}.npy'
        start=time.monotonic()
        print('start',job,flush=True)
        if cache.exists():
            latent=torch.from_numpy(np.load(cache)).to('mps')
        else:
            if pipe is None:
                model=network(TripoSGDiTModel,'transformer')
                pipe=CachedPipeline(vae,model,RectifiedFlowScheduler.from_pretrained(weights/'scheduler'),None)
                pipe.set_progress_bar_config(disable=True)
            ctx=np.load(src/f'cond-{index}.npz' if mode=='raw' else out/f'cond-{mode}.npz')
            part,whole=[torch.from_numpy(ctx[k]).to('mps') for k in ('part','whole')]
            latent=pipe(part_surface=part,whole_surface=whole,num_inference_steps=steps,
                        generator=torch.Generator(device='cpu').manual_seed(42),output_type='latent').samples
            assert torch.isfinite(latent).all()
            np.save(cache,latent.cpu().numpy())
        def query(points):
            return vae.decode(latent,sampled_points=points,num_chunks=2048,to_cpu=True).sample
        depth=size.bit_length()-1
        (v,f),=hierarchical_extract_geometry(query,torch.device('cpu'),bounds=1.05,dense_octree_depth=depth,hierarchical_octree_depth=depth)
        if v is None:
            print('empty reconstruction',job)
            continue
        v=(v*z['part_scale_list'][index]+z['part_center_list'][index])*z['scale']+z['center']
        m=trimesh.Trimesh(v,f,process=False)
        if m.volume<0:f=f[:,::-1].copy()
        np.savez(dest,v=v,f=f,steps=steps,closed=m.is_watertight)
        print(job,len(f),m.body_count,m.area,time.monotonic()-start,flush=True)
        torch.mps.empty_cache()
if __name__=='__main__':run(sys.argv[1],int(sys.argv[2]),sys.argv[3:])
