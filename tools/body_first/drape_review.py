"""Review the same poses and camera on both exports."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import os,json
d = Path(os.environ['D'])
previous = os.environ.get('PREVIOUS_DRAPE')
def folder_for(n,stage):
    if stage == 'raw' and previous:
        return Path(previous)/n/'dynamic'
    return d/n/stage

cases = ['young','senior']
motions = ['侧弯','双臂前伸','后屈腿'] if os.environ.get('HOLDOUT') == '1' else ['左右转身','鞠躬','单腿抬膝']
report = dict(status='rejected',visual_approval='pending')
for n in cases:
    def counts(stage):
        folder = folder_for(n,stage)
        assert len(list((folder/'game').glob('game-*.png'))) == 96
        frames = json.loads((folder/'contacts.json').read_text())['frames']
        return [sum(frames[str(i)].values()) for i in range(1,97)]
    before,after = counts('raw'),counts('dynamic')
    log = (d/n/'dynamic/morph.log').read_text()
    assert 'checked 96 frames' in log
    report[n] = dict(before=sum(before),after=sum(after),
                     worse=sum(a>b for a,b in zip(after,before)),
                     contacts=sum(a>0 for a in after),
                     by_motion={m:[sum(v[i*32:i*32+32]) for v in (before,after)]
                                for i,m in enumerate(motions)})
    for stage in ('raw','dynamic'):
        layers = json.loads((folder_for(n,stage)/'layers.json').read_text())
        assert len(layers)==96
        report[n]['previous' if previous and stage=='raw' else stage] = {part:sum(sum(count for name,count in row.items() if name.startswith(part))
                               for row in layers.values()) for part in ('Trouser','Scarf tail')}
    settle = json.loads((d/n/'dynamic/settle.json').read_text())
    last = settle['frame_delta_m'][-5:]
    assert len(last)==5 and all(last)
    report[n]['preroll_peak_last5_mm'] = round(1000*max(max(v.values()) for v in last),4)
    report[n]['blockers'] = []
    if os.environ.get('HOLDOUT') == '1':
        for stage in ('raw','dynamic'):
            rows = json.loads((folder_for(n,stage)/'hold.json').read_text())
            assert len(rows)==4 and all(rows)
            report[n][stage+'_hold_mm'] = max(max(row.values()) for row in rows)
        if report[n]['dynamic_hold_mm']>1:
            report[n]['blockers'].append('hold_jitter')
    if report[n]['contacts']:
        report[n]['blockers'].append('body_contacts')
    if any(report[n]['dynamic'].values()):
        report[n]['blockers'].append('layer_contacts')
    if report[n]['preroll_peak_last5_mm'] > 1:
        report[n]['blockers'].append('unsettled')
if not any(report[n]['blockers'] for n in cases):
    report['status'] = 'needs_review'
(d/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
font=lambda size:ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',size)
for f in range(1,97):
    canvas=Image.new('RGB',(1600,612),'#f1f3f4')
    draw=ImageDraw.Draw(canvas)
    draw.rectangle((0,0,1600,56),fill='#142837')
    draw.text((24,11),'Godot    /    新动作  ·  服装测试',font=font(28),fill='white')
    draw.text((1576,28),motions[(f-1)//32]+f'    ·    {f:02} / 96',font=font(22),anchor='rm',fill='#b4e1d9')
    for j,n in enumerate(cases):
        for k,stage in enumerate(('raw','dynamic')):
            x=800*j+400*k
            pic=Image.open(folder_for(n,stage)/'game'/f'game-{f:03}.png').convert('RGBA').resize((400,500),Image.Resampling.LANCZOS)
            canvas.paste(pic,(x,104),pic)
            draw.text((x+200,86),['小满','银围巾'][j]+([' · 上一版',' · 本轮'] if previous else [' · 骨骼',' · 裁剪 ＋ 布料'])[k],font=font(23),anchor='mm',fill='#172837')
    draw.line((800,70,800,596),fill='#b7c2cc')
    canvas.save(d/f'board-{f:03}.png')
    if f in (11,49,81):canvas.resize((1120,428)).save(d/f'preview-{f}.png')
