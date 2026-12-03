"""Generate bilingual editorial proofs and a structurally preflighted CMYK PDF."""
import html
import json
import mimetypes
import re
import tempfile
import unicodedata
from pathlib import Path
from portable.page_pdfs import split_pages
from urllib.request import url2pathname

import fitz
from PIL import Image
from playwright.sync_api import sync_playwright

from advanced.color_management import SRGB, srgb
from catalog import inventory, layout
from post_cmyk import process
from preflight import inspect

ROOT = Path(__file__).resolve().parents[1]
BRANDS = ("ak_fa_br.png", "ak_en_br.png", "ak_mark_br.png")
DIRECTIONS = {
    "beverage": "Bright directional light, a restrained citrus palette and ingredients matched to the verified flavor.",
    "coffee": "Warm low-key side lighting, natural roasted ingredients and tactile packaging.",
    "legume": "Natural tones, dense grain textures and ingredient props matched to the product.",
    "spice": "Warm directional light, layered jar heights and color grounded in the actual spices.",
    "detergent": "Cool studio light, white and blue surfaces and controlled reflections.",
    "energy": "Directional strip lighting, rich contrast and legible metallic surfaces.",
    "dairy": "Neutral daylight, pale surfaces and faithful white balance.",
    "sauce": "Warm food photography with ingredients drawn from the product record.",
    "canned": "Directional food photography with verified ingredients and controlled metal highlights.",
}
STYLES = """
@page {size:176mm 246mm; margin:0}
* {box-sizing:border-box}
html,body {padding:0;margin:0;color:#000;font-family:Edition}
body {font-weight:500; line-height:1.19}
.page {position:relative;width:176mm;height:245.95mm;background:white;break-after:page}
.page:last-child {break-after:auto}
.content {position:absolute; left:19mm; right:13mm; top:13mm; bottom:13mm}
.page:nth-child(even) .content {left:13mm;right:19mm}
.brand {display:flex;align-items:center;justify-content:space-between;height:13mm}
.brand>div {display:flex;align-items:center;gap:4mm}
.titles {margin:9.5mm 0 0;display:flex;align-items:end;justify-content:space-between;gap:5mm}
h1,h2,p {margin:0}
h1 {font-size:26pt;line-height:1.09;font-weight:900}
h2 {font-size:20pt;line-height:1.12;font-weight:900}
.line {border-top:.23mm solid #000;margin-top:3mm}
.caption {display:flex;justify-content:space-between;gap:6mm;margin:3.3mm 0 0;font-size:9pt}
.slots {position:absolute;top:58mm;left:0;width:144mm;height:149mm}
.slot {position:absolute;text-align:center}
.slot img {display:block;margin:0 auto}
.label {margin-top:2mm; height:22mm;text-align:center;font-size:8.5pt;overflow-wrap:anywhere}
.label .name {font-weight:700;font-size:10pt}
.label .details {margin-top:1mm}
.label .sku {font-weight:500;font-size:8pt}
.hero {position:absolute;top:68mm;left:0}
.opener-notes {position:absolute;top:164mm;left:0;right:0;display:grid;grid-template-columns:1fr 1fr;gap:7mm;font-size:12pt}
.opener-notes strong {font-weight:700}
.nohero {top:89mm}
.footer {left:0;right:0;bottom:0;position:absolute;border-top:.2mm solid #000;padding-top:3mm;display:flex;justify-content:space-between;align-items:center;font-size:8pt;gap:5mm}
"""
E = html.escape


def cache_image(source, cache, trim=True):
    key = inventory.hash_file(source)
    target = cache / f"{key}-{'trim' if trim else 'full'}.png"
    im = srgb(inventory.exif_image(source))
    alpha = im.getchannel("A")
    bounds = alpha.getbbox()
    if not bounds:
        raise ValueError(f"Empty image: {source}")
    if trim:
        im = im.crop(bounds)
    if not target.exists():
        Image.alpha_composite(Image.new("RGBA", im.size, "white"), im).convert("RGB").save(target)
    return target, im.size


def image_tag(path, width, height, alt):
    return f'<img src="{E(path.as_uri(), quote=True)}" style="width:{width:.4f}mm;height:{height:.4f}mm" alt="{E(alt, quote=True)}">'


