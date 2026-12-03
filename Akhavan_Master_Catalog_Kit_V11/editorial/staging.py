"""Pixel-registered editorial staging. Product pixels come from reviewed photography."""
import math
from collections import Counter
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from advanced.color_management import srgb
from advanced.shadows import full_shadow_stack
from catalog import inventory
from editorial.solver import intersect

SOLUTIONS={
    "sweep":(.46,.51,.49,.35), "side":(.40,.48,.41,.38), "upper":(.51,.37,.45,.32),
    "crease":(.51,.48,.51,.28), "double":(.47,.52,.48,.34), "oval":(.52,.51,.43,.42),
    "steps":(.50,.54,.47,.35), "lower":(.51,.61,.49,.25), "split":(.52,.51,.50,.40),
    "fade":(.50,.51,.52,.39), "seam":(.53,.53,.49,.31),
}


def field_pixels(c,direction,size,side):
    """Continuous local field on white with an irregular, feathered edge and grain-scale texture."""
    w,h=size
    x=np.arange(w,dtype=np.float32)[None,:]/w
    y=np.arange(h,dtype=np.float32)[:,None]/h
    cx,cy,sx,sy=SOLUTIONS[c.field]
    if side=="left":
        cx-=.028
    elif side=="right":
        cx+=.028
    if c.field=="crease":
        cy=cy+(x-.5)*.24
    elif c.field=="sweep":
        cy=cy+np.sin(x*math.pi)*.09-.045
    elif c.field=="steps":
        cy=cy+(np.floor(x*3)-1)*.067
    dx=(x-cx)/sx
    dy=(y-cy)/sy
    distance=(dx*dx+dy*dy)**.5
    ripples=.035*np.sin(x*13+y*9)+.024*np.cos(y*17-x*6)
    if c.field=="double":
        distance=np.minimum(distance,((x-.68)**2/.28**2+(y-.32)**2/.21**2)**.5+.13)
    if c.field=="split":
        distance+=.20*np.exp(-((x-.52)/.035)**2)
    seamless=np.sin(x*math.pi)*.09
    strength=np.clip((1-distance+ripples)/.19,0,1)
    strength=strength*strength*(3-2*strength)
    # Gray room floor settles gently into the colored light.
    # A softly lit horizon grounds the scene. The low-amplitude texture breaks
    # the flat digital field without manufacturing highlights on product pixels.
    horizon=.545 + .052*(x-.5) + seamless*.12
    bounce=1/(1+np.exp(np.clip((y-horizon)*52,-45,45)))
    brightness=.42+.31*(1-y)+.12*x+.10*bounce
    ambiance=np.clip(brightness,0,1)
    color=np.array(direction.field,np.float32)
    accent=np.array(direction.accent,np.float32)
    tint=.10+.22*ambiance[:,:,None]
    shade=color[None,None,:]*(1-tint)+accent[None,None,:]*tint
    grain=np.random.default_rng(42).normal(0,.74,(h,w)).astype(np.float32)
    shade+=grain[:,:,None]
    result=255-(255-shade)*strength[:,:,None]
    return Image.fromarray(np.uint8(np.clip(result,0,255))),strength


@lru_cache(maxsize=24)
def open_asset(path,digest,preview):
    if inventory.hash_file(path)!=digest:
        raise ValueError(f"Stale staged image: {path.name}")
    image=srgb(inventory.exif_image(path))
    bbox=image.getchannel("A").getbbox()
    image=image.crop(bbox)
    if preview:
        image.thumbnail((600,600))
    return image


