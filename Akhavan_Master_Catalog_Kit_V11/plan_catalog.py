"""Family-coherent planning; capacity is a review threshold, not a visual rule."""
import argparse,json
from collections import defaultdict
from pathlib import Path

def plan(items, capacity=8):
    if capacity<1: raise ValueError('capacity must be positive')
    groups=defaultdict(list); seen=set()
    for item in items:
        for k in ('id','supplier','family','image','product_type'):
            if not item.get(k): raise ValueError(f'Missing {k}: {item}')
        if item['id'] in seen: raise ValueError('Duplicate SKU: '+str(item['id']))
        seen.add(item['id']); groups[item['supplier'],item['family']].append(item)
    pages=[]
    for (supplier,family),group in groups.items():
        types=defaultdict(list)
        for item in group: types[item['product_type']].append(item)
        batches=[]
        for name,block in types.items():
            if len(block)>capacity: raise ValueError(f'{family}/{name}: variants exceed review capacity; manual layout required')
            if not batches or len(batches[-1])+len(block)>capacity: batches.append([])
            batches[-1].extend(block)
        if len(batches)>4: raise ValueError(f'{family}: exceeds four pages; manual review required')
        if len(batches)==1:
            if len(types)>1:
                last=list(types.values())[-1]; batches=[batches[0][:-len(last)],last]
            else: batches.insert(0,[])
        for batch in batches:
            pages.append(dict(page=len(pages)+1,supplier=supplier,family=family,skus=batch,role='assortment' if batch else 'optional hero or editorial',hero='optional; omit if crowded',review='Required: readability, spread alignment, physical size, binding margin'))
    return pages
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('input'); p.add_argument('output'); p.add_argument('--capacity',type=int,default=8); a=p.parse_args(); Path(a.output).write_text(json.dumps(plan(json.loads(Path(a.input).read_text(encoding='utf-8')),a.capacity),ensure_ascii=False,indent=2),encoding='utf-8')
