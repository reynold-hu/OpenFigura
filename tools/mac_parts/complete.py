"""Local HoloPart inference with precomputed embeddings, bounded VAE queries."""
from encode import *
from holopart.schedulers.scheduling_rectified_flow import RectifiedFlowScheduler
from holopart.inference_utils import hierarchical_extract_geometry
import trimesh

def decode(m,latent):
    def query(points):
        return m.decode(latent,sampled_points=points,num_chunks=2048,to_cpu=True).sample
    (v,f),=hierarchical_extract_geometry(query,torch.device('cpu'),bounds=1.05,dense_octree_depth=6,hierarchical_octree_depth=6)
    if v is None or not np.isfinite(v).all():
        raise ValueError('invalid zero surface')
    return v,f

class CachedPipeline(HoloPartPipeline):
    def encode_context_local(self,part,whole,local,noise,device):
        return part,whole,torch.zeros_like(part),torch.zeros_like(whole)

def main():
    steps=int(os.environ.get('STEPS','12'))
    vae=network(TripoSGVAEModel,'vae')
    if sys.argv[1]=='test':
        print(decode(vae,torch.randn(1,2048,64,device='mps',dtype=torch.float16))[0].shape)
        return
    model=network(TripoSGDiTModel,'transformer')
    scheduler=RectifiedFlowScheduler.from_pretrained(weights/'scheduler')
    pipe=CachedPipeline(vae,model,scheduler,None)
    pipe.set_progress_bar_config(disable=True)
    jobs=[]
    for case in sys.argv[1:]:
        d=Path(os.environ['D'])/'dense'/case
        z=np.load(d/'conditions.npz')
        for i,size in enumerate(np.bincount(np.load(d/'labels.npy'))):
            jobs.append((-size/len(np.load(d/'labels.npy')),case,d,i,z))
    for _,case,d,i,z in sorted(jobs):
        path=d/f'complete-{i}.npz'
        if path.exists():continue
        print('start',case,i,flush=True)
        t=time.monotonic()
        ctx=np.load(d/f'cond-{i}.npz')
        part,whole=[torch.from_numpy(ctx[k]).to('mps') for k in ('part','whole')]
        latent=pipe(part_surface=part,whole_surface=whole,num_inference_steps=steps,
                    generator=torch.Generator(device='cpu').manual_seed(42),output_type='latent').samples
        assert torch.isfinite(latent).all()
        print('denoised',time.monotonic()-t,flush=True)
        v,f=decode(vae,latent)
        v=(v*z['part_scale_list'][i]+z['part_center_list'][i])*z['scale']+z['center']
        mesh=trimesh.Trimesh(v,f,process=False)
        if mesh.volume<0:f=f[:,::-1].copy()
        np.savez(path,v=v,f=f,steps=steps,closed=mesh.is_watertight)
        print(case,i,len(f),mesh.is_watertight,time.monotonic()-t,flush=True)
        torch.mps.empty_cache()

if __name__=='__main__':
    with torch.inference_mode():main()
