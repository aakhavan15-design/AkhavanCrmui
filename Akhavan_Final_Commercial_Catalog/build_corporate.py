"""Reproduce the Akhavan cover, introduction and back cover using the V11 kit."""
import argparse
import html
import json
import sys
import tempfile
from pathlib import Path

import cv2
import fitz
import numpy as np
import pikepdf

HERE = Path(__file__).resolve().parent
KIT = HERE.parent / "Akhavan_Master_Catalog_Kit_V11"
sys.path.insert(0,str(KIT))

from advanced.color_management import SRGB
from catalog import inventory
from catalog.edition import cache_image, get_fonts, image_tag, render_proof, write_json
from editorial.direction import Direction
from editorial.solver import Candidate, Slot
from editorial.staging import stage
from post_cmyk import process
from preflight import inspect

Q=html.escape
MM=72/25.4
CSS = """
@page {size:176mm 246mm;margin:0}
* {box-sizing:border-box}
html,body{margin:0;padding:0;background:#fff;color:#000;font-family:Edition}
body {font-weight:500;line-height:1.55}
p,h1,h2 {margin:0}
.page {position:relative;width:176mm;height:245.95mm;background:white;break-after:page}
.page:last-child {break-after:auto}
.content {position:absolute;top:13mm;bottom:13mm}
.left {left:13mm;right:19mm}
.right {left:19mm;right:13mm}
.back {left:19mm;right:19mm}
.brand {display:flex;justify-content:space-between;align-items:center;height:17mm}
.brand img{display:block}
.cover .brand {height:29mm}
.rail {height:.40mm;background:#946944;margin:7mm 0 0}
.cover .rail {height:.24mm;margin-top:12mm}
.kicker {font-size:10pt;margin-top:4mm;font-weight:700}
.cover .kicker {text-align:right;margin-top:11mm}
.summary {margin-top:5mm;direction:rtl;text-align:right;font-size:12pt;font-weight:500}
h1 {font-weight:900;font-size:35pt;line-height:1.13}
.cover h1 {font-size:49pt;margin-top:2mm;text-align:right}
.cover h1 span {display:block}
.hero{position:absolute;top:116mm;left:1mm}
.hero img{display:block}
.intro h1 {margin-top:5mm;direction:rtl;text-align:right}
.deck {margin-top:3mm;border-bottom:.22mm solid #000;padding-bottom:4mm}
.copy {font-size:12pt;line-height:1.74;direction:rtl;text-align:right;margin-top:8mm}
.copy p+p {margin-top:5mm}
.endrule {margin-top:7mm;border-top:.2mm solid #946944}
.contact {direction:rtl;text-align:right;margin-top:6mm}
.contact h2 {font-size:13pt;font-weight:900;margin-bottom:1mm}
.contact p {font-size:10pt;line-height:1.83}
.contact p+p{margin-top:1.7mm}
.instagram {display:flex;direction:rtl;justify-content:flex-start;align-items:center;gap:6mm;margin-top:7mm}
.instagram svg {width:23mm;height:23mm;display:block}
.instagram a {color:#000;text-decoration:none}
.instagram strong {display:block;font-weight:700;font-size:12pt;text-align:right}
.instagram p {font-size:9pt;text-align:right}
.tagline {font-size:13pt;font-weight:700;direction:rtl;text-align:right;margin-top:5mm}
.footer {position:absolute;left:0;right:0;bottom:0;padding-top:3mm;border-top:.20mm solid #000;
  display:flex;justify-content:space-between;align-items:center;font-size:8pt}
.back .brand {margin-top:55mm;height:31mm}
.back .contact {margin-top:12mm}
.back h1{font-size:28pt;text-align:right;margin-top:9mm}
.back .summary {font-size:12pt}
.phone {direction:ltr;unicode-bidi:isolate;white-space:nowrap}
"""


def qr_vector(url):
    matrix=cv2.QRCodeEncoder_create().encode(url)
    active=np.column_stack(np.where(matrix==0))
    y0,x0=active.min(axis=0)
    y1,x1=active.max(axis=0)+1
    matrix=matrix[y0:y1,x0:x1]
    # Explicit four-module clear quiet zone around the real QR symbol.
    size=matrix.shape[0]+8
    traces="".join(f"M{x+4} {y+4}h1v1h-1z" for y,x in np.column_stack(np.where(matrix==0)))
    return (f'<svg aria-label="Instagram QR" xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="0 0 {size} {size}"><rect width="{size}" height="{size}" fill="#fff"/>'
            f'<path fill="#000" d="{traces}"/></svg>')


