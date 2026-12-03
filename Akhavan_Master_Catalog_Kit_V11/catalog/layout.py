"""Count and suitability constrained layout search in physical page coordinates."""
import math
from collections import defaultdict
from functools import lru_cache
from itertools import product

GAP = 5
LABEL = 25
MIN_SLOT_W = 40
CONTENT_W = 144
CONTENT_H = 149


def bounded_parts(total):
    for cuts in product((False, True), repeat=total-1):
        chunks = [1]
        for cut in cuts:
            if cut:
                chunks.append(1)
            else:
                chunks[-1] += 1
        if max(chunks) <= 3:
            yield chunks


def photos(items, stride=0, width=CONTENT_W, height=CONTENT_H):
    """Score staggered shelves and asymmetric two-column designs; bound actual native PPI."""
    ratios = [p["source_size"][0]/p["source_size"][1] for p in items]
    measured = all(p.get("height_mm") for p in items)
    natural = [p["height_mm"] for p in items] if measured else [1]*len(items)
    maxes = [p["source_size"][1]*25.4/307 for p in items]
    candidates = []
    for mode in ("shelves", "columns"):
        for parts in bounded_parts(len(items)):
            if mode == "columns" and (len(parts) != 2 or len(items) < 3):
                continue
            start = y = 0
            bounds = []
            widths = [width] * len(parts) if mode == "shelves" else (
                [(width-GAP)*.58, (width-GAP)*.42] if stride%2 == 0 else [(width-GAP)*.42, (width-GAP)*.58])
            for size, w in zip(parts, widths):
                stop = start + size
                g = list(range(start,stop))
                if mode == "columns":
                    limits = [(w-4)/ratios[i]/natural[i] for i in g]
                    demand = sum(natural[i] for i in g)
                else:
                    limits = [(w-(size-1)*GAP)/sum(ratios[i]*natural[i] for i in g)]
                    demand = max(natural[i] for i in g)
                bounds.append((g, min(limits), demand))
                start = stop
            if mode == "shelves":
                vertical = (height-len(parts)*(LABEL+GAP))/sum(b[2] for b in bounds)
            else:
                vertical = min((height-len(g)*(LABEL+GAP))/d for g,_,d in bounds)
            scale = min(vertical, *(b[1] for b in bounds), *(m/n for m,n in zip(maxes,natural)))
            if min(n*scale for n in natural) < 22:
                continue
            boxes = []
            col = 0
            fits = True
            for (positions, _, demand), band_w in zip(bounds,widths):
                hs = [natural[i]*scale for i in positions]
                ws = [ratios[i]*h for i,h in zip(positions,hs)]
                slots = [max(MIN_SLOT_W,w+4) for w in ws]
                if mode == "shelves":
                    excess = band_w-sum(slots)-GAP*(len(slots)-1)
                    if excess < 0:
                        fits = False
                        break
                    x = excess * (.38 if (stride+len(boxes))%2 else .62)
                    for w,h,slot in zip(ws,hs,slots):
                        boxes.append((x+(slot-w)/2,y+max(hs)-h,w,h))
                        x += slot+GAP
                    y += demand*scale+LABEL+GAP
                else:
                    if max(slots)>band_w:
                        fits = False
                        break
                    y = 0
                    for w,h in zip(ws,hs):
                        boxes.append((col+(band_w-w)/2,y,w,h))
                        y += h+LABEL+GAP
                    col += band_w+GAP
            if not fits:
                continue
            if mode == "shelves" and len(parts) == 1:
                extra_y = min(19, (height-max(h for *_,h in boxes)-LABEL)/3)
                boxes = [(x,y+extra_y,w,h) for x,y,w,h in boxes]
            area = sum(w*h for _,_,w,h in boxes)/(width*height)
            uniformity = min(h for *_,h in boxes)
            score = uniformity + 39*area + (3 if mode=="columns" else 0) - 2*len(parts)
            candidates.append((score, mode, boxes, measured))
    if not candidates:
        raise ValueError("No readable 300 PPI layout. Supply higher-resolution photography or review this subgroup.")
    return max(candidates), [{"score": round(r[0], 2), "mode": r[1]} for r in sorted(candidates, reverse=True)[:5]]


def plan(items, capacity=6):
    if not 1 <= capacity <= 8:
        raise ValueError("Capacity must be 1–8")
    families = defaultdict(list)
    for p in items:
        families[p["supplier"],p["family"]].append(p)
    pages = []
    for key, group in families.items():
        by_type = defaultdict(list)
        for p in group:
            by_type[p["product_type"]].append(p)
        blocks = sorted(by_type.values(), key=lambda block: (
            -max(float(p.get("priority") or 1) for p in block), block[0]["product_type"]))
        if any(len(b)>capacity for b in blocks) or len(group)>4*capacity:
            raise ValueError(f"{key}: review logical subgrouping. The four-page limit cannot fit this family.")
        # One family block stays intact. A section opener can be editorial-only.
        if len(blocks) == 1:
            batches = [[],blocks[0]]
        else:
            @lru_cache(maxsize=None)
            def divide(index, remaining):
                if remaining == 0:
                    return (0, []) if index == len(blocks) else (math.inf, [])
                result = (math.inf, [])
                batch = []
                for stop in range(index, len(blocks)):
                    batch += blocks[stop]
                    if len(batch)>capacity:
                        break
                    try:
                        best,_ = photos(batch)
                    except ValueError:
                        continue
                    cost, suffix = divide(stop+1, remaining-1)
                    score = cost+(len(batch)-len(group)/target)**2-best[0]/40
                    if score < result[0]:
                        result = (score,[batch[:],*suffix])
                return result
            for target in range(2,5):
                divide.cache_clear()
                cost,batches = divide(0,target)
                if math.isfinite(cost):
                    break
            else:
                raise ValueError(f"{key}: four pages cannot maintain variant grouping and readability.")
        for batch in batches:
            pages.append({"supplier":key[0],"family":key[1],"items":batch,
                          "category":group[0]["category"],"opener":not batch})
    return pages
