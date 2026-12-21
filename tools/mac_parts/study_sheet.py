from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import json,os
root=Path(os.environ['R'])
def font(size):
    return ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',size)
def board(file,title,lines):
    width=400*len(lines[0][1])
    sheet=Image.new('RGB',(width,70+len(lines)*456),'#f3f5f6')
    draw=ImageDraw.Draw(sheet)
    draw.rectangle((0,0,width,66),fill='#182b37')
    draw.text((25,14),title,font=font(32),fill='white')
    for row,(case,columns) in enumerate(lines):
        d=root/case
        metrics=json.loads((d/'metrics.json').read_text())
        for col,(key,label) in enumerate(columns):
            x=col*400
            y=70+row*456
            pic=Image.open(d/(key+'-1.png')).convert('RGBA').resize((390,390),Image.Resampling.LANCZOS)
            sheet.paste(pic,(x+5,y+32),pic)
            draw.text((x+200,y+32),label,font=font(26),anchor='mm',fill='#122d3f')
            if key!='source':
                m=metrics[key]
                text=f"{m['connected_components']} 个连通块   面积比 {m['reconstructed_area']/m['original_area']:.0%}"
                draw.text((x+200,y+422),text,font=font(22),anchor='mm',fill='#943e1b')
            if col:draw.line((x,y+14,x,y+435),fill='#ccd6d9')
            draw.line((0,y+454,width,y+454),fill='#ccd6d9')
    sheet.save(root/file)
board('steps.png','小满上衣   /   原始输入，固定随机种子',[('xiaoman-6',[(f'raw-{s}-{g}',f'{s} 步   {g}³') for s,g in [(12,64),(12,128),(25,64),(50,64)]])])
board('exterior.png','外露表面采样   /   12 步，固定随机种子',[(case,[('source',label),('raw-12-64','原采样 64³'),('visible-12-64','外露采样 64³'),('visible-12-128','外露采样 128³')]) for case,label in [('xiaoman-6','小满 · 上衣原件'),('xiaoman-0','小满 · 裤子原件'),('bunny-11','兔子 · 主体原件'),('scifi-1','科幻角色 · 原件')]])
