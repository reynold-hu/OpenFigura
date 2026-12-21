from pathlib import Path
import json,os,igl
import numpy as np
from PIL import Image,ImageDraw,ImageFont
a=Path(os.environ['A'])
font=lambda s:ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',s)
report={'status':'rejected','visual_approval':'pending','scifi':(a/'scifi/rejected.txt').read_text()}
for n,title in [('xiaoman','小满'),('bunny','兔子角色')]:
    d=a/'guard'/n
    rows=json.loads((d/'stats.json').read_text())
    assert len(rows)==17
    labels=np.load(d/'labels.npy')
    f=np.load(d/'faces.npy')
    before=after=added=0
    for i in np.unique(labels):
        part=f[labels==i]
        patch=np.load(d/f'patch-{i}.npy')
        before+=len(igl.boundary_facets(part)[0])
        after+=len(igl.boundary_facets(np.vstack((part,patch)))[0])
        added+=len(patch)
    delta=[]
    for frame in range(1,18):
        im=Image.new('RGB',(1440,568),'#f4f5f7')
        draw=ImageDraw.Draw(im)
        draw.rectangle((0,0,1440,55),fill='#182b37')
        draw.text((20,9),title+'   /   原材质分件测试',font=font(30),fill='white')
        draw.text((1416,28),f'OpenFigura   /   Blender   /   {frame:02}',font=font(20),anchor='rm',fill='#aceadb')
        for j,(mode,label) in enumerate([('input','原绑定'),('split','分件展开'),('patched','局部补面后')]):
            pic=Image.open(d/f'{mode}-{frame:02}.png').convert('RGBA')
            if j==0:ref=np.array(pic)
            if j==2:delta.append(float(np.mean(np.any(np.array(pic)!=ref,axis=2))))
            pic=pic.resize((480,480),Image.Resampling.LANCZOS)
            im.paste(pic,(480*j,85),pic)
            draw.text((240+480*j,91),label,font=font(26),anchor='mm',fill='#172637')
        im.save(d/f'board-{frame:02}.png')
        if frame==17:im.save(a/f'{n}.png')
    report[n]=dict(open_before=before,open_after=after,new_faces=added,max_pixel_delta_fraction=max(delta),
        max_vertex_error=max(r['max_position_error'] for r in rows.values()),max_new_contacts=max(r['cap_surface_contacts'] for r in rows.values()),peak_new_stretched=max(r['stretched'] for r in rows.values()))
print(report)
(a/'report.json').write_text(json.dumps(report,indent=2))
