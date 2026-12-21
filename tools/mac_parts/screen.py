"""Reject incomplete, fragmented or displaced HoloPart candidates."""
from pathlib import Path
import os,json,math

def reject(row):
    reasons=[]
    if not row['closed']:reasons.append('open')
    if row['connected_components']!=1:reasons.append('fragmented')
    if not .7<=row['reconstructed_area']/row['original_area']<=1.5:reasons.append('area')
    if not all(0<=row[k]<=.012 for k in ('original_to_output_p95','output_to_original_p95')):
        reasons.append('distance')
    return reasons

if __name__=='__main__':
    for n in ('xiaoman','scifi','bunny'):
        d=Path(os.environ['D'])/'dense'/n
        rows=json.loads((d/'geometry.json').read_text())
        results={str(x['part']):reject(x) for x in rows}
        (d/'selection.json').write_text(json.dumps(results,indent=2))
        print(n,[i for i,x in results.items() if not x])
