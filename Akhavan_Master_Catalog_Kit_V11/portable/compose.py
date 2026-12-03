"""Offline Akhavan page composer. JSON placements, approved RGBA assets and Persian PDF."""
import argparse
from hashlib import sha256
from html import escape
from io import BytesIO
import json
import math
from pathlib import Path

import fitz
from PIL import Image, ImageChops, ImageCms

from .background import make_background
from .page_pdfs import split_pages

MM=72/25.4
PPI=312
SCALE=PPI/25.4
TRIM=(170,240)
ICC=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def rgb_pixels(values):
    return tuple(round(v*SCALE) for v in values)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def within(reference, box):
    return reference[0]<=box[0]<box[2]<=reference[2] and reference[1]<=box[1]<box[3]<=reference[3]


def overlap(a,b):
    return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])


def coverage(alpha, origin, rect):
    shift=(origin[0],origin[1])*2
    return alpha.crop(tuple(a-b for a,b in zip(rgb_pixels(rect),shift))).getextrema()[1]>12


def load_asset(root, items, key):
    row=items[key]
    file=(root/row["image"]).resolve()
    if not file.is_relative_to(root) or sha256(file.read_bytes()).hexdigest()!=row["sha256"]:
        raise ValueError(f"{key}: approved asset changed")
    with Image.open(file) as opened:
        converted=opened.convert("RGBA")
    if row["kind"] in {"product","ingredient","surface","overlay","shadow","reflection"}:
        if converted.getchannel("A").getextrema()[0]==255:
            raise ValueError(f"{key}: transparent layer required")
    if row.get("mask"):
        mask=(root/row["mask"]).resolve()
        if not mask.is_relative_to(root) or sha256(mask.read_bytes()).hexdigest()!=row["mask_sha256"]:
            raise ValueError(f"{key}: registered mask changed")
        with Image.open(mask) as opened:
            alpha=opened.convert("L")
        if alpha.size!=converted.size:
            raise ValueError(f"{key}: mask size differs from registered image")
        converted.putalpha(ImageChops.multiply(converted.getchannel("A"),alpha))
    return converted,row


def compose_page(page, root, library, binding):
    number=page["number"]
    safe=(10+(binding if number%2==0 else 0),10,160-(binding if number%2 else 0),230)
    art=Image.new("RGBA",rgb_pixels(TRIM))
    protected={}
    products={}
    for layer in page["layers"]:
        key=layer["asset"]
        asset,row=load_asset(root,library,key)
        kind=row["kind"]
        x,y,h=layer["placement_mm"]
        if not all(math.isfinite(v) for v in (x,y,h)) or h<=0:
            raise ValueError(f"{key}: invalid placement")
        unknown=set(layer)-{"asset","placement_mm","target"}
        if unknown:
            raise ValueError(f"{key}: unsupported placement fields {sorted(unknown)}")
        if kind=="ingredient":
            target=layer.get("target")
            if target not in library or row["ingredient"] not in library[target].get("ingredients",[]):
                raise ValueError(f"{key}: unverified ingredient relationship")
        w=h*asset.width/asset.height
        box=(x,y,x+w,y+h)
        if not within((0,0,*TRIM),box) or kind in {"product","brand"} and not within(safe,box):
            raise ValueError(f"{key}: placement clips or crosses binding safety")
        if kind=="product":
            native=row["native_px"]
            if min(native[0],asset.width)*25.4/w<300 or min(native[1],asset.height)*25.4/h<300:
                raise ValueError(f"{key}: native product resolution below 300 PPI")
        scaled=asset.resize(rgb_pixels((w,h)),Image.Resampling.LANCZOS)
        at=rgb_pixels((x,y))
        for sku,area in protected.items():
            if overlap(box,area) and coverage(scaled.getchannel("A"),at,area):
                raise ValueError(f"{key}: layer obscures the protected label for {sku}")
        art.alpha_composite(scaled,at)
        if kind=="product":
            if key in products:
                raise ValueError(f"{key}: product appears twice")
            products[key]=box
            label=row.get("label_box",[.24,.27,.76,.76])
            l,t,r,b=label
            protected[key]=(x+l*w,y+t*h,x+r*w,y+b*h)
    if not products:
        raise ValueError(f"Page {number}: place an approved product")
    for layer in page["layers"]:
        key=layer["asset"]
        if library[key]["kind"]!="ingredient":
            continue
        target=layer["target"]
        if target not in products:
            raise ValueError(f"{key}: target product is not on this page")
        t=products[target]
        px,py,h=layer["placement_mm"]
        if abs(py+h-t[3])>27 or not t[0]-46<px<t[2]+46:
            raise ValueError(f"{key}: detached ingredient")
    captions={}
    text=[]
    for entry in page["text"]:
        x,y,w,h=entry["box_mm"]
        box=(x,y,x+w,y+h)
        if not within(safe,box) or any(overlap(box,b) for b in text):
            raise ValueError(f"Page {number}: caption overlaps or leaves the safe zone")
        if any(overlap(box,area) for area in protected.values()):
            raise ValueError(f"Page {number}: caption covers packaging")
        value=entry["value"]
        if sku:=entry.get("sku"):
            if sku not in products or sku in captions or sku not in value:
                raise ValueError(f"{sku}: invalid or duplicate product ID caption")
            captions[sku]=True
        text.append(box)
    if set(captions)!=set(products):
        raise ValueError(f"Page {number}: each product must have an explicit ID caption")
    return art


