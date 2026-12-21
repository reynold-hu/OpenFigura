import torch
from sparse_cpu import SparseConvTensor,SubMConv3d,segment_csr

def check():
    torch.manual_seed(42)
    ids=(torch.rand(2,6,5,7)>.5).nonzero()
    x=torch.randn(len(ids),2)
    volume=torch.zeros(2,6,5,7,2)
    volume[tuple(ids.T)]=x
    m=SubMConv3d(2,3,3,True,'stage')
    with torch.no_grad():
        m.weight.normal_()
        m.bias.normal_()
        actual=m(SparseConvTensor(x,ids,None,2)).features
        expected=torch.nn.functional.conv3d(volume.movedim(-1,1),m.weight.movedim(-1,1),m.bias,padding=1)
        err=(expected.movedim(1,-1)[tuple(ids.T)]-actual).abs().max()
        print('max error',err.item())
        assert err<1e-5
        for op in ['mean','max']:
            y=segment_csr(x,torch.tensor([0,5,len(x)]),op)
            assert torch.allclose(y[0],getattr(torch,'a'+op if op=='max' else op)(x[:5],0))
if __name__=='__main__':check()
