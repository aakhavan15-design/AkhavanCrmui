"""Compose reviewed photography in soft proof RGB and emit editable artwork."""
import math
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageChops, ImageFilter

from advanced.color_management import SRGB
from catalog import inventory

NS="http://www.w3.org/2000/svg"
INKSCAPE="http://www.inkscape.org/namespaces/inkscape"
ET.register_namespace("",NS)
ET.register_namespace("inkscape",INKSCAPE)


def tagged(image,path,dpi=None):
    info={"icc_profile":SRGB.tobytes()}
    if dpi:
        info["dpi"]=(dpi,dpi)
    image.save(path,**info)


def raster(layer, f):
    image=layer.image.resize(tuple(max(1,round(v*f)) for v in layer.size),Image.Resampling.LANCZOS)
    angle=layer.spec.get("rotation_deg",0)
    if angle:
        image=image.rotate(-angle,resample=Image.Resampling.BICUBIC,expand=True)
    mid_x=(layer.position[0]+layer.size[0]/2)*f
    mid_y=(layer.position[1]+layer.size[1]/2)*f
    return image,(round(mid_x-image.width/2),round(mid_y-image.height/2))


def projected_shadow(layer, image, dest, f, light, support):
    """Project the actual alpha at the contact point; blur grows with distance."""
    alpha=image.getchannel("A")
    width,height=alpha.size
    dx,dy=light["cast"]
    origin_x,origin_y=dest
    contact_x,contact_y=[round(v*f) for v in layer.footprint]
    distance=max(1,contact_y-origin_y)
    soften=light["softness"]
    factor=light.get("strength",1)
    margin=max(4,math.ceil(distance*.045*soften))
    depth=dy if support is None else dy*.60
    dx=dx if support is None else dx*.64
    start_x=origin_x+min(0,round(distance*dx))-margin
    start_y=contact_y-margin
    end_x=origin_x+width+max(0,round(distance*dx))+margin
    end_y=contact_y+round(distance*depth)+margin
    shape=(end_x-start_x,end_y-start_y)
    matrix=(1,-dx/depth,start_x-origin_x-dx*(start_y-contact_y)/depth,
            0,-1/depth,distance-(start_y-contact_y)/depth)
    cast=alpha.transform(shape,Image.Transform.AFFINE,matrix,Image.Resampling.BILINEAR)
    near=np.asarray(cast.filter(ImageFilter.GaussianBlur(max(.7,f*.21*soften))),dtype=np.float32)
    far=np.asarray(cast.filter(ImageFilter.GaussianBlur(max(1,distance*.023*soften))),dtype=np.float32)
    progress=np.clip((np.arange(shape[1],dtype=np.float32)-margin)/max(1,distance*depth),0,1)[:,None]
    penumbra=(near*(1-progress)+far*progress)*(.28-.19*progress)*factor
    contact_source=alpha.crop((0,max(0,distance-round(height*.13)),width,min(height,distance+2)))
    contact=Image.new("L",shape)
    if contact_source.height:
        contact_source=contact_source.resize((width,max(2,round(f*1.35))),Image.Resampling.LANCZOS)
        contact.paste(contact_source,(origin_x-start_x,margin-contact_source.height//2))
    contact=contact.filter(ImageFilter.GaussianBlur(max(.7,f*.47*soften)))
    combined=Image.fromarray(np.uint8(np.clip(penumbra+np.asarray(contact)*.34*factor,0,255)))
    if support:
        surface,xy=raster(support,f)
        clipped=Image.new("L",shape)
        clipped.paste(surface.getchannel("A"),(xy[0]-start_x,xy[1]-start_y))
        combined=ImageChops.multiply(combined,clipped)
    shade=Image.new("RGBA",shape,(41,34,28))
    shade.putalpha(combined)
    return shade,(start_x,start_y)


def surface_contact(image, dest, f, light):
    """Trace the underside of an angled physical platform into its floor contact."""
    alpha=np.asarray(image.getchannel("A"))
    depth=max(3,round(f*2.7))
    side=depth*2
    field=np.zeros((image.height+2*side,image.width+2*side),dtype=np.uint8)
    for x in range(image.width):
        covered=np.flatnonzero(alpha[:,x]>100)
        if covered.size:
            y=side+int(covered[-1])
            field[y-1:y+depth,side+x]=round(103*light.get("strength",1))
    shade=Image.new("RGBA",(field.shape[1],field.shape[0]),(43,38,31))
    shade.putalpha(Image.fromarray(field).filter(ImageFilter.GaussianBlur(max(1,1.05*f))))
    return shade,(dest[0]-side,dest[1]-side)


def flatten(image):
    return Image.alpha_composite(Image.new("RGBA",image.size,"white"),image).convert("RGB")


def compose(spec, layers, dpi, folder=None):
    f=dpi/25.4
    width=170*len(spec["pages"])
    plate=Image.new("RGBA",(round(width*f),round(240*f)))
    by_id={l.spec["id"]:l for l in layers}
    art=[]
    for layer in layers:
        id=layer.spec["id"]
        kind=layer.spec["kind"]
        image,pos=raster(layer,f)
        support=by_id.get(layer.spec.get("support"))
        shadow=kind in {"product","ingredient","surface"} and layer.spec.get("shadow",True)
        if shadow:
            if kind=="surface":
                shade,xy=surface_contact(image,pos,f,spec["light"])
            else:
                shade,xy=projected_shadow(layer,image,pos,f,spec["light"],support)
            plate.alpha_composite(shade,xy)
            if folder:
                target=folder/f"{id}-shadow.png"
                tagged(shade,target,dpi)
                art.append((id+"-shadow",target,(xy[0]/f,xy[1]/f,shade.width/f,shade.height/f),0))
        plate.alpha_composite(image,pos)
        if folder:
            target=folder/f"{id}.png"
            tagged(layer.image,target)
            art.append((id,target,(*layer.position,*layer.size),layer.spec.get("rotation_deg",0)))
    return plate, art


def original_assets(layers, library, output):
    """Keep approved source bytes and masks with the editable scene."""
    root=output/"sources"
    root.mkdir(exist_ok=True)
    assets={}
    for layer in layers:
        row=layer.asset
        file=Path(row["path"])
        for attr,path in [
            ("placed",file),("registered_original",row.get("source_file")),
            ("base_approved",row.get("base_approved_image")),("contact_alpha_mask",row.get("contact_mask")),
        ]:
            if path is not None:
                key=inventory.hash_file(path)
                name=key[:20]+path.suffix.lower()
                dest=root/name
                if not dest.exists():
                    shutil.copyfile(path,dest)
                assets.setdefault(layer.spec["id"],{})[attr]={"path":f"sources/{name}","sha256":key}
        if id:=layer.spec.get("mask_asset"):
            file=library[id]["path"]
            key=library[id]["sha256"]
            name=key[:20]+file.suffix.lower()
            dest=root/name
            if not dest.exists():
                shutil.copyfile(file,dest)
            assets[layer.spec["id"]]["mask"]={"path":f"sources/{name}","sha256":key}
    return assets


def write_svg(path,spec,art):
    def element(parent,tag,**attrs):
        return ET.SubElement(parent,"{"+NS+"}"+tag,{k:str(v) for k,v in attrs.items()})

    width=170*len(spec["pages"])
    svg=ET.Element("{"+NS+"}svg",{"width":f"{width}mm","height":"240mm","viewBox":f"0 0 {width} 240"})
    element(svg,"title").text=spec["title"]
    element(svg,"desc").text=spec["brief"]
    def group(id):
        el=element(svg,"g",id=id)
        el.set("{"+INKSCAPE+"}groupmode","layer")
        el.set("{"+INKSCAPE+"}label",id)
        return el

    element(group("substrate"),"rect",x=0,y=0,width=width,height=240,fill="white")
    for id,source,(x,y,w,h),angle in art:
        image=element(group(id),"image",x=x,y=y,width=w,height=h,href=source.relative_to(path.parent).as_posix())
        if angle:
            image.set("transform",f"rotate({angle} {x+w/2} {y+h/2})")
    for t in spec["text"]:
        x,y,w,_=t["box"]
        rtl=t["dir"]=="rtl"
        size=t["size_pt"]*25.4/72
        text=element(group(t["id"]),"text",x=(x+w if rtl else x),y=y+size,
                     direction=t["dir"],style=f"font-family:Vazirmatn UI,Vazirmatn;font-size:{size}mm;font-weight:{t['weight']}",
                     **{"text-anchor":"start","unicode-bidi":"embed"})
        text.text=t["value"]
    ET.ElementTree(svg).write(path,encoding="utf-8",xml_declaration=True)
