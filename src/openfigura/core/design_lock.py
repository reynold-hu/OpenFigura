"""Compare aligned front views at fixed reference coordinates. No pose fitting."""
from pathlib import Path


def measure(reference: Path, candidate: Path) -> dict:
    import numpy as np
    from PIL import Image

    def rgba(path):
        with Image.open(path) as im:
            if "A" not in im.getbands():
                raise ValueError("Expected transparent calibrated views")
            return np.asarray(im.convert("RGBA").resize((768,768)),dtype=float)/255
    ref, test = rgba(reference), rgba(candidate)
    a,b = ref[:,:,3]>.5, test[:,:,3]>.5
    y,x = np.where(a)
    if len(y)<1024 or a.all() or not b.any():
        raise ValueError("Missing foreground mask")
    left,right,top,bottom = x.min(), x.max()+1, y.min(), y.max()+1
    yy,xx=np.indices(a.shape)
    u=(xx-left)/(right-left)
    v=(yy-top)/(bottom-top)
    result={}
    for name,start,end in [("full",0,1),("head",0,.2),("upper",.2,.5),
                           ("hands",.5,.59),("lower",.59,.95),("feet",.95,1)]:
        band=(v>=start)&(v<end)
        if name=="full":
            band=np.ones_like(a)
        if name=="hands":
            band &= abs(u-.5)>.32
        shared=a&b&band
        union=(a|b)&band
        if not (a&band).any():
            result[name]=None
            continue
        delta=np.abs(ref[shared,:3]-test[shared,:3])
        result[name]={"iou":float(shared.sum()/union.sum()),
                      "rgb_mae":float(delta.mean()) if delta.size else 1.,
                      "changed_fraction":float((delta.mean(axis=1)>.15).mean()) if delta.size else 1.}
    # Small high-contrast details in the head band are easy to lose in full-frame averages.
    head=(v>=0)&(v<.2)
    for key,fn in [("contrast",lambda rgb:rgb.mean(axis=2)<.22),
                   ("red_accent",lambda rgb:(rgb[:,:,0]-rgb[:,:,1]>.30)&(rgb[:,:,1]<.40))]:
        before=fn(ref[:,:,:3])&head&a
        after=fn(test[:,:,:3])&head&b
        result[key]=float((before&after).sum()/before.sum()) if before.sum()>=16 else None
    return result


def violations(scores, *, frozen=False):
    # Conservative initial policy for upright, full-length portraits only.
    limits = {"full":.97,"head":.96,"upper":.95,"lower":.95,"hands":.82,"feet":.87} if frozen else {
        "full":.90,"head":.85,"upper":.86,"lower":.86,"hands":.65,"feet":.70}
    failures=[]
    for name,limit in limits.items():
        region=scores[name]
        if region is None:
            failures.append(name+".missing")
            continue
        if region["iou"]<limit:
            failures.append(name+".silhouette")
        if region["rgb_mae"]>(.035 if frozen else .11):
            failures.append(name+".color")
        if region["changed_fraction"]>(.08 if frozen else .24):
            failures.append(name+".details")
    for key in ("contrast","red_accent"):
        if scores[key] is not None and scores[key]<(.90 if frozen else .5):
            failures.append(key)
    return failures
