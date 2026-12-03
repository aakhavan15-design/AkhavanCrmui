"""Plan, render, evaluate and export a coordinated portrait edition."""
import html
import json
import re
import tempfile
from dataclasses import asdict,replace
from pathlib import Path

import fitz
from PIL import Image

from advanced.color_management import SRGB
from catalog import inventory
from portable.page_pdfs import split_pages
from catalog.edition import ROOT,cache_image,get_fonts,image_tag,render_proof,write_json
from editorial import assets,critic,direction,intelligence,solver,staging
from post_cmyk import process
from preflight import inspect

BUDGETS={"preview":4,"standard":8,"final":12}
Q=html.escape
CSS="""
@page {size:176mm 246mm; margin:0}
* {box-sizing:border-box}
html,body {padding:0;margin:0;color:#000;font-family:Edition}
body {font-weight:500;line-height:1.16}
.page {position:relative;width:176mm;height:245.95mm;background:white;break-after:page}
.page:last-child {break-after:auto}
.content {position:absolute;top:13mm;bottom:13mm}
.brand {display:flex;align-items:center;justify-content:space-between;height:13mm}
.titles {margin:7mm 0 0;display:flex;align-items:flex-end;justify-content:space-between;gap:7mm}
h1,h2,p {margin:0}
h1 {font-size:27pt;font-weight:900;line-height:1.04}
h2 {font-size:26pt;font-weight:900;line-height:1.04}
.english {font-size:17pt}
.caption {display:flex;justify-content:space-between;gap:6mm;margin:3mm 0 0;padding-top:2.7mm;
          border-top:.22mm solid #000;font-size:10pt}
.stage {position:absolute;top:51mm;left:0;height:155mm}
.stage>img {display:block}
.slot {position:absolute;text-align:center}
.slot .label {font-size:8pt;overflow-wrap:anywhere;line-height:1.10}
.slot .name {font-size:9.1pt;font-weight:700}
.slot .detail {padding-top:.6mm}
.slot .sku {font-size:7.6pt}
.footer {left:0;right:0;bottom:0;position:absolute;border-top:.22mm solid #000;padding-top:3mm;
         display:flex;justify-content:space-between;align-items:center;font-size:8pt;gap:5mm}
"""


def safe_number(value, enabled):
    text=str(value)
    return text.translate(str.maketrans("0123456789","۰۱۲۳۴۵۶۷۸۹")) if enabled else text


def header(page, spec, logos):
    family=page["items"][0]["family"]
    settings=spec.get("families",{}).get(family,{})
    brand=page["brand"]
    rtl=settings.get("brand_fa")
    if rtl:
        titles=f'<h1 class="english">{Q(brand)}</h1><h2 lang="fa" dir="rtl">{Q(rtl)}</h2>'
    else:
        titles=f'<h1>{Q(brand)}</h1>'
    groups=list(dict.fromkeys(p["family"] for p in page["items"]))
    en="  /  ".join(groups)
    fa=settings.get("title_fa","") if len(groups)==1 else ""
    left=image_tag(logos["en"][0],27,27*logos["en"][1][1]/logos["en"][1][0],"Akhavan")
    supplier_logo=next((p["supplier_logo"] for p in page["items"] if p.get("supplier_logo")),None)
    if supplier_logo:
        path,(sw,sh)=cache_image(inventory.file_at(page["root"],supplier_logo),page["cache"])
        w=min(17,sw*25.4/310,9*sw/sh)
        left+=image_tag(path,w,w*sh/sw,brand)
    right=image_tag(logos["fa"][0],20,20*logos["fa"][1][1]/logos["fa"][1][0],"اخوان")
    return (f'<div class="brand"><div>{left}</div>{right}</div><div class="titles">{titles}</div>'
            f'<div class="caption"><span>{Q(en)}</span><strong lang="fa" dir="rtl">{Q(fa)}</strong></div>')