def export_text(pdf_page, text, font_dir):
    direction=text["dir"]
    weight=text["weight"]
    face={500:"Medium",700:"Bold",900:"Black"}.get(weight)
    if direction not in {"rtl","ltr"} or face is None or not 7<=text["size_pt"]<=100:
        raise ValueError("Use approved font weights, text direction and sizes")
    x,y,w,h=text["box_mm"]
    rect=fitz.Rect((x+3)*MM,(y+3)*MM,(x+w+3)*MM,(y+h+3)*MM)
    archive=fitz.Archive(str(font_dir))
    align="right" if direction=="rtl" else "left"
    size=text["size_pt"]
    css=(f'@font-face {{font-family:Catalog;src:url(Vazirmatn-UI-{face}.ttf)}}'
         f'body {{font-family:Catalog;font-size:{size}pt;line-height:1.13;color:#000;margin:0;}}'
         f'div {{text-align:{align};margin:0;padding:0;}}')
    value=escape(text["value"]).replace("\n","<br>")
    spare,_=pdf_page.insert_htmlbox(rect,f'<div dir="{direction}">{value}</div>',
                                     css=css,archive=archive,scale_low=1)
    if spare<0:
        raise ValueError(f"Text does not fit at its authored size: {text['value']}")


def render(design, library_path, fonts, out):
    out.mkdir(parents=True,exist_ok=True)
    root=library_path.resolve().parent
    library=read(library_path)
    group=read(design)
    numbers=[page["number"] for page in group["pages"]]
    if not numbers or len(numbers)!=len(set(numbers)) or numbers!=sorted(numbers):
        raise ValueError("Use unique page numbers in print order")
    binding=group.get("binding_extra_mm",6)
    if not 6<=binding<=25:
        raise ValueError("Spiral binding clearance must be 6–25 mm")
    for weight in ("Medium","Bold","Black"):
        if not (fonts/f"Vazirmatn-UI-{weight}.ttf").is_file():
            raise ValueError(f"Missing approved Vazirmatn UI {weight} font")
    with fitz.open() as pdf:
        for page in group["pages"]:
            number=page["number"]
            art=compose_page(page,root,library,binding)
            picture=(out/f"page-{number:03d}-alpha.png")
            art.save(picture,icc_profile=ICC,dpi=(PPI,PPI))
            spec=page.get("background",group.get("background"))
            asset=None
            if isinstance(spec,dict) and "asset" in spec:
                asset,row=load_asset(root,library,spec["asset"])
                if row["kind"]!="background" or row.get("reviewed") is not True:
                    raise ValueError("Use a reviewed background entry in the asset library")
                if profile:=asset.info.get("icc_profile"):
                    asset=ImageCms.profileToProfile(asset,BytesIO(profile),BytesIO(ICC),outputMode="RGBA")
            size=rgb_pixels((176,246)) if spec is not None else art.size
            canvas=make_background(spec,size,asset=asset,min_scale=300/PPI).convert("RGBA")
            canvas.alpha_composite(art,rgb_pixels((3,3)) if spec is not None else (0,0))
            png=BytesIO()
            canvas.convert("RGB").save(png,format="PNG",icc_profile=ICC)
            p=pdf.new_page(width=176*MM,height=246*MM)
            inset=fitz.Rect(3*MM,3*MM,173*MM,243*MM)
            p.set_trimbox(inset)
            p.set_bleedbox(p.rect)
            p.insert_image(p.rect if spec is not None else inset,stream=png.getvalue(),keep_proportion=False)
            for paragraph in page["text"]:
                export_text(p,paragraph,fonts)
        pdf.subset_fonts()
        pdf.set_metadata({"title":str(group["title"]),"subject":"RGB editorial review for AKHAVAN"})
        group_pdf=out/"group.pdf"
        pdf.save(group_pdf,deflate=True,garbage=4)
        for p,number in zip(pdf,numbers):
            p.get_pixmap(dpi=144).save(out/f"page-{number:03d}-preview.png")
    split_pages(group_pdf,out/"pages",numbers)
    return group_pdf


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scene",type=Path)
    cli.add_argument("--library",type=Path,default=Path("library.json"))
    cli.add_argument("--fonts",type=Path,default=Path("fonts"))
    cli.add_argument("--output",type=Path,default=Path("output"))
    args=cli.parse_args()
    try:
        print(render(args.scene,args.library,args.fonts,args.output))
    except (ValueError,OSError,KeyError) as error:
        cli.exit(1,f"{error}\n")