def contact(profile):
    phones="  /  ".join(profile["phone"])
    return (f'<div class="contact"><h2>راه‌های ارتباطی</h2>'
            f'<p><strong>دفتر مرکزی</strong> {Q(profile["head_office_fa"])}</p>'
            f'<p><strong>دفتر پخش</strong> {Q(profile["distribution_office_fa"])}</p>'
            f'<p><strong>تماس</strong> <bdi class="phone" dir="ltr">{Q(phones)}</bdi></p></div>')


def instagram(profile):
    url=Q(profile["instagram_url"],quote=True)
    return (f'<div class="instagram"><a href="{url}">{qr_vector(profile["instagram_url"])}</a>'
            f'<div><p>اینستاگرام رسمی</p><a dir="ltr" href="{url}"><strong>'
            f'{Q(profile["instagram_handle"])}</strong></a></div></div>')


def logo(logos,key,width):
    file,(w,h)=logos[key]
    return image_tag(file,width,width*h/w,key)


def brand(logos,wide=False):
    return '<div class="brand">'+logo(logos,"en",27 if not wide else 34)+logo(logos,"fa",21 if not wide else 45)+'</div>'


def cover_scene(manifest,output):
    spec=inventory.read(manifest)
    products,report=inventory.validate(spec,manifest.parent)
    if report["errors"]:
        raise ValueError(report["errors"])
    book={p["id"]:(p,r) for p,r in zip(products,report["assets"])}
    choices=[("DEL-0150",26,31,53),("CHA-0113",69,16,71),("DEL-0172",112,38,47)]
    slots=[]
    picked=[]
    sources=[]
    for sku,x,y,h in choices:
        product,record=book[sku]
        ratio=product["source_size"][0]/product["source_size"][1]
        h=min(h,product["source_size"][1]*25.4/312)
        w=h*ratio
        slots.append(Slot(sku,x-w/2,y,w,h,0,0))
        product.update(digest=record["asset_sha256"],asset_source_digest=record["source_sha256"])
        picked.append(product)
        sources.append({**record,"usage":"front cover illustration"})
    direction=Direction("Trade assortment",(146,96,59),(245,227,201),"warm studio light",
                        "cluster",(),tuple(s[0] for s in choices),())
    proposal=Candidate("cover source photograph cluster","sweep",tuple(slots),0,17,142,99)
    im,metrics=stage(proposal,picked,direction,{},"left",ppi=314)
    im.save(output,icc_profile=SRGB.tobytes())
    return {"sources":sources,"placements":metrics["native"]}


def decode_qr(pdf,page_no):
    with fitz.open(pdf) as doc:
        page=doc[page_no]
        # Render the final separated page at print resolution.
        rendered=page.get_pixmap(dpi=450,alpha=False)
        pixels=np.frombuffer(rendered.samples,np.uint8).reshape(rendered.height,rendered.width,rendered.n)
        value,points,_=cv2.QRCodeDetector().detectAndDecode(pixels)
        if not value:
            # Bottom/right editorial contact region, retaining the entire quiet zone.
            x0,y0=round(rendered.width*.35),round(rendered.height*.44)
            value,points,_=cv2.QRCodeDetector().detectAndDecode(pixels[y0:,x0:].copy())
        return value


def split(pdf,output,names):
    for i,name in enumerate(names):
        with pikepdf.open(pdf) as current:
            for j in reversed(range(len(current.pages))):
                if j!=i:
                    del current.pages[j]
            current.save(output/name)