def markup_page(page,spec,logos):
    left=13+page["binding"] if page["side"]=="right" else 13
    right=13+page["binding"] if page["side"]=="left" else 13
    info=header(page,spec,logos)
    c=page["candidate"]
    info+=f'<div class="stage">{image_tag(page["image"],c.width,c.height,"Reviewed source-photo composition")}'
    by_id={p["id"]:p for p in page["items"]}
    for slot in c.slots:
        l,t,r,_=slot.caption_box
        p=by_id[slot.id]
        value=" · ".join(str(p[k]) for k in ("flavor","weight","volume") if p.get(k))
        if p.get("pack_count"):
            value=(value+" · " if value else "")+f'{int(p["pack_count"])} sachets'
        fa=f'<div class="name" lang="fa" dir="rtl">{Q(p["name_fa"])}</div>' if p.get("name_fa") else ""
        captions=(f'<div class="label" style="height:{slot.caption_h:.4f}mm">'
                  f'<div class="name">{Q(p["name_en"])}</div>{fa}'
                  f'<div class="detail">{Q(safe_number(value,spec.get("persian_digits")))}</div>'
                  f'<div class="sku">{Q(slot.id)}</div></div>')
        info+=f'<div class="slot" style="left:{l:.4f}mm;top:{t:.4f}mm;width:{r-l:.4f}mm">{captions}</div>'
    info+="</div>"
    note="PRODUCT PROOF / APPROVAL PENDING"
    signature=image_tag(logos["mark"][0],6.1,6.1*logos["mark"][1][1]/logos["mark"][1][0],"Akhavan signature")
    folio=safe_number(f'{page["number"]:02d}',spec.get("persian_digits"))
    info+=f'<div class="footer"><span>{note}</span>{signature}<span>{folio}</span></div>'
    return f'<section class="page"><main class="content" style="left:{left}mm;right:{right}mm">{info}</main></section>'


def choose(items,brief,props,side,seed,budget,width,memory,min_mm):
    options=solver.candidates(items,brief,budget,seed,width,side=="right",memory,min_mm)
    if not options:
        raise ValueError(f"{items[0]['brand']}: no readable {min_mm:g} mm placement at native 300 PPI. Review source resolution or budget.")
    results=[]
    font=ROOT/"fonts/reference/Vazirmatn-UI-Medium.ttf"
    for c in options:
        thumb,metrics=staging.stage(c,items,brief,props,side,94,True,font)
        results.append((c,critic.estimate(thumb,c,metrics,memory)))
    return sorted(results,key=lambda x:x[1]["rank"],reverse=True)


def options_for_spread(group,number,spec,budget,width,memory,props):
    rtl=spec.get("relationship")=="rtl"
    leftfirst=not rtl
    sources=[]
    for index,items in enumerate(group):
        if not items:
            continue
        page_no=number+index
        is_left=leftfirst==(page_no%2==1)
        side="left" if is_left else "right"
        brief=direction.plan(items,spec.get("direction_profiles"))
        sources.append((items,side,page_no,brief))
    if len(sources)==2:
        # Intermediate hue keeps the scale and lighting of the two editorial stages related.
        primary,second=(x[3] for x in sources)
        accents=tuple(round(a*.65+b*.35) for a,b in zip(primary.accent,second.accent))
        sources=[(items,side,no,replace(brief,accent=accents)) for items,side,no,brief in sources]
    option_sets=[]
    for items,side,no,brief in sources:
        ranked=choose(items,brief,props,side,int(spec.get("seed",11))+no*231,budget,width,memory,
                      float(spec.get("minimum_product_mm",22)))
        attempts=int(spec.get("redesign_iterations",1))
        if not 0<=attempts<=3:
            raise ValueError("Redesign iteration limit is 0–3")
        for attempt in range(attempts):
            if not ranked[0][1]["findings"]:
                break
            discourage=(*memory,ranked[0][0].strategy,ranked[0][0].strategy)
            extra=choose(items,brief,props,side,int(spec.get("seed",11))+no*231+719*(attempt+1),
                         min(budget,6),width,discourage,float(spec.get("minimum_product_mm",22)))
            ranked=sorted([*ranked,*extra],key=lambda x:(
                not bool(x[1]["findings"]),x[1]["rank"]),reverse=True)
        option_sets.append(ranked)
    if len(sources)==2:
        def score(pair):
            left,right=pair
            y1=left[1]["image_metrics"]["saliency_center"][1]
            y2=right[1]["image_metrics"]["saliency_center"][1]
            return left[1]["rank"]+right[1]["rank"]-12*abs(y1-y2)-8*(left[0].strategy==right[0].strategy)
        selected=max(((a,b) for a in option_sets[0][:6] for b in option_sets[1][:6]),key=score)
    else:
        selected=(option_sets[0][0],)
    return sources,option_sets,selected