def prop_locations(c, items, props, direction):
    """Search safe foreground gaps and favor crossings through the field boundary."""
    by_id={p["id"]:p for p in items}
    blocked=[b for s in c.slots for b in (s.box,s.caption_box)]
    result=[]
    for ingredient in direction.ingredients:
        choices=props.get(ingredient,[])
        associated=[s for s in c.slots if ingredient in {str(q).casefold() for q in by_id[s.id].get("ingredients",())}]
        if not choices or not associated:
            continue
        s=max(associated,key=lambda box:box.h)
        category=by_id[s.id].get("semantic_category")
        compatible=[entry for entry in choices if category in entry["category"]]
        if not compatible:
            continue
        entry=compatible[0]
        iw,ih=entry["pixels"]
        for width in (39,33,27,22):
            width=min(width,iw*25.4/310)
            height=width*ih/iw
            options=[]
            for x in (4,c.width-width-4,s.x-width*.84,s.x+s.w-width*.14):
                for y in (s.y+s.h-height*.28,s.y+s.h+21,min(c.height-height-3,s.y+s.h+36)):
                    b=(x,y,x+width,y+height)
                    if min(x,y)<2 or b[2]>c.width-2 or b[3]>c.height-2:
                        continue
                    if any(intersect(b,z,-1.7) for z in blocked):
                        continue
                    distance=abs((x+width/2)-(s.x+s.w/2))*.48+abs(y-(s.y+s.h))
                    boundary=abs(x+width/2-c.width/2)
                    options.append((distance-.24*boundary,b))
            if options:
                b=min(options)[1]
                result.append((entry,b))
                blocked.append(b)
                break
        if len(result)==2:
            break
    return result


def stage(c,items,direction,props,side,ppi=312,debug_text=False,fonts=None):
    f=ppi/25.4
    size=(math.ceil(c.width*f),math.ceil(c.height*f))
    canvas,field=field_pixels(c,direction,size,side)
    plate=canvas.convert("RGBA")
    by_id={p["id"]:p for p in items}
    layers=[]
    native=[]
    for slot in c.slots:
        p=by_id[slot.id]
        path=p["asset"]
        im=open_asset(path,p["digest"],ppi<200)
        im=im.resize((max(1,round(slot.w*f)),max(1,round(slot.h*f))),Image.Resampling.LANCZOS)
        x,y=round(slot.x*f),round(slot.y*f)
        layers.append((im,x,y+im.height))
        native.append({"id":slot.id,"ppi":round(min(p["source_size"][0]*25.4/slot.w,
                                                     p["source_size"][1]*25.4/slot.h),2),
                       "mode":"photograph", "source_sha256":p["asset_source_digest"]})
    # Ground only approved/candidate alpha silhouettes. Full photographs retain their photographic backdrop.
    silhouettes=[layer for layer in layers if layer[0].getchannel("A").getextrema()[0]<255]
    if silhouettes:
        gaussian=full_shadow_stack(silhouettes,size,(.14,.08)).point(lambda v:round(v*.54))
        shadow=Image.new("RGBA",size,(22,16,12))
        shadow.putalpha(gaussian)
        plate.alpha_composite(shadow)
    for im,x,bottom in sorted(layers,key=lambda layer:layer[2]):
        plate.alpha_composite(im,(x,bottom-im.height))
    scene_props=prop_locations(c,items,props,direction)
    for entry,(l,t,r,b) in scene_props:
        art=open_asset(entry["asset"],entry["sha256"],ppi<200)
        art=art.resize((round((r-l)*f),round((b-t)*f)),Image.Resampling.LANCZOS)
        x,y=round(l*f),round(t*f)
        # Tight directional contact under the photographed ingredient alpha.
        contact=art.getchannel("A").resize((art.width,max(1,round(art.height*.19))))
        contact=contact.filter(ImageFilter.GaussianBlur(max(1,ppi/95))).point(lambda v:round(v*.28))
        tint=Image.new("RGBA",contact.size,(54,39,29))
        tint.putalpha(contact)
        plate.alpha_composite(tint,(x+max(1,round(f)),y+art.height-contact.height//2))
        plate.alpha_composite(art,(x,y))
    if debug_text:
        draw=ImageDraw.Draw(plate)
        font=ImageFont.truetype(fonts,round(ppi*.098)) if fonts else ImageFont.load_default()
        for slot in c.slots:
            item=by_id[slot.id]
            name=item["name_en"]
            draw.text(((slot.x+slot.w/2)*f,(slot.y+slot.h+2)*f),name,fill="#151410",font=font,anchor="mt")
    peak=np.array(plate.convert("RGB"))
    return Image.fromarray(peak), {"native":native,"ingredients":[p[0]["ingredient"] for p in scene_props],
                                   "field_range":[float(field.min()),float(field.max())]}