def get_fonts(spec, root):
    fonts = spec.get("fonts") or {
        weight: str(ROOT/"fonts/reference"/f"Vazirmatn-UI-{name}.ttf")
        for weight,name in (("500","Medium"),("700","Bold"),("900","Black"))
    }
    faces = []
    for weight in ("500", "700", "900"):
        if weight not in fonts:
            raise ValueError(f"Approved UI font weight {weight} is missing")
        path = inventory.file_at(root,fonts[weight])
        if path.suffix.lower() not in {".ttf",".otf"}:
            raise ValueError("Supply the three approved TrueType or OpenType fonts")
        faces.append(f"@font-face {{font-family:Edition;src:url('{path.as_uri()}');font-weight:{weight}}}")
    return "\n".join(faces)


def make_html(spec, products, root, work):
    pages = layout.plan(products, spec.get("capacity",6))
    html_pages, records = [], []
    synthetic = spec.get("synthetic",False)
    cache = work / "raster"
    cache.mkdir()
    logos = [cache_image(ROOT / "assets" / f, cache, trim=False) for f in BRANDS]
    mark = image_tag(logos[2][0], 6.4, 6.4*logos[2][1][1]/logos[2][1][0], "Akhavan signature")
    for number, page in enumerate(pages,1):
        key = page["family"]
        family = spec.get("families",{}).get(key,{})
        safe = []
        picked_mode = "section opener"
        candidates = []
        group_assets = [p for p in products if p["family"] == key and p["supplier"] == page["supplier"]]
        supplier_logo = next((p["supplier_logo"] for p in group_assets if p.get("supplier_logo")), None)
        left_logo = image_tag(logos[1][0],31,31*logos[1][1][1]/logos[1][1][0],"Akhavan Group")
        fa_logo = image_tag(logos[0][0],18,18*logos[0][1][1]/logos[0][1][0],"اخوان")
        if supplier_logo:
            logo, (lw,lh) = cache_image(inventory.file_at(root,supplier_logo),cache)
            w = min(24,7*lw/lh,lw*25.4/304)
            left_logo += image_tag(logo,w,w*lh/lw,page["supplier"])
        titles = f'<div class="titles"><h1>{E(family.get("title_en",key))}</h1>'
        if family.get("title_fa"):
            titles += f'<h2 lang="fa" dir="rtl">{E(family["title_fa"])}</h2>'
        titles += '</div><div class="line"></div>'
        strap = ("Studio photography study" if page["opener"] else "Product assortment") if synthetic else (
            "Product family" if page["opener"] else "Product assortment")
        content = (f'<div class="brand"><div>{left_logo}</div>{fa_logo}</div>{titles}'
                   f'<div class="caption"><span>{E(strap)}</span><span>{E(str(page["supplier"]))}</span></div>')
        if page["opener"]:
            hero = family.get("hero")
            if hero:
                file = inventory.file_at(root, hero["image"])
                if inventory.hash_file(file) != hero.get("sha256") or not hero.get("reviewer"):
                    raise ValueError(f"{key}: hero requires image hash and reviewer")
                plate,(w,h) = cache_image(file,cache,trim=False)
                mmw = min(144, w*25.4/304, 92*w/h)
                if mmw < 82:
                    raise ValueError(f"{key}: hero too small at 300 PPI")
                content += f'<div class="hero">{image_tag(plate,mmw,mmw*h/w, key+" studio composition")}</div>'
                safe.append({"hero_sha256":hero["sha256"],"reviewer":hero["reviewer"]})
            note_en = family.get("description_en", "")
            note_fa = family.get("description_fa", "")
            if not note_en and not note_fa:
                note_en = f"{len(group_assets)} SKU" + ("s" if len(group_assets)!=1 else "") + " in this product family."
            content += (f'<div class="opener-notes{"" if hero else " nohero"}">'
                        f'<p>{E(note_en)}</p><p lang="fa" dir="rtl">{E(note_fa)}</p></div>')
        else:
            best,candidates = layout.photos(page["items"],number)
            _,picked_mode,boxes,measured = best
            content += '<div class="slots">'
            for item,(x,y,w,h) in zip(page["items"],boxes):
                w,h = w*.993,h*.993
                photo,_ = cache_image(item["asset"],cache)
                fields = [str(item.get(k)) for k in ("flavor","weight","volume") if item.get(k)]
                if item.get("pack_count"):
                    fields.append(f'{item["pack_count"]:g} per case')
                caption_w = max(layout.MIN_SLOT_W,w+4)
                caption_x = x+(w-caption_w)/2
                content += (f'<div class="slot" style="left:{caption_x:.4f}mm;top:{y:.4f}mm;width:{caption_w:.4f}mm">'
                            f'{image_tag(photo,w,h,item["name_en"])}<div class="label">'
                            f'<div class="name">{E(item["name_en"])}</div>')
                if item.get("name_fa"):
                    content += f'<div class="name" lang="fa" dir="rtl">{E(item["name_fa"])}</div>'
                content += (f'<div class="details">{E(" · ".join(fields))}</div>'
                            f'<div class="sku">SKU {E(item["id"])}</div></div></div>')
                safe.append({"id":item["id"], "box_mm":[round(v,3) for v in (x,y,w,h)],
                             "native_ppi":round(item["source_size"][1]*25.4/h,2),"measured_scale":measured})
            content += "</div>"
        notice = "SYNTHETIC FIXTURES / PROOF ONLY" if synthetic else "AKHAVAN GROUP"
        content += f'<div class="footer"><span>{notice}</span>{mark}<span>{number:02d}</span></div>'
        html_pages.append(f'<section class="page"><main class="content">{content}</main></section>')
        records.append({"page":number, "family":key, "mode":picked_mode, "candidate_scores":candidates,"placements":safe})
    html_file = work / "edition.html"
    html_file.write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><style>' +
        get_fonts(spec,root)+STYLES+'</style><body>'+"\n".join(html_pages)+"</body></html>",encoding="utf-8")
    return html_file,records


