"""Compare the same rendered scans with the imported binding and three poses."""
import os,json,hashlib
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
d=Path(os.environ['D'])
names=['young','senior']
report=dict(status='rejected',visual_approval='pending')
font=ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',23)
def board(columns,file):
    w,h=302,402
    image=Image.new('RGB',(w*len(columns),2*h+58),'#1b2c36')
    draw=ImageDraw.Draw(image)
    for col,(label,path) in enumerate(columns):
        draw.text(((col+.5)*w,28),label,font=font,anchor='mm',fill='white')
        for row,name in enumerate(names):
            img=Image.open(d/name/path).convert('RGB')
            image.paste(img.resize((w,h),Image.Resampling.LANCZOS),(col*w,58+h*row))
    image.save(d/file)
board([('绑定前','static.png'),('绑定后','rest.png'),('原地走路','oblique-9.png'),('深蹲','oblique-66.png'),('抬手','front-102.png')],'comparison.png')
for n in names:
    a=json.loads((d/f'{n}.json').read_text())
    assert a['motion_sha256']==hashlib.sha256((d/n/'motion.glb').read_bytes()).hexdigest()
    data=json.loads((d/'tasks'/n/a['directory']/'audit.json').read_text())
    rows=data['frames']
    assert len(rows)==121 and len(rows[0]['contacts'])==11
    report[n]=dict(audit=data['summary'],motion=a['motion_sha256'],binding=a['binding'])
    x,y=[np.asarray(Image.open(d/n/(q+'.png')).convert('RGB'),float) for q in ['static','rest']]
    report[n]['rest_mae_8bit']=float(np.abs(x-y).mean())
    report[n]['by_clip']={}
    for label,i,j in [('walk',0,48),('squat',48,86),('raise',86,120)]:
        report[n]['by_clip'][label]=dict(frames=j-i,contacts=sum(any(r['contacts'].values()) for r in rows[i:j]),
            peak_doubled_edges=max(r['doubled_edges'] for r in rows[i:j]))
(d/'report.json').write_text(json.dumps(report,indent=2))
