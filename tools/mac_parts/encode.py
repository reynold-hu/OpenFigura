"""Cache the real HoloPart conditioning network, one part at a time on Metal."""
import sys,os,time
from pathlib import Path
import numpy as np,torch
from safetensors.torch import load_file
from holopart.models.part_encoders import PartEncoder
from holopart.pipelines.pipeline_holopart import HoloPartPipeline
from holopart.models.autoencoders import TripoSGVAEModel
from holopart.models.transformers import TripoSGDiTModel
weights=Path(os.environ['W'])/'HoloPart'
def network(cls,sub,device='mps'):
    path=weights/sub
    with torch.device('meta' if sub=='transformer' else 'cpu'):
        m=cls.from_config(cls.load_config(path))
    print(sub,m.load_state_dict(load_file(path/'diffusion_pytorch_model.safetensors'),strict=True,assign=True))
    return m.eval().to(device=device,dtype=torch.float16 if device=='mps' else torch.float32)

if __name__=='__main__':
    m=network(PartEncoder,'part_encoder')
    with torch.inference_mode():
        for case in sys.argv[1:]:
            d=Path(os.environ['D'])/'dense'/case
            z=np.load(d/'conditions.npz')
            part,whole,local=[torch.tensor(z[k]) for k in ('part_cond','whole_cond','part_local_cond')]
            for i in range(len(part)):
                path=d/f'cond-{i}.npz'
                if path.exists():continue
                start=time.time()
                a,b=m(part[i:i+1].half().to('mps'),whole[i:i+1].half().to('mps'),local[i:i+1].half().to('mps'))
                a,b=a.cpu().numpy(),b.cpu().numpy()
                assert np.isfinite(a).all() and np.isfinite(b).all()
                print(case,i,a.shape,b.shape,time.time()-start,flush=True)
                np.savez(path,whole=a,part=b)
