"""Make a contact-labelled side-by-side movie from the actual Cycles frames."""
import os,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
d=Path(os.environ['D'])
cases=['young','senior']
font=ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',24)
small=ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',19)
frames=[]
for n in cases:
    a=json.loads((d/f'{n}.json').read_text())
    frames.append(json.loads((d/'tasks'/n/a['directory']/'audit.json').read_text())['frames'])
(d/'video').mkdir(exist_ok=True)
for i in range(120):
    board=Image.new('RGB',(840,672),'#172834')
    draw=ImageDraw.Draw(board)
    label='原地走路' if i<48 else '深蹲' if i<86 else '抬手'
    draw.text((22,28),label,font=font,anchor='lm',fill='white')
    draw.text((818,28),f'OpenFigura    /    {i+1:03d}  •  120',font=small,anchor='rm',fill='#bbd9df')
    for j,n in enumerate(cases):
        img=Image.open(d/n/'frames'/f'frame-{i:03}.png')
        assert img.size==(420,560)
        board.paste(img,(420*j,56))
        counts=frames[j][i]['contacts']
        total=sum(counts.values())
        name=['小满','银围巾'][j]
        draw.text((420*j+20,644),name,font=font,anchor='lm',fill='white')
        draw.text((420*j+400,644),f'相交面配对  {total}',font=small,anchor='rm',fill='#ffc385' if total else '#bfdbda')
    board.save(d/'video'/f'frame-{i:03}.png')
