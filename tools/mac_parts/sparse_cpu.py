"""Inference-only CPU adapter for the single Sonata SubMConv3d layout."""
import itertools
from types import SimpleNamespace
import torch
from torch import nn

class DropPath(nn.Identity):
    def forward(self,x):
        if self.training:
            raise RuntimeError('evaluation only')
        return x

def segment_csr(x,ptr,reduce):
    return torch.segment_reduce(x,reduce,offsets=ptr.long())

class SparseConvTensor:
    def __init__(self,features,indices,spatial_shape,batch_size):
        self.features,self.indices=features,indices
        self.pairs=None

    def replace_feature(self,x):
        self.features=x
        return self

    def neighbors(self):
        if self.pairs is None:
            v=self.indices.long()
            stride=int(v.max())+4
            scale=torch.tensor([stride**3,stride**2,stride,1])
            keys=(v+1)@scale
            ordered,perm=keys.sort()
            self.pairs=[]
            for offset in itertools.product(range(-1,2),repeat=3):
                query=keys+torch.tensor(offset)@scale[1:]
                loc=torch.searchsorted(ordered,query).clamp_max(len(keys)-1)
                dst=(ordered[loc]==query).nonzero().flatten()
                self.pairs.append((dst,perm[loc[dst]]))
        return self.pairs

class SubMConv3d(nn.Module):
    def __init__(self,cin,cout,kernel_size,bias,indice_key):
        super().__init__()
        assert kernel_size==3 and bias
        self.weight=nn.Parameter(torch.empty(cout,3,3,3,cin))
        self.bias=nn.Parameter(torch.zeros(cout))
    def forward(self,x):
        y=self.bias.expand(len(x.features),-1).clone()
        for (dst,src),w in zip(x.neighbors(),self.weight.flatten(1,3).unbind(1)):
            if len(dst):
                y[dst]+=x.features[src]@w.T
        return x.replace_feature(y)

modules=SimpleNamespace(is_spconv_module=lambda m:isinstance(m,SubMConv3d))