CHECK_DOM = """() => {
const errors = [];
const hit = (a,b) => Math.min(a.right,b.right)-Math.max(a.left,b.left) > 0.6 &&
                     Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top) > 0.6;
const inside = (a,b) => a.left >= b.left-0.8 && a.right <= b.right+0.8 &&
                         a.top >= b.top-0.8 && a.bottom <= b.bottom+0.8;
document.querySelectorAll('.content').forEach((page,i)=>{
  const area=page.getBoundingClientRect();
  const slot = [...page.querySelectorAll('.slot')];
  const titles = page.querySelector('.titles').getBoundingClientRect();
  const caption = page.querySelector('.caption').getBoundingClientRect();
  for (const [pos,s] of slot.entries()){
    const b=s.getBoundingClientRect();
    const label=s.querySelector('.label');
    if(label.scrollHeight>label.clientHeight+1) errors.push('p'+(i+1)+' label overflow');
    if(slot.slice(0,pos).some(o=>hit(o.getBoundingClientRect(),b))) errors.push('p'+(i+1)+' collision');
  }
  for(const s of page.querySelectorAll('.brand, .titles, .caption, .opener-notes, .hero, .slot, img, .footer')){
    if(!inside(s.getBoundingClientRect(),area)) errors.push('p'+(i+1)+' unsafe margin '+s.className);
  }
  const main=[...page.querySelectorAll('.slot,.hero,.opener-notes,.footer')];
  for (const [idx,s] of main.entries()) {
    const b=s.getBoundingClientRect();
    if(hit(titles,b)||hit(caption,b)||main.slice(0,idx).some(o=>hit(o.getBoundingClientRect(),b)))
      errors.push('p'+(i+1)+' content overlap');
  }
});
return errors;
}"""


