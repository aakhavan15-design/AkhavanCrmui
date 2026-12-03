"""Physical layout search and contiguous variant-preserving pagination."""
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from editorial.strategies import STRATEGIES
from editorial.intelligence import key

HEIGHT=155
PPI=310
CAPTION=19
GAP=2.3


@dataclass(frozen=True)
class Slot:
    id: str
    x: float
    y: float
    w: float
    h: float
    caption_w: float
    caption_h: float

    @property
    def box(self):
        return (self.x,self.y,self.x+self.w,self.y+self.h)

    @property
    def caption_box(self):
        center=self.x+self.w/2
        y=self.y+self.h+1.6
        return (center-self.caption_w/2,y,center+self.caption_w/2,y+self.caption_h)


@dataclass(frozen=True)
class Candidate:
    strategy: str
    field: str
    slots: tuple
    geometric_score: float
    seed: int
    width: float
    height: float = HEIGHT


def intersect(a,b, margin=0):
    return min(a[2],b[2])-max(a[0],b[0])+margin>0 and min(a[3],b[3])-max(a[1],b[1])+margin>0


def geometry(slots,width,height=HEIGHT):
    boxes=[]
    for slot in slots:
        for rect in (slot.box, slot.caption_box):
            if min(rect[:2]) < 0 or rect[2] > width or rect[3] > height:
                return False
            if any(intersect(rect,b,1.1) for b in boxes):
                return False
            boxes.append(rect)
    return True


def ordered(items,strategy,direction):
    rank={sku:i for i,sku in enumerate(direction.heroes)}
    if strategy=="size-progression":
        def size(p):
            measure=p.get("height_mm")
            if measure:
                return float(measure)
            value=p.get("weight")
            if value and value.endswith(" g") and value[:-2].strip().isdigit():
                return float(value[:-2])
            return 0
        return sorted(items,key=lambda p:(size(p),p["id"]))
    if strategy=="flavor-progression":
        return sorted(items,key=lambda p:(key(p.get("flavor")),p["id"]))
    return sorted(items,key=lambda p:(rank.get(p["id"],99),key(p["product_type"]),p["id"]))


def candidate(items,strategy,direction,seed,width=144,mirrored=False,min_mm=22):
    n=len(items)
    label_h=CAPTION if any(p.get("name_fa") for p in items) else 15
    products=ordered(items,strategy.name,direction)
    random=np.random.default_rng(seed)
    centers=[((1-x if mirrored else x)+random.uniform(-.027,.027), y+random.uniform(-.027,.027))
             for x,y in strategy.centers(n)]
    if len(centers)!=n:
        return None
    measured=all(p.get("height_mm") for p in products)
    ratios=[p["source_size"][0]/p["source_size"][1] for p in products]
    cap=[min(p["source_size"][1]*25.4/PPI, width*.76/max(1,r),
             (HEIGHT-label_h)*.86) for r,p in zip(ratios,products)]
    if max(cap) < 44:
        centers=[(.5+(x-.5)*.81,.49+(y-.49)*.70) for x,y in centers]
    if measured:
        scale=min(m/float(p["height_mm"]) for m,p in zip(cap,products))
        nominal=[scale*float(p["height_mm"]) for p in products]
    else:
        normal=float(np.percentile(cap,65))
        nominal=[min(m,normal*(strategy.emphasis if i==0 else .94)) for i,m in enumerate(cap)]
    for factor in (1,.94,.87,.80,.72,.64,.56,.47,.39,.33,.28,.24):
        slots=[]
        for (u,v),aspect,h,p in zip(centers,ratios,nominal,products):
            h*=factor
            w=h*aspect
            raw_title=max(len(p["name_en"]),len(p.get("name_fa") or ""))
            caption_w=min(width,max(25,min(53,19+raw_title*.9),w))
            half=max(w,caption_w)/2
            x=max(half+GAP,min(width-half-GAP,u*width))
            y=max(1,min(HEIGHT-h-label_h-2,v*HEIGHT-(h+label_h)/2))
            slots.append(Slot(p["id"],x-w/2,y,w,h,caption_w,label_h))
        if min(s.h for s in slots)<min_mm or not geometry(slots,width):
            continue
        pcenters=np.array([(s.x+s.w/2,s.y+s.h/2) for s in slots])
        areas=np.array([s.w*s.h for s in slots])
        mass=np.average(pcenters,axis=0,weights=areas)
        centric=1-min(np.linalg.norm((mass-[width/2,HEIGHT*.45])/[width,HEIGHT])*2,1)
        hierarchy=min(max(areas)/sum(areas),.57) if n>2 else .5
        row_var=np.std(pcenters[:,1])/HEIGHT
        scale_score=np.mean([s.h/max_h for s,max_h in zip(slots,cap)])
        spread=np.std(pcenters[:,0])/width
        score=32*scale_score+9*centric+12*hierarchy+8*min(row_var,.24)+9*min(spread,.32)
        score+=3.8 if strategy.affinity==direction.strategy_hint else 0
        # A weight/finish comparison needs a shared line of sight.
        relationships=[]
        for i,p in enumerate(products):
            for j,q in enumerate(products[:i]):
                if p["product_type"] == q["product_type"]:
                    dx,dy=np.abs(pcenters[i]-pcenters[j])
                    relationships.append(max(0,1-dx/(width*.95)-dy/(HEIGHT*.69)))
        if relationships:
            score+=14*float(np.mean(relationships))
        return Candidate(strategy.name,strategy.field,tuple(slots),round(score,3),seed,width)


