from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont

root = Path(sys.argv[1])
def font(size):
    return ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',size)
for case,title in [('bunny','兔子角色'),('scifi','科幻角色'),('xiaoman','小满')]:
    d=root/case
    for i in [17]+list(range(1,17)):
        board=Image.new('RGB',(2048,640),'#f5f5f3')
        draw=ImageDraw.Draw(board)
        draw.rectangle((0,0,2048,58),fill='#182637')
        draw.text((28,10),title+'    /    衣物分层测试',font=font(32),fill='white')
        draw.text((2010,28),'OpenFigura   /   Blender   /   %02d'%i,font=font(24),anchor='rm',fill='#c5e9df')
        for j,(mode,label) in enumerate(zip(['source','outfit','proxy','combined'],['原模型','独立外衣','身体代理层','重新组合'])):
            path=d/f'{mode}-{i:02}.png'
            if not path.exists():break
            pic=Image.open(path).convert('RGBA')
            x=j*512
            board.paste(pic,(x,108),pic)
            draw.text((x+256,105),label,font=font(32),fill='#1a3039',anchor='mm')
            if j:draw.line((x,80,x,610),fill='#ccd4d9')
        else:
            board.resize((1536,480),Image.Resampling.LANCZOS).save(d/f'board-{i:02}.png')
            if i==17:
                board.resize((1152,360),Image.Resampling.LANCZOS).save(root/f'{case}.png')
