"""Dense comparison fallback for long supplier sections at native print resolution."""

from itertools import product

from editorial.solver import Candidate,Slot,geometry


def candidates(items,width,minimum,mirrored=False):
    """Retain captions and regular package spacing in mixed high-density tiers."""
    count=len(items)
    if count<4:
        return []
    choices=[]
    ordered=sorted(items,key=lambda p:(p["family"],p["product_type"],p.get("weight") or "",p["id"]))
    label_h=18
    max_row=4
    for slices in product(range(2,max_row+1),repeat=2):
        if sum(slices)!=count:
            continue
        top=ordered[:slices[0]]
        bottom=ordered[slices[0]:]
        for style in range(3):
            y=(58 if style==0 else 61 if style==1 else 55)
            slots=[]
            feasible=True
            for row,group in enumerate((top,bottom)):
                cell=width/len(group)
                max_label=min(47,cell-4.1)
                position=(y if row==0 else 130)
                for k,p in enumerate(group):
                    ratio=p["source_size"][0]/p["source_size"][1]
                    cap=p["source_size"][1]*25.4/310
                    h=min(cap,(cell-5.0)/ratio,51 if row==0 else 47)
                    if h<minimum:
                        feasible=False
                        break
                    w=h*ratio
                    cx=cell*(k+.5)
                    if mirrored:
                        cx=width-cx
                    shift=0 if style==0 else (3.4 if (k+row)%2==0 else -2.6)
                    base=position+shift
                    slots.append(Slot(p["id"],cx-w/2,base-h,w,h,max_label,label_h))
                if not feasible:
                    break
            if len(slots)==count and geometry(slots,width):
                sizes=sum(s.h for s in slots)/len(slots)
                choices.append(Candidate("comparative-family-tiers","lower" if style==0 else "steps" if style==1 else "crease",
                                         tuple(slots),43+sizes*.22,style,width))
    return sorted(choices,key=lambda c:c.geometric_score,reverse=True)
