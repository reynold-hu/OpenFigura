import sys,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
root=Path(sys.argv[1])
font=lambda size: ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',size)
modes=['original','nearest','inpaint']
for n,title in [('xiaoman','小满'),('scifi','科幻角色'),('bunny','兔子角色')]:
 d=root/n
 stats=json.loads((d/'motion.json').read_text())
 for i in range(1,18):
  sheet=Image.new('RGB',(1536,640),'#f5f5f3')
  draw=ImageDraw.Draw(sheet)
  draw.rectangle((0,0,1536,58),fill='#182637')
  draw.text((28,12),title+'    /    抬臂测试',font=font(30),fill='white')
  draw.text((1500,28),'OpenFigura   /   Blender   /   %02d'%i,font=font(23),anchor='rm',fill='#c5e9df')
  for j,(mode,label) in enumerate(zip(modes,['原绑定','普通权重迁移','上游权重补全'])):
   pic=Image.open(d/f'{mode}-{i}.png').convert('RGBA')
   x=j*512
   sheet.paste(pic,(x,68),pic)
   draw.text((x+256,97),label,font=font(25),fill='#1a3039',anchor='mm')
   draw.text((x+256,592),'拉伸三角面   '+str(stats[mode][str(i)]['stretched']),font=font(21),fill='#76432d',anchor='mm')
   if j:draw.line((x,80,x,610),fill='#ccd4d9')
  sheet.save(d/f'board-{i:02}.png')
  if i==17:sheet.resize((1080,450)).save(root/f'{n}.png')
