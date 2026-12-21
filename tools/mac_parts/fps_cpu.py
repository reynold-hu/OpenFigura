import torch, fpsample, numpy as np

def fps(x,batch,ratio,random_start=False):
    if random_start:
        raise ValueError('eval only')
    result=[]
    for i in batch.unique():
        ids=(batch==i).nonzero().flatten()
        arr=x[ids].detach().float().cpu().numpy().copy()
        indices=fpsample.fps_sampling(arr,int(np.ceil(len(arr)*ratio)),start_idx=0)
        result.append(ids[torch.tensor(indices.astype('int64'),device=x.device)])
    return torch.cat(result)
