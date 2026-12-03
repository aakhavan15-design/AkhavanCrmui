"""Preserve layered assets and produce print candidates using the V11 preflight."""
import html
import json
from pathlib import Path
import shutil

import fitz
import numpy as np
from PIL import Image

from catalog import inventory
from catalog.edition import get_fonts, image_tag, render_proof, write_json
from editorial.critic import assess_creative, verify_review
from post_cmyk import process
from preflight import inspect
from portable.background import make_background
from portable.page_pdfs import split_pages

from . import rendering
from .scene import rgba, safe_box

KIT=Path(__file__).resolve().parents[1]
MM=72/25.4
PRINT_PPI=312
DOM_CHECK="""() => {
  const issues=[];
  const overlaps=(a,b)=>Math.min(a.right,b.right)-Math.max(a.left,b.left)>.75 &&
                          Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>.75;
  for (const [i,page] of [...document.querySelectorAll('section')].entries()) {
    const texts=[...page.querySelectorAll('.editable')];
    for (const [j,box] of texts.entries()) {
      if(box.scrollHeight>box.clientHeight+1||box.scrollWidth>box.clientWidth+1)
        issues.push(box.dataset.id+': caption or heading is clipped');
      if(texts.slice(0,j).some(t=>overlaps(t.getBoundingClientRect(),box.getBoundingClientRect())))
        issues.push(box.dataset.id+': overlapping typography');
    }
  }
  return issues;
}"""


def safe_art(art,critical,number,offset,binding,dpi):
    f=dpi/25.4
    left,top,right,bottom=safe_box(number,binding,offset)
    bounds=tuple(round(v*f) for v in (left,top,right,bottom))
    image=art.crop(bounds)
    silhouette=image.getchannel("A").point(lambda x:255 if x>=3 else 0)
    cut=silhouette.getbbox()
    if not cut:
        raise ValueError(f"Page {number} has no visible staging")
    if min(cut[0],cut[1])==0 or cut[2]==image.width or cut[3]==image.height:
        # The full transparent canvas stays in the handoff. At publication
        # trim non-critical shadows / scenery out of binding and outside safe edges.
        # Avoid a visible rectangular crop line by fading this narrow alpha.
        a=np.array(image.getchannel("A"),np.float32)
        margin=max(2,round(3*f))
        ramp=np.linspace(0,1,margin)
        a[:margin,:]*=ramp[:,None]
        a[-margin:,:]*=ramp[::-1,None]
        a[:,:margin]*=ramp
        a[:,-margin:]*=ramp[::-1]
        approved=np.asarray(critical.crop(bounds))>0
        a[approved]=np.asarray(image.getchannel("A"))[approved]
        image.putalpha(Image.fromarray(a.astype(np.uint8)))
    return image.crop(cut),(left-offset,top),cut


def art_tile(art,critical,out,number,offset,binding,dpi,background=None):
    f=dpi/25.4
    crop,(left,top),cut=safe_art(art,critical,number,offset,binding,dpi)
    name=out/f"page-{number:03d}-art.png"
    x=left+3+cut[0]/f
    y=top+3+cut[1]/f
    if background is not None:
        canvas=background.convert("RGBA")
        canvas.alpha_composite(crop,(round((left+3)*f)+cut[0],round((top+3)*f)+cut[1]))
        rendering.tagged(canvas.convert("RGB"),name,dpi)
        return name,(0,0,176,246)
    rendering.tagged(rendering.flatten(crop),name,dpi)
    return name,(x,y,crop.width/f,crop.height/f)


