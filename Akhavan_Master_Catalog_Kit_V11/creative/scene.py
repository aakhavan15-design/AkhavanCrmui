"""Resolve a freeform art-directed scene against approved product photography."""
from collections import Counter
from dataclasses import dataclass
import math

import numpy as np
from PIL import Image, ImageChops, ImageEnhance

from advanced.color_management import srgb
from catalog import inventory
from editorial.intelligence import key


def intersects(a, b):
    return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])


def contains(a, b, slop=0.1):
    return a[0]-slop<=b[0]<b[2]<=a[2]+slop and a[1]-slop<=b[1]<b[3]<=a[3]+slop


def rect(x,y,w,h):
    return (x,y,x+w,y+h)


def safe_box(number, binding, offset=0):
    left=10+(binding if number%2==0 else 0)
    right=160-(binding if number%2 else 0)
    return (offset+left,10,offset+right,230)


@dataclass
class Placement:
    spec: dict
    asset: dict
    image: Image.Image
    source_box: tuple
    position: tuple
    size: tuple
    footprint: tuple
    label: tuple | None

    @property
    def box(self):
        return rect(*self.position,*self.size)


def matte_correction(image):
    """Remove white spill only from semi-transparent prop/mask pixels."""
    data=np.array(image)
    alpha=data[:,:,3].astype(np.float32)/255
    edge=(alpha>.055)&(alpha<.995)
    if edge.any():
        a=alpha[edge,None]
        data[edge,:3]=np.clip((data[edge,:3]-255*(1-a))/a,0,255).astype(np.uint8)
    return Image.fromarray(data)


def rgba(path):
    return srgb(inventory.exif_image(path))


def diffuse_field(image):
    """Catch smooth soft masks posing as set photography; actual art still needs review."""
    thumbnail=image.copy()
    thumbnail.thumbnail((190,190))
    data=np.asarray(thumbnail)
    alpha=data[:,:,3]
    present=alpha>9
    if not present.any():
        return False
    soft=np.mean((alpha[present]>20)&(alpha[present]<230))
    lum=np.asarray(thumbnail.convert("L"),np.float32)
    detail=np.quantile(np.abs(np.diff(lum,axis=1))[alpha[:,1:]>210],.8) if (alpha[:,1:]>210).any() else 0
    return soft>.42 and detail<4.0