def facing_pdf(source,dst,rtl,preview_dir):
    layout=fitz.open()
    mm=72/25.4
    preview_dir.mkdir(exist_ok=True)
    with fitz.open(source) as pages:
        for i in range(0,len(pages),2):
            target=layout.new_page(width=340*mm,height=240*mm)
            listed=list(range(i,min(i+2,len(pages))))
            for j,page in enumerate(listed):
                side=1-j if rtl else j
                box=fitz.Rect(side*170*mm,0,(side+1)*170*mm,240*mm)
                media=pages[page].rect
                clip=fitz.Rect(3*mm,3*mm,media.width-3*mm,media.height-3*mm)
                target.show_pdf_page(box,pages,page,clip=clip,keep_proportion=False)
            pix=target.get_pixmap(matrix=fitz.Matrix(.94,.94),alpha=False)
            pix.save(preview_dir/f"spread_{i//2+1:02d}.png")
    layout.save(dst,garbage=4,deflate=True)
    layout.close()


def split_suppliers(rgb,records,output):
    names={"Delpazir":"Delpazir","Chavil":"Chavil_Legumes","Black Royal":"Black_Royal","Miscaf":"Miscaf"}
    with fitz.open(rgb) as source:
        for brand in dict.fromkeys(p["brand"] for p in records):
            ids=[p["number"]-1 for p in records if p["brand"]==brand]
            name=names.get(brand,re.sub(r"[^a-zA-Z0-9]+","_",brand).strip("_") or f"Supplier_{ids[0]+1}")
            proof=fitz.open()
            for page in ids:
                proof.insert_pdf(source,from_page=page,to_page=page)
            proof.save(output/f"{name}_V11_Proof.pdf",garbage=4,deflate=True)
            proof.close()


def print_candidate(rgb,output,spec,binding):
    stage=output/".candidate.partial.pdf"
    file=output/"AKHAVAN_V11_CMYK_Candidate.pdf"
    try:
        conversions=process(rgb,stage,spec.get("title","Akhavan V11"))
        check=inspect(stage,binding=binding,first_left=spec.get("relationship")!="rtl")
        check["file"]=file.name
        write_json(output/"print_preflight.json",{"structure":check,"separation":conversions})
        if check["errors"]:
            raise ValueError("Print candidate failed preflight. Read print_preflight.json.")
        stage.replace(file)
    finally:
        stage.unlink(missing_ok=True)
    return file


def stage_digest(candidate,brief,items,props,side):
    return assets.cache_id({"edition":"v11-scene-4","candidate":asdict(candidate),"brief":brief.record(),
                            "photos":[p["digest"] for p in items],"side":side,
                            "props":[entry["sha256"] for values in props.values() for entry in values]})