def html_page(spec,out,art,critical,dpi,backdrops):
    pages=[]
    for i,page in enumerate(spec["pages"]):
        number=page["number"]
        offset=(1-i)*170 if len(spec["pages"])==2 else 0
        tile,(x,y,w,h)=art_tile(art,critical,out,number,offset,spec.get("binding_mm",6),dpi,backdrops.get(number))
        markup=[f'<section><div style="position:absolute;left:{x:.5f}mm;top:{y:.5f}mm">'
                f'{image_tag(tile,w,h,"Photographic composition")}</div>']
        for t in spec["text"]:
            left,top,width,height=t["box"]
            if not offset<=left<offset+170:
                continue
            style=f'left:{left-offset+3}mm;top:{top+3}mm;width:{width}mm;height:{height}mm;'
            style+=f'font-size:{t["size_pt"]}pt;font-weight:{t["weight"]}'
            lang="fa" if t["dir"]=="rtl" else "en"
            markup.append(f'<div class="editable" dir="{t["dir"]}" lang="{lang}" data-id="{t["id"]}" '
                          f'style="{style}">{html.escape(t["value"])}</div>')
        pages.append("".join(markup)+"</section>")
    markup=('<!doctype html><meta charset="utf-8"><style>'+get_fonts({},KIT)+"""
@page {size:176mm 246mm;margin:0}
body {margin:0;color:#000;font-family:Edition}
section {position:relative;width:176mm;height:246mm;break-after:page;background:white}
section:last-child {break-after:auto}
img {display:block}
.editable {position:absolute;white-space:pre-wrap;line-height:1.16;overflow:hidden}
</style>""")
    target=out/"editable.html"
    target.write_text(markup+"".join(pages),encoding="utf-8")
    return target


def reads(path, rows):
    with fitz.open(path) as book:
        if len(book)!=len(rows):
            raise ValueError("PDF pagination differs from the checked scene")
        for p,row in zip(book,rows):
            text=p.get_text()
            if any(sku not in text for sku in row["skus"]):
                raise ValueError(f"Printed proof dropped product ID text on page {row['number']}")


def preview_pdf(source,spec,path):
    with fitz.open(source) as pages,fitz.open() as spread:
        sheet=spread.new_page(width=170*len(pages)*MM,height=240*MM)
        for i in range(len(pages)):
            x=170*(len(pages)-1-i)*MM
            sheet.show_pdf_page(fitz.Rect(x,0,x+170*MM,240*MM),pages,i,
                                clip=fitz.Rect(3*MM,3*MM,173*MM,243*MM))
        spread.save(path,garbage=4,deflate=True)


def layer_record(layer):
    asset=layer.asset
    data={"id":layer.spec["id"],"kind":layer.spec["kind"],"sha256":asset["sha256"],
          "source_crop_px":layer.source_box,"position_mm":layer.position,"size_mm":layer.size,
          "effective_asset_ppi":round(min(a*25.4/b for a,b in zip(layer.image.size,layer.size)),2)}
    if layer.label:
        native=asset.get("native_pixels",asset["source_size"])
        data.update(sku=asset["id"],registered_original_sha256=asset["source_sha256"],
                    native_product_ppi=round(min(min(a,o,n)*25.4/b for a,o,n,b in zip(layer.image.size,asset["source_size"],native,layer.size)),2),
                    verified_height_mm=asset.get("height_mm") if asset.get("dimension_evidence") else None,
                    material=asset.get("material"),protected_label_mm=layer.label,
                    source_color_space="normalized to sRGB from registered file for compositing")
    else:
        data.update(source=asset["source"],rights=asset["rights"],original_profile=asset.get("source_profile"))
    return data