def resolve_layer(layer, products, library):
    kind=layer["kind"]
    if kind=="product":
        row=products.get(layer["asset"])
        if not row or not row["verified"]:
            raise ValueError(f"{layer['id']}: a source-bound, approved product asset is required")
        image=rgba(row["asset"])
        asset={**row,"path":row["asset"],"sha256":row["digest"]}
        if any(key in layer for key in ("mask_asset","grade","decontaminate_white")):
            raise ValueError(f"{layer['id']}: product pixels cannot be masked or graded in a scene; use reviewed intake")
        if layer.get("rotation_deg") and not layer.get("rotation_review"):
            raise ValueError(f"{layer['id']}: in-plane rotation requires review evidence")
        if image.getchannel("A").getextrema()[0]==255:
            raise ValueError(f"{layer['id']}: an approved transparent product matte is required")
    else:
        asset=library.get(layer["asset"])
        if not asset or asset["kind"]!=kind:
            raise ValueError(f"{layer['id']}: unknown or mismatched {kind} asset")
        image=rgba(asset["path"])
        if layer.get("mask_asset"):
            mask=library.get(layer["mask_asset"])
            if not mask or mask["kind"]!="mask":
                raise ValueError(f"{layer['id']}: unknown mask")
            with Image.open(mask["path"]) as doc:
                mask_image=doc.convert("L")
            if mask_image.size!=image.size:
                raise ValueError(f"{layer['id']}: mask must register to source pixels")
            image.putalpha(ImageChops.multiply(image.getchannel("A"),mask_image))
        if layer.get("decontaminate_white"):
            image=matte_correction(image)
        if layer.get("grade"):
            graded=ImageEnhance.Contrast(image.convert("RGB")).enhance(layer["grade"])
            graded.putalpha(image.getchannel("A"))
            image=graded
        if kind in {"surface","set"} and image.getchannel("A").getextrema()[0]==255:
            raise ValueError(f"{layer['id']}: full rectangular plates are prohibited; supply an organic mask or transparent set piece")

    alpha=image.getchannel("A")
    bounds=alpha.point(lambda x:255 if x>=12 else 0).getbbox()
    if not bounds:
        raise ValueError(f"{layer['id']}: empty alpha after mask")
    image=image.crop(bounds)
    # First-order rectangle test. Opaque imagery may be used for genuine vector
    # branding, but pack, ingredient and set silhouettes need open corners.
    silhouette=np.asarray(image.getchannel("A"))
    edge=max(2,min(silhouette.shape)//32)
    corners=(silhouette[:edge,:edge],silhouette[:edge,-edge:],silhouette[-edge:,:edge],silhouette[-edge:,-edge:])
    if kind!="brand" and min(float(np.mean(c>245)) for c in corners)>.82:
        raise ValueError(f"{layer['id']}: visible rectangular boundary")
    if kind in {"surface","set"} and diffuse_field(image):
        raise ValueError(f"{layer['id']}: soft geometric field is incompatible with photographic staging")
    height=layer["height_mm"]
    width=height*image.width/image.height
    angle=math.radians(layer.get("rotation_deg",0))
    x0,y0=layer["anchor"]
    cx,cy=x0,y0-height/2
    footprint_x,footprint_y=layer.get("contact",(0.5,1.0))
    if not (0<=footprint_x<=1 and 0<=footprint_y<=1):
        raise ValueError(f"{layer['id']}: contact is a normalized in-layer point")

    def rotate(x,y):
        return cx+math.cos(angle)*x-math.sin(angle)*y,cy+math.sin(angle)*x+math.cos(angle)*y

    corners_mm=[rotate(x,y) for x in (-width/2,width/2) for y in (-height/2,height/2)]
    hull=(min(p[0] for p in corners_mm),min(p[1] for p in corners_mm),
          max(p[0] for p in corners_mm),max(p[1] for p in corners_mm))
    footprint=rotate((footprint_x-.5)*width,(footprint_y-.5)*height)
    label_box=None
    if kind=="product":
        label=layer.get("label")
        if label is None and asset.get("label_box") and asset.get("candidate_crop"):
            parse=lambda a:tuple(map(int,a.split(","))) if isinstance(a,str) else a
            l,t,r,b=parse(asset["label_box"])
            dx,dy,*_=parse(asset["candidate_crop"])
            label=[(l-dx-bounds[0])/image.width,(t-dy-bounds[1])/image.height,
                   (r-dx-bounds[0])/image.width,(b-dy-bounds[1])/image.height]
        if label is None:
            label=(.24,.27,.76,.76)
        l,t,r,b=label
        if not (0<=l<r<=1 and 0<=t<b<=1):
            raise ValueError(f"{layer['id']}: protected label must fit the resolved matte")
        region=[rotate((x-.5)*width,(y-.5)*height) for x in (l,r) for y in (t,b)]
        label_box=(min(p[0] for p in region),min(p[1] for p in region),
                   max(p[0] for p in region),max(p[1] for p in region))
        hx,hy=asset["source_size"]
        if native:=asset.get("native_pixels"):
            hx,hy=min(hx,native[0]),min(hy,native[1])
        if min(image.width,hx)*25.4/width < 300 or min(image.height,hy)*25.4/height < 300:
            raise ValueError(f"{layer['id']}: placement exceeds approved native 300 PPI")
    return Placement(layer,asset,image,bounds,(x0-width/2,y0-height),(width,height),footprint,label_box),hull


def overlap_coverage(layer, protected, scale=4):
    if not intersects(layer.box, protected) and not layer.spec.get("rotation_deg"):
        return 0
    alpha=layer.image.getchannel("A").resize(tuple(max(1,round(v*scale)) for v in layer.size),Image.Resampling.LANCZOS)
    alpha=alpha.rotate(-layer.spec.get("rotation_deg",0),expand=True)
    mid_x=(layer.position[0]+layer.size[0]/2)*scale
    mid_y=(layer.position[1]+layer.size[1]/2)*scale
    x,y=round(mid_x-alpha.width/2),round(mid_y-alpha.height/2)
    px0,py0,px1,py1=(round(v*scale) for v in protected)
    patch=np.asarray(alpha.crop((px0-x,py0-y,px1-x,py1-y)))
    return float((patch>=96).mean()) if patch.size else 0


def validate_scale(spec, group, reviews):
    selected=[group[i] for i in spec["products"]]
    if any(p.spec["kind"]!="product" for p in selected):
        raise ValueError("Physical scale comparisons must reference product layers")
    if spec["basis"]=="measured":
        if any(not (p.asset.get("height_mm") and p.asset.get("dimension_evidence")) for p in selected):
            raise ValueError("Measured relative dimensions require a height and approved dimension evidence for every SKU")
        for dimension,axis in (("height_mm",1),("width_mm",0)):
            if axis==0 and any(not p.asset.get(dimension) for p in selected):
                continue
            ratios=[p.size[axis]/p.asset[dimension] for p in selected]
            if max(ratios)/min(ratios)>1.045:
                raise ValueError(f"Placement conflicts with measured relative {dimension}")
    else:
        if not spec.get("note"):
            raise ValueError("Record the source and uncertainty of unmeasured scale")
        reviews.append(f"Relative pack dimensions need review: {spec['note']}")


def validate(spec, products, library):
    """Return checked editable layers and proof evidence or raise on a technical violation."""
    pages=spec["pages"]
    binding=spec.get("binding_mm",6)
    if len(pages)==2 and (pages[0]["number"]%2 or pages[1]["number"]!=pages[0]["number"]+1):
        raise ValueError("A spread uses an even right page followed by the next odd left page")
    offsets=[170,0] if len(pages)==2 else [0]
    safe=[safe_box(p["number"],binding,x) for p,x in zip(pages,offsets)]
    width=170*len(pages)
    by_id={}
    hulls={}
    for layer in sorted(spec["layers"],key=lambda l:l["depth"]):
        id=layer["id"]
        if id in by_id:
            raise ValueError(f"Duplicate editable layer: {id}")
        placement,hull=resolve_layer(layer,products,library)
        if not contains((0,0,width,240),hull):
            raise ValueError(f"{id}: placement clips at trim")
        if layer["kind"] in {"product","brand"} and not any(contains(box,hull) for box in safe):
            raise ValueError(f"{id}: critical image crosses the safe or spiral region")
        by_id[id],hulls[id]=placement,hull
    protected=[p for p in by_id.values() if p.label]
    readings=[[p.asset["id"] for p in protected if contains(box,hulls[p.spec["id"]])] for box in safe]
    all_read=[id for group in readings for id in group]
    if len(all_read)!=len(set(all_read)) or not all_read:
        raise ValueError("Each photographed SKU must appear exactly once")
    notes=[]
    text_boxes=[]
    caption_skus=[]
    text_ids=set(by_id)
    for t in spec["text"]:
        if t["id"] in text_ids:
            raise ValueError(f"{t['id']}: duplicate editable element identifier")
        text_ids.add(t["id"])
        box=rect(*t["box"])
        if not any(contains(safe_area,box) for safe_area in safe):
            raise ValueError(f"{t['id']}: text is outside its safe area")
        if any(intersects(box,previous) for previous in text_boxes):
            raise ValueError(f"{t['id']}: text overlaps another text box")
        if any(overlap_coverage(p,box)>.01 for p in by_id.values()):
            raise ValueError(f"{t['id']}: text overlaps photographic artwork")
        if sku:=t.get("sku"):
            if not any(p.asset["id"]==sku and any(contains(zone,box) and contains(zone,p.box) for zone in safe)
                       for p in protected):
                raise ValueError(f"{t['id']}: caption SKU is missing from this page")
            if sku not in t["value"]:
                raise ValueError(f"{t['id']}: caption must explicitly identify {sku}")
            caption_skus.append(sku)
        text_boxes.append(box)
    if Counter(caption_skus)!=Counter(all_read):
        raise ValueError("Exactly one visible product-ID caption is required for every SKU")
    comparable=set()
    for comparison in spec.get("scale",[]):
        validate_scale(comparison,by_id,notes)
        comparable.update(comparison["products"])
    for p in protected:
        peers=[q for q in protected if q.spec["id"]!=p.spec["id"] and
               (q.asset["brand"],q.asset["product_type"])==(p.asset["brand"],p.asset["product_type"])]
        if peers and p.spec["id"] not in comparable:
            notes.append(f"{p.asset['id']}: related pack sizes have no explicit scale comparison")
    for row_ids in readings:
        in_page=[p for p in protected if p.asset["id"] in row_ids]
        levels=Counter(round(p.footprint[1]/3) for p in in_page)
        uniform=len(in_page)>=4 and max(p.size[1] for p in in_page)/min(p.size[1] for p in in_page)<1.17
        if uniform and max(levels.values(),default=0)*2>=len(in_page):
            notes.append(f"{row_ids[0]} page: equal pack sizes and repeated baselines; check for mechanical layout")
    ordered=list(by_id.values())
    for i, p in enumerate(ordered):
        k,l=p.spec["kind"],p.spec["id"]
        if k in {"product","ingredient"}:
            if support:=p.spec.get("support"):
                q=by_id.get(support)
                if (q is None or q.spec["kind"]!="surface" or q.spec["depth"]>=p.spec["depth"]
                    or "ground_mm" not in q.spec
                    or not q.box[0]<p.footprint[0]<q.box[2]
                    or abs(q.spec["ground_mm"]-p.footprint[1])>2.3):
                    raise ValueError(f"{l}: inaccurate platform contact")
                if overlap_coverage(q,rect(p.footprint[0]-1,p.footprint[1]-.5,2,1))<.70:
                    raise ValueError(f"{l}: contact point is outside the visible platform")
            elif p.spec.get("shadow") is False:
                if not p.spec.get("float_reason"):
                    raise ValueError(f"{l}: isolated/floating layers require explicit review evidence")
                notes.append(f"{l}: inspect floating subject and its lighting")
        if k=="ingredient":
            target=by_id.get(p.spec.get("target"))
            if not target or target.spec["kind"]!="product":
                raise ValueError(f"{l}: an ingredient needs a matching product target")
            item=target.asset
            if (item.get("semantic_category")=="detergent" or not item.get("ingredient_evidence") or
                key(p.asset["ingredient"]) not in map(key,item["ingredients"]) or
                item.get("semantic_category") not in p.asset["categories"]):
                raise ValueError(f"{l}: ingredient has no verified relationship to {item['id']}")
            if abs(p.footprint[0]-target.footprint[0])>max(27,(p.size[0]+target.size[0])*.65) or abs(p.footprint[1]-target.footprint[1])>22:
                raise ValueError(f"{l}: detached ingredient")
        if p.label:
            for later in ordered[i+1:]:
                if overlap_coverage(later,p.label)>.012:
                    raise ValueError(f"{l}: {later.spec['id']} obscures protected packaging")
                if later.spec["kind"]=="product" and overlap_coverage(later,p.box)>.045 and not later.spec.get("overlap_reason"):
                    raise ValueError(f"{later.spec['id']}: product overlap needs explicit staging intent")

    rows=[{"number":p["number"],"section":p["section"],"skus":p["reading_order"],"heroes":[]} for p in pages]
    for row,actual in zip(rows,readings):
        if set(row["skus"])!=set(actual):
            raise ValueError(f"Page {row['number']}: reading order differs from actual product placements")
    hero_ids=set()
    for hero in spec["heroes"]:
        if hero["id"] in hero_ids:
            raise ValueError(f"Repeated hero ID {hero['id']}")
        hero_ids.add(hero["id"])
        if not all(name in by_id for name in hero["members"]):
            raise ValueError(f"{hero['id']}: unknown hero layers")
        members=[by_id[name] for name in hero["members"]]
        subjects=[p for p in members if p.label]
        style=hero["format"]
        if not subjects or (len(subjects)==1 and not any(p.spec["kind"] in {"ingredient","set","surface"} for p in members)):
            raise ValueError(f"{hero['id']}: a hero requires photographic context")
        if style=="group" and len(subjects)<2:
            raise ValueError(f"{hero['id']}: group hero needs at least two products")
        if style=="ingredient-integrated" and not any(
            p.spec["kind"]=="ingredient" and p.spec.get("target") in hero["members"] for p in members
        ):
            raise ValueError(f"{hero['id']}: ingredient-led hero needs an integrated matching ingredient")
        span=max(p.box[3] for p in members)-min(p.box[1] for p in members)
        limits={"mini":(6,88),"half-page":(62,137),"full-page":(122,215)}
        if style in limits:
            lower,upper=limits[style]
            if not lower<=span<=upper:
                raise ValueError(f"{hero['id']}: expected {lower}–{upper} mm vertical scene extent")
        sides={i for i,row in enumerate(rows) if any(p.asset["id"] in row["skus"] for p in subjects)}
        if style=="spread" and len(sides)!=2:
            raise ValueError(f"{hero['id']}: facing hero must stage approved subjects on both pages")
        for i in sides:
            rows[i]["heroes"]=list(dict.fromkeys(rows[i]["heroes"]+[p.asset["id"] for p in subjects if p.asset["id"] in rows[i]["skus"]]))
    if any(not r["heroes"] for r in rows):
        raise ValueError("Each product page must participate in an integrated hero")
    return ordered, rows, notes