def candidates(items,direction,budget=12,seed=1,width=144,mirrored=False,memory=(),min_mm=22):
    if not items:
        return []
    if len(items)==1:
        from editorial.strategies import Strategy
        scope=(Strategy("single-product-study",lambda n:[(.45,.44)],1,1,1,"side","hero"),)
    else:
        scope=tuple(s for s in STRATEGIES if s.minimum<=len(items)<=s.maximum)
    pool=[]
    seen=set()
    for iteration in range(3):
        for j,s in enumerate(scope):
            c=candidate(items,s,direction,seed+iteration*739+j*13,width,mirrored,min_mm)
            if c is None:
                continue
            signature=tuple((slot.id,round(slot.x/4),round(slot.y/4),round(slot.h/4)) for slot in c.slots)
            if signature in seen:
                continue
            seen.add(signature)
            pool.append(c)
    pool.sort(key=lambda c:(c.geometric_score-4.1*memory.count(c.strategy),c.strategy),reverse=True)
    by_strategy={}
    for c in pool:
        by_strategy.setdefault(c.strategy,c)
    prioritized=list(by_strategy.values())
    prioritized.extend(c for c in pool if c not in prioritized)
    return prioritized[:budget]


def partition(items,count,limit):
    """Split only between variant blocks, and keep family runs contiguous."""
    groups=defaultdict(list)
    for p in items:
        groups[(key(p["family"]),key(p["product_type"]))].append(p)
    blocks=[group for _,group in sorted(groups.items())]
    n=len(blocks)
    target=len(items)/count

    @lru_cache(maxsize=None)
    def visit(start,remain):
        if not remain:
            return (0,()) if start==n else (float("inf"),())
        if start==n:
            return float("inf"),()
        best=float("inf"),()
        batch=[]
        for stop in range(start,n):
            batch.extend(blocks[stop])
            if len(batch)>limit:
                break
            extra,tail=visit(stop+1,remain-1)
            families=len({key(p["family"]) for p in batch})
            cost=extra+(len(batch)-target)**2+15*(families-1)
            if cost<best[0]:
                best=cost,(tuple(batch),*tail)
        return best
    return visit(0,count)[1]


def paginate(items,settings):
    grouped=defaultdict(list)
    for p in items:
        grouped[p["supplier"],p.get("brand") or "Unverified brand"].append(p)
    sections=[]
    for (supplier,brand),group in grouped.items():
        spec=settings.get(brand,settings.get(supplier,settings.get("default",{})))
        limit=int(spec.get("capacity",6))
        if not 1<=limit<=8:
            raise ValueError(f"{brand}: page capacity must be 1–8")
        exact=spec.get("exact")
        lo=int(exact if exact is not None else spec.get("min",2))
        hi=int(exact if exact is not None else spec.get("max",4))
        if not 1<=lo<=hi<=32:
            raise ValueError(f"{brand}: invalid page budget")
        family_limits=spec.get("family_max",{})
        for count in range(lo,hi+1):
            batches=partition(group,count,limit)
            if batches and all(sum(any(p["family"]==f for p in batch) for batch in batches)<=cap
                               for f,cap in family_limits.items()):
                sections.append({"supplier":supplier,"brand":brand,"pages":batches,"budget":[lo,hi]})
                break
        else:
            raise ValueError(f"{brand}: {len(group)} SKUs and intact variant groups cannot fit approved budget {lo}–{hi}; review density or budget")
    placed=[p["id"] for section in sections for page in section["pages"] for p in page]
    if sorted(placed)!=sorted(p["id"] for p in items) or len(placed)!=len(set(placed)):
        raise ValueError("SKU reconciliation failed")
    return sections