def run(manifest, output, chromium):
    output.mkdir(parents=True,exist_ok=True)
    (output/"pages").mkdir(exist_ok=True)
    (output/"proofs").mkdir(exist_ok=True)
    (output/"validation").mkdir(exist_ok=True)
    profile=json.loads((HERE/"source/official_corporate_profile.json").read_text(encoding="utf-8"))
    copy=profile["approved_intro_fa"]
    names=("001_front_cover","002_corporate_trade","003_corporate_technology","back_cover")
    with tempfile.TemporaryDirectory() as work:
        work=Path(work)
        stage_path=work/"cover.png"
        assets=cover_scene(manifest,stage_path)
        logos={label:cache_image(KIT/"assets"/f"ak_{label}_br.png",work,False) for label in ("fa","en","mark")}
        def footer(text,page=""):
            return f'<div class="footer"><span>{text}</span>{logo(logos,"mark",7)}<span>{page}</span></div>'
        def wrap(side,section,inside):
            return f'<section class="page {section}"><main class="content {side}">{inside}</main></section>'
        cover=wrap("left","cover",brand(logos,True)+'<div class="rail"></div>'
                   '<p class="kicker" dir="rtl">بازرگانی اخوان</p>'
                   '<div class="titles"><h1 dir="rtl"><span>کاتالوگ</span><span>محصولات</span></h1></div>'
                   '<div class="caption"><p class="summary" dir="rtl">مجموعه محصولات عرضه عمده</p></div>'
                   f'<div class="hero">{image_tag(stage_path,142,99,"Authentic product photographs")}</div>')
        def intro(side,eyebrow,title,paras,extra,folio):
            return wrap(side,"intro",brand(logos)+'<div class="rail"></div>'
                        f'<p class="kicker" dir="rtl">{eyebrow}</p>'
                        f'<div class="titles"><h1>{title}</h1></div><div class="caption deck"></div>'
                        '<div class="copy">'+"".join(f"<p>{Q(t)}</p>" for t in paras)+"</div>"+
                        extra+footer("AKHAVAN",folio))
        p2=intro("right","درباره ما","بازرگانی اخوان",copy[:2],'<div class="endrule"></div>'+contact(profile),"۰۲")
        p3=intro("left","فناوری صنعت پخش","فروش و توزیع هوشمند",copy[2:],
                 '<div class="endrule"></div>'+f'<p class="tagline">{Q(profile["tagline_fa"])}</p>'+instagram(profile),"۰۳")
        back=wrap("back","backpage",brand(logos,True)+'<div class="rail"></div>'
                  '<div class="titles"><h1 dir="rtl">بازرگانی اخوان</h1></div>'
                  f'<div class="caption"><p class="summary">{Q(profile["tagline_fa"])}</p></div>'
                  +contact(profile)+instagram(profile)+footer("AKHAVAN"))
        tmp=work/"corporate.html"
        tmp.write_text('<!doctype html><html lang="fa"><meta charset="utf-8"><style>'+
                       get_fonts({},HERE)+CSS+'</style><body>'+cover+p2+p3+back+'</body></html>',encoding="utf-8")
        rgb=output/"proofs"/"AKHAVAN_OPENING_AND_BACK_RGB.pdf"
        render_proof(tmp,rgb,chromium)
        cmyk=output/"proofs"/"AKHAVAN_OPENING_AND_BACK_CMYK.pdf"
        separation=process(rgb,cmyk,"AKHAVAN / Corporate and cover pages")
        check=inspect(cmyk,binding=6,first_left=True)
        if check["errors"]:
            raise ValueError(check["errors"])
        codes={names[i]:decode_qr(cmyk,i) for i in (2,3)}
        if any(value!=profile["instagram_url"] for value in codes.values()):
            raise ValueError(f"CMYK Instagram QR failed scan: {codes}")
        with fitz.open(cmyk) as doc:
            assert len(doc)==4
            for i,page in enumerate(doc):
                page.get_pixmap(dpi=95,alpha=False).save(output/"validation"/f"{names[i]}.png")
        split(rgb,output/"pages",[n+"_RGB.pdf" for n in names])
        split(cmyk,output/"pages",[n+"_CMYK.pdf" for n in names])
        # Review-copy geometry follows the bound RTL read order, page 2 on the right.
        with fitz.open(rgb) as source, fitz.open() as dest:
            spread=dest.new_page(width=340*MM,height=240*MM)
            clip=fitz.Rect(3*MM,3*MM,173*MM,243*MM)
            for i in (1,2):
                x=(2-i)*170*MM
                spread.show_pdf_page(fitz.Rect(x,0,x+170*MM,240*MM),source,i,clip=clip)
            dest.save(output/"proofs"/"AKHAVAN_CORPORATE_FACING_SPREAD.pdf",deflate=True,garbage=4)
        write_json(output/"validation"/"opening_print_preflight.json",
                   {"draft_scope":"front cover, corporate spread and back cover",
                    "structure":check,"separation":separation,"qr_scans_at_450_dpi":codes,
                    "stock_assets":assets})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved_v11_manifest",type=Path)
    p.add_argument("--chromium")
    a=p.parse_args()
    run(a.approved_v11_manifest.resolve(),HERE,a.chromium)