def run(manifest,output,mode="final",chromium=None,cmyk=False,supplier=None,resume=False,spread_index=None):
    manifest,output=Path(manifest).resolve(),Path(output).resolve()
    spec=inventory.read(manifest)
    if supplier:
        spec["products"]=[p for p in spec["products"] if supplier in (p["supplier"],p.get("brand"))]
    output.mkdir(parents=True,exist_ok=True)
    items,intake=intelligence.products(spec,manifest.parent)
    for p,r in zip(items,intake["assets"]):
        p["digest"]=r["asset_sha256"]
        p["asset_source_digest"]=r["source_sha256"]
    _,graph=intelligence.graph(items)
    write_json(output/"intake.json",intake)
    write_json(output/"product_graph.json",graph)
    sections=solver.paginate(items,spec.get("budgets",{}))
    props=assets.asset_library(inventory.file_at(manifest.parent,spec["props"]) if spec.get("props") else None)
    if cmyk and (not all(p["verified"] and p["intelligence"]["confidence"]=="reviewed" for p in items)
                 or (not spec.get("proof_only") and not spec.get("press_profile_approval"))):
        raise ValueError("Print workflow requires source-bound assets, reviewed classification and printer profile approval")
    binding=float(spec.get("binding_extra_mm",6))
    if not 0<=binding<=18:
        raise ValueError("Binding clearance must be between 0 and 18 mm")
    width=150-binding
    cache=output/".akhavan-cache"
    cache.mkdir(exist_ok=True)
    layout=[]
    for s in sections:
        layout.extend([s["pages"][i:i+2] for i in range(0,len(s["pages"]),2)])
    if any(len(pair)==1 for pair in layout[:-1]):
        raise ValueError("Internal sections need an even page count to keep facing-page order. Select an even budget.")
    if spread_index is not None:
        if not 1<=spread_index<=len(layout):
            raise ValueError("Spread index outside planned edition")
        layout=[layout[spread_index-1]]
    rgb=output/"AKHAVAN_V11_Combined_RGB_Proof.pdf"
    review_path=output/"editorial_review.json"
    engine_hashes=[inventory.hash_file(Path(__file__).with_name(f"{s}.py"))
                   for s in ("book","solver","strategies","critic","staging","direction","assets","intelligence")]
    checkpoint=assets.cache_id([spec,engine_hashes,[p["digest"] for p in items],mode,spread_index,
                                [entry["sha256"] for values in props.values() for entry in values]])
    if resume and rgb.exists() and review_path.exists():
        review=json.loads(review_path.read_text(encoding="utf-8"))
        if review["checkpoint"]==checkpoint and review["rgb_sha256"]==inventory.hash_file(rgb):
            if cmyk:
                print_candidate(rgb,output,spec,binding)
            return review
    pages,records,memory,spread_reports=[],[],[],[]
    for pair in layout:
        sources,options,selected=options_for_spread(pair,len(pages)+1,spec,BUDGETS[mode],width,memory,props)
        spread={"canvas_mm":[340,240],"pages":[],"direction":spec.get("relationship","ltr")}
        for source,ranked,choice in zip(sources,options,selected):
            group,side,no,brief=source
            proposal,crit=choice
            img=cache/(stage_digest(proposal,brief,group,props,side)+".png")
            metadata=img.with_suffix(".json")
            if img.exists() and metadata.exists():
                evidence=json.loads(metadata.read_text(encoding="utf-8"))
                signature=evidence.pop("artifact_sha256",None)
            else:
                signature=None
            if signature is None or signature!=inventory.hash_file(img):
                artwork,evidence=staging.stage(proposal,group,brief,props,side)
                artwork.save(img,icc_profile=SRGB.tobytes())
                write_json(metadata,{**evidence,"artifact_sha256":inventory.hash_file(img)})
            brand=group[0]["brand"] or group[0]["supplier"]
            pages.append({"number":no,"root":manifest.parent,"brand":brand,"side":side,"items":group,
                          "candidate":proposal,"image":img,"binding":binding,"cache":cache})
            record={"number":no,"brand":brand,"physical_side":side,"direction":brief.record(),
                    "selected":asdict(proposal),"review":crit,"evidence":evidence,
                    "evaluated":[{"strategy":c.strategy,**r} for c,r in ranked]}
            records.append(record)
            spread["pages"].append(no)
            memory.append(proposal.strategy)
        spread_reports.append(spread)
    logos={name:cache_image(ROOT/"assets"/f"ak_{label}_br.png",cache,trim=False)
           for name,label in (("en","en"),("fa","fa"),("mark","mark"))}
    with tempfile.TemporaryDirectory(dir=output) as temp:
        temp=Path(temp)
        markup=temp/"edition.html"
        content="".join(markup_page(page,spec,logos) for page in pages)
        markup.write_text('<!doctype html><meta charset="utf-8"><html lang="en"><style>'+
                          get_fonts(spec,manifest.parent)+CSS+"</style><body>"+content+"</body></html>",encoding="utf-8")
        temporary=temp/"proof.pdf"
        render_proof(markup,temporary,chromium)
        with fitz.open(temporary) as opened:
            if len(opened)!=len(pages):
                raise ValueError("PDF page count differs from the planned spread split")
            for page,record in zip(opened,records):
                text=page.get_text()
                if any(slot["id"] not in text for slot in record["selected"]["slots"]):
                    raise ValueError(f"Page {record['number']}: missing SKU text in PDF")
                pixels=page.get_pixmap(matrix=fitz.Matrix(.74,.74),alpha=False)
                image=Image.frombytes("RGB",(pixels.width,pixels.height),pixels.samples)
                record["exported_page_metrics"]=critic.image_metrics(image)
        temporary.replace(rgb)
    split_pages(rgb,output/"pages")
    facing_pdf(rgb,output/"AKHAVAN_V11_Facing_Spreads.pdf",spec.get("relationship")=="rtl",output/"spreads")
    split_suppliers(rgb,records,output)
    review={"checkpoint":checkpoint,"rgb_sha256":inventory.hash_file(rgb),"status":"HUMAN_REVIEW_REQUIRED",
            "production_approved":False,"binding_extra_mm":binding,"spreads":spread_reports,"pages":records}
    write_json(review_path,review)
    if cmyk:
        print_candidate(rgb,output,spec,binding)
    return review