def render_proof(html_file, target, chromium=None, dom_check=CHECK_DOM):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chromium)
        page = browser.new_page(viewport={"width": 670, "height": 940})
        # Fulfill requests in memory using only assets enumerated in the generated HTML.
        # This also keeps local font loading independent of file: origin restrictions.
        origin = "https://akhavan-catalog.invalid"
        markup = html_file.read_text(encoding="utf-8")
        links = sorted(set(re.findall(r"file://[^'\"]+",markup)),key=len,reverse=True)
        assets = {f"{origin}/file/{i}":Path(url2pathname(uri.removeprefix("file://")))
                  for i,uri in enumerate(links)}
        for uri,address in zip(links,assets):
            markup = markup.replace(uri,address)
        def local_asset(route):
            request = route.request.url
            if request == origin+"/edition":
                route.fulfill(body=markup,content_type="text/html; charset=utf-8")
            elif request in assets:
                asset = assets[request]
                route.fulfill(path=asset,content_type=mimetypes.guess_type(asset)[0] or "application/octet-stream")
            else:
                route.abort()
        page.route("**/*",local_asset)
        page.goto(origin+"/edition", wait_until="networkidle")
        page.emulate_media(media="print")
        page.evaluate("document.fonts.ready")
        if not page.evaluate("""() => [...document.fonts].every(f=> f.status==='loaded'||f.status==='unloaded')
                               && [...document.images].every(i => i.complete && i.naturalWidth)"""):
            raise ValueError("A font or image failed to load")
        characters = {c for c in page.locator("body").inner_text() if not c.isspace() and
                      unicodedata.category(c) != "Cf"}
        for path in assets.values():
            if path.suffix.lower() not in {".ttf",".otf"}:
                continue
            font = fitz.Font(fontfile=str(path))
            missing = sorted(f"U+{ord(c):04X}" for c in characters if not font.has_glyph(ord(c),fallback=False))
            if missing:
                raise ValueError(f"{path.name}: missing glyphs {', '.join(missing)}")
        result = page.evaluate(dom_check)
        if result:
            raise ValueError("; ".join(result))
        page.pdf(path=target, print_background=True, prefer_css_page_size=True)
        browser.close()


def write_json(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


def run(manifest, output, chromium=None, cmyk=False):
    manifest, output = Path(manifest).resolve(), Path(output).resolve()
    root = manifest.parent
    output.mkdir(parents=True,exist_ok=True)
    if any((output/name).exists() for name in ("proof_RGB.pdf","candidate_CMYK.pdf")):
        raise ValueError("Choose a fresh output directory so the previous complete edition is preserved")
    spec = inventory.read(manifest)
    products, validation = inventory.validate(spec,root)
    write_json(output/"intake.json",validation)
    if validation["errors"]:
        raise ValueError(f"Fix the inventory errors in {output/'intake.json'}")
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        work = Path(tmp)
        html_file, records = make_html(spec,products,root,work)
        ids = [r["id"] for page in records for r in page["placements"] if "id" in r]
        if sorted(ids) != sorted(p["id"] for p in products):
            raise ValueError("Internal SKU coverage mismatch")
        render_proof(html_file,work/"proof_RGB.pdf",chromium)
        with fitz.open(work/"proof_RGB.pdf") as doc:
            if len(doc) != len(records):
                raise ValueError("Pagination mismatch in PDF")
        review = {"status":"VISUAL_REVIEW_REQUIRED","synthetic":bool(spec.get("synthetic")),
                  "pages":records,"sku_count":len(ids),"approved_assets":sum(p["verified"] for p in products)}
        (work/"proof_RGB.pdf").replace(output/"proof_RGB.pdf")
        split_pages(output/"proof_RGB.pdf",output/"pages")
        write_json(output/"review.json",review)
        if cmyk:
            if not all(p["verified"] for p in products):
                raise ValueError("Complete product authenticity review before exporting a CMYK candidate")
            if not spec.get("synthetic") and (not spec.get("press_profile_approval") or any(not p.get("supplier_logo") for p in products)):
                raise ValueError("Printer profile approval reference and supplier logos required for a commercial candidate")
            separation = process(output/"proof_RGB.pdf",work/"candidate_CMYK.pdf",spec.get("title","Akhavan Catalogue"))
            check = inspect(work/"candidate_CMYK.pdf")
            check["file"] = "candidate_CMYK.pdf"
            write_json(output/"preflight.json",{"structure":check,"separation":separation})
            if check["errors"]:
                raise ValueError("CMYK candidate failed structural preflight")
            (work/"candidate_CMYK.pdf").replace(output/"candidate_CMYK.pdf")
    return review