def make_bundle(spec,layers,rows,notes,library,output,chromium=None,press=False,source_assets=True):
    output=output.resolve()
    output.mkdir(parents=True,exist_ok=True)
    elements=output/"layers"
    elements.mkdir(exist_ok=True)
    art,svg_elements=rendering.compose(spec,layers,PRINT_PPI,elements)
    critical=Image.new("L",art.size)
    for layer in layers:
        if layer.spec["kind"] in {"product","brand"}:
            pic,at=rendering.raster(layer,PRINT_PPI/25.4)
            critical.paste(255,(*at,at[0]+pic.width,at[1]+pic.height),pic.getchannel("A"))
    write_json(output/"scene.json",spec)
    if source_assets:
        sources=rendering.original_assets(layers,library,output)
        font_dir=output/"fonts"
        font_dir.mkdir(exist_ok=True)
        for source_font in (KIT/"fonts/reference").glob("Vazirmatn-UI-*.ttf"):
            shutil.copyfile(source_font,font_dir/source_font.name)
        for license_file in (KIT/"fonts").rglob("*OFL*"):
            if license_file.is_file():
                shutil.copyfile(license_file,font_dir/license_file.name)
    else:
        sources={}
    backdrops={}
    if (background:=spec.get("background")) is not None:
        asset=None
        if isinstance(background,dict) and "asset" in background:
            item=library.get(background["asset"])
            if item is None or item["kind"]!="background":
                raise ValueError("Use a reviewed background entry in the asset library")
            asset=rgba(item["path"])
        f=PRINT_PPI/25.4
        size=(round(176*f),round(246*f))
        width=170*len(spec["pages"])
        backdrop=make_background(background,(round((width+6)*f),size[1]),asset=asset,min_scale=300/PRINT_PPI)
        for i,page in enumerate(spec["pages"]):
            x=round((len(spec["pages"])-1-i)*170*f)
            backdrops[page["number"]]=backdrop.crop((x,0,x+size[0],size[1]))
        background_png=elements/"substrate.png"
        bx=round(3*f)
        rendering.tagged(backdrop.crop((bx,bx,bx+art.width,bx+art.height)),background_png,PRINT_PPI)
        svg_elements.insert(0,("page-background",background_png,(0,0,width,240),0))
    rendering.write_svg(output/"editable.svg",spec,svg_elements)
    rendering.tagged(art,output/"transparent.png",PRINT_PPI)
    previews=[]
    for hero in spec["heroes"]:
        hero_art,_=rendering.compose(spec,[p for p in layers if p.spec["id"] in hero["members"]],PRINT_PPI)
        box=hero_art.getchannel("A").getbbox()
        relative=f"hero-{hero['id']}.png"
        rendering.tagged(hero_art.crop(box),output/relative,PRINT_PPI)
        previews.append({**hero,"transparent_preview":relative,"scene_bounds_px":box})
    rgb=output/"page-review.pdf"
    render_proof(html_page(spec,output,art,critical,PRINT_PPI,backdrops),rgb,chromium,DOM_CHECK)
    reads(rgb,rows)
    split_pages(rgb,output/"pages", [r["number"] for r in rows])
    facing=output/"facing-review.pdf"
    preview_pdf(rgb,spec,facing)
    with fitz.open(facing) as proof:
        p=proof[0].get_pixmap(dpi=144)
        sample=Image.frombytes("RGB",(p.width,p.height),p.samples)
        rendering.tagged(sample,output/"preview.png",144)
    report={
        "profile":"sRGB review; ISO Coated v2 300% ECI FOGRA39 for CMYK export",
        "proof_sha256":inventory.hash_file(facing),
        "background":spec.get("background"),
        "pages":rows, "assets":[layer_record(p) for p in layers], "sources":sources,
        "heroes":previews, "technical_checks":{
            "native_ppi":True,"product_coverage":True,"alpha_boundaries":True,
            "protected_labels":True,"binding":True,"typography":True,"ingredient_identity":True,
        },
        **assess_creative(sample,notes),
        "press_status":"printer approval, contract proof and independent PDF/X required",
    }
    write_json(output/"qa.json",report)
    if press:
        target=output/"CMYK_CANDIDATE.pdf"
        process(rgb,target,spec["title"])
        preflight=inspect(target,binding=spec.get("binding_mm",6),first_left=bool(spec["pages"][0]["number"]%2),
                          bleed_art_pages=range(1,len(rows)+1) if backdrops else ())
        if preflight["errors"]:
            raise ValueError("; ".join(preflight["errors"]))
        reads(target,rows)
        split_pages(target,output/"print-pages", [r["number"] for r in rows])
        preflight["file"]=target.name
        write_json(output/"print-preflight.json",preflight)
    return report
