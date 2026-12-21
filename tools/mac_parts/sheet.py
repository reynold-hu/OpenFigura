from pathlib import Path
import sys
from PIL import Image,ImageDraw,ImageFont
d=Path(sys.argv[1])
names=['原绑定','P3-SAM 分区','拆件展开','HoloPart 补全后绑定']
modes=['original','seg','split','holo']
guard=sys.argv[-1]=='screened'
if guard:
    modes.append('screened')
    names.append('筛选后')
elif len(sys.argv)>2:
    modes=modes[:3]
def font(n):
    return ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',n)
for n,title in [('xiaoman','小满'),('scifi','科幻角色'),('bunny','兔子角色')]:
    root=d/n
    for i in range(1,18):
        board=Image.new('RGB',(480*len(modes),568),'#F1F3F5')
        draw=ImageDraw.Draw(board)
        draw.rectangle((0,0,board.width,58),fill='#142635')
        draw.text((25,12),title+'   /   抬臂测试',font=font(30),fill='white')
        draw.text((board.width-26,30),'OpenFigura    •    Blender    /    %02d'%i,anchor='rm',font=font(22),fill='#aceadb')
        for j,mode in enumerate(modes):
            im=Image.open(root/f'{mode}-{i:02}.png').convert('RGBA').resize((480,480),Image.Resampling.LANCZOS)
            board.paste(im,(480*j,85),im)
            draw.text((480*j+240,94),names[j],font=font(26),fill='#132f42',anchor='mm')
            if j:draw.line((480*j,80,480*j,548),fill='#d4dbdf')
        prefix='guard' if guard else ('board' if len(modes)==4 else 'segboard')
        board.save(root/f'{prefix}-{i:02}.png')
        if i==17:board.resize((board.width*2//3,378),Image.Resampling.LANCZOS).save(d/f'{n}-{prefix}.png')
