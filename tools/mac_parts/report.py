import os,json,hashlib,fcntl
from pathlib import Path
import numpy as np

d=Path(os.environ['D'])
report=dict(status='rejected',visual_approval='pending',movie='dense/comparison.mp4',cases={})
for case in ('xiaoman','scifi','bunny'):
    p=d/'dense'/case
    data=json.loads((p/'parts.json').read_text())
    k=len(data['parts'])
    contacts=json.loads((p/'contacts.json').read_text())
    assert len(contacts)==17
    assert all(len(list(p.glob(name+'-*.png')))==17 for name in ('seg','original','holo','split'))
    results=[np.load(p/f'complete-{j}.npz') for j in range(k)]
    report['cases'][case]=dict(parts=k,mask_coverage=data['coverage'],watertight=sum(int(x['closed']) for x in results),
       steps=[int(x['steps']) for x in results],overlap_frames=sum(bool(x) for x in contacts.values()),
       max_contact_pairs=max(sum(x.values()) for x in contacts.values()),
       triangles=sum(len(x['f']) for x in results))
print(report)
(d/'report.json').write_text(json.dumps(report,indent=2))
with open('.local/catalog.lock','a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX)
    catalog=Path('.local/catalog.json')
    src=catalog.read_text()
    if not any(x['batch']==d.name for x in json.loads(src)['runs']):
        item=dict(batch=d.name,path=str(d.relative_to(Path.cwd())),status=report['status'],report='report.json')
        src=src.replace('"runs": [','"runs": [\n    '+json.dumps(item)+',',1)
        assert json.loads(src)['runs'][0]==item
        tmp=catalog.with_suffix('.parts.tmp')
        tmp.write_text(src)
        tmp.replace(catalog)
