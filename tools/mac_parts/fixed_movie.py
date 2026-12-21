from pathlib import Path
import os,json
from PIL import Image,ImageDraw,ImageFont
r=Path(os.environ['R'])
base=Path(os.environ['D'])/'dense'
font=lambda size:ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',size)
summary={}
for case,title in [('xiaoman','小满 · 上衣与裤子'),('bunny','兔子 · 主体'),('scifi','科幻角色 · 装甲区域')]:
    d=r/case
    summary[case]={}
    modes=['raw-12-64','visible-12-128','smooth']
    for k in modes:
        stats=json.loads((d/(k+'.json')).read_text())
        assert len(stats)==17
        summary[case][k]=sum(any(row.values()) for row in stats.values())
    for i in range(1,18):
        canvas=Image.new('RGB',(1600,500),'#f1f3f5')
        draw=ImageDraw.Draw(canvas)
        draw.rectangle((0,0,1600,52),fill='#182b37')
        draw.text((24,10),title,font=font(26),fill='white')
        draw.text((1574,25),f'OpenFigura   /   Blender   /   {i:02}',anchor='rm',font=font(21),fill='#aceadb')
        for j,(k,label) in enumerate(zip(['seg']+modes,['原分区','原采样 64³','外露采样 128³','再修正蒙皮 128³'])):
            path=(d if j else base/case)/f'{k}-{i:02}.png'
            im=Image.open(path).convert('RGBA').resize((400,400),Image.Resampling.LANCZOS)
            canvas.paste(im,(400*j,93),im)
            draw.text((400*j+200,84),label,font=font(24),anchor='mm',fill='#142635')
            if j:draw.line((400*j,70,400*j,480),fill='#ccd6d9')
        canvas.save(d/f'fixed-{i:02}.png')
        if i==17:canvas.save(r/f'{case}-fixed.png')
(r/'fixed-contacts.json').write_text(json.dumps(summary,indent=2))
