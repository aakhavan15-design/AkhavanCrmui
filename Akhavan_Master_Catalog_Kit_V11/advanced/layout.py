"""Adaptive family-preserving page plans with exact subset optimization (small groups)."""
from functools import lru_cache
from collections import defaultdict
import math

def allocate(items, capacity=8):
    groups=defaultdict(list); seen=set()
    for i in items:
        if i['id'] in seen: raise ValueError('duplicate SKU')
        seen.add(i['id']); groups[i['supplier'],i['family']].append(i)
    pages=[]
    for key, group in groups.items():
        blocks=defaultdict(list)
        for i in group: blocks[i['product_type']].append(i)
        b=list(blocks.values()); n=len(b)
        if n>18 or any(len(x)>capacity for x in b): raise ValueError(f'{key}: review required')
        weights=[len(x) for x in b]; full=(1<<n)-1
        @lru_cache(None)
        def solve(mask,k):
            if not mask: return (0,[]) if k==0 else (math.inf,[])
            if k==0: return math.inf,[]
            best=(math.inf,[]); s=mask; first=mask&-mask
            while s:
                if s&first:
                    w=sum(weights[j] for j in range(n) if s>>j&1)
                    if w<=capacity:
                        cost,rest=solve(mask^s,k-1); cost+=(w-len(group)/target)**2
                        if cost<best[0]: best=(cost,[s]+rest)
                s=(s-1)&mask
            return best
        result=None
        for target in range(2,5):
            solve.cache_clear(); cost,parts=solve(full,target)
            if math.isfinite(cost): result=parts; break
        if result is None:
            if n==1 and len(group)<=capacity: result=[0,full]
            else: raise ValueError(f'{key}: cannot fit in 2–4 pages; review')
        for s in result:
            pages.append({'supplier':key[0],'family':key[1],'skus':[i for j in range(n) if s>>j&1 for i in b[j]],'role':'assortment' if s else 'editorial review required'})
    return pages

def positions(ratios, width=150, height=180, gap=4):
    """Choose row partition maximizing minimum image height; dimensions in mm."""
    n=len(ratios)
    if not n or n>12 or any(r<=0 for r in ratios): raise ValueError('invalid ratios')
    best=None
    for mask in range(1<<(n-1)):
        rows=[]; start=0
        for j in range(n-1):
            if mask>>j&1: rows.append((start,j+1)); start=j+1
        rows.append((start,n)); avail=height-gap*(len(rows)-1)-12*len(rows)
        if avail<=0: continue
        hs=[(width-gap*(b-a-1))/sum(ratios[a:b]) for a,b in rows]; scale=min(1,avail/sum(hs)); hs=[h*scale for h in hs]
        score=min(hs)
        if best is None or score>best[0]: best=(score,rows,hs)
    if best is None or best[0]<22: raise ValueError('readability review required')
    out=[]; y=0
    for (a,b),h in zip(best[1],best[2]):
        x=(width-sum(r*h for r in ratios[a:b])-gap*(b-a-1))/2
        for r in ratios[a:b]: out.append([x,y,r*h,h]); x+=r*h+gap
        y+=h+gap+12
    return out
