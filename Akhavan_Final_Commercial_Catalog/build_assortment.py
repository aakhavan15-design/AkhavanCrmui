"""Plan, render, reconcile and progressively publish the commercial assortment."""
import argparse
import html
import json
import math
import os
import subprocess
import sys
import tempfile
from functools import lru_cache
from collections import defaultdict
from pathlib import Path

import fitz
import pikepdf
from PIL import Image

HERE=Path(__file__).resolve().parent
REPO=HERE.parent
KIT=REPO/"Akhavan_Master_Catalog_Kit_V11"
sys.path.insert(0,str(KIT))

from advanced.color_management import SRGB
from catalog import inventory
from catalog.edition import cache_image,get_fonts,image_tag,render_proof,write_json
from editorial import assets,book,critic,direction,intelligence,solver,staging
from post_cmyk import process
from preflight import inspect
from source.record_classification import BRANDS,FAMILIES
import dense_layout

BRANCH="akhavan-final-commercial-catalog"
MM=72/25.4
Q=html.escape
CSS=book.CSS+"""
.content {top:13.6mm;bottom:13.6mm}
.brand {height:13mm}
.titles {margin:5.7mm 0 0}
h1,h2 {font-size:26pt}
.caption {margin-top:3mm}
.caption p {line-height:1.13}
.stagetop {top:51mm;left:1mm}
.slot .name {font-size:9.5pt;line-height:1.16;font-weight:700}
.slot .label {font-size:8pt;line-height:1.15}
.slot .detail {padding-top:.7mm}
.slot .sku {padding-top:.4mm;font-size:7.5pt}
"""


def fmt_fa(value):
    return str(value).translate(str.maketrans("0123456789","۰۱۲۳۴۵۶۷۸۹")).replace(" mL"," میلی‌لیتر").replace(" L"," لیتر").replace(" g"," گرم")


def press_page(products,page_no,scene,candidate,logos):
    inside_left=page_no%2==0
    left,right=(19.6,13.6) if inside_left else (13.6,19.6)
    first=products[0]
    brand=first["brand"]
    supplier=first["supplier"]
    brand_fa=BRANDS.get(brand,brand)
    marks=logo(logos,"en",26,"AKHAVAN")+logo(logos,"fa",20,"اخوان")
    subtitle=" / ".join(FAMILIES[k][1] for k in dict.fromkeys(p["family"] for p in products))
    label=brand if brand!="Kadbanooye Shargh" else ""
    vendor=f'<p dir="rtl">{Q(BRANDS.get(supplier,supplier))}</p>' if supplier!=brand else '<p></p>'
    head=(f'<div class="brand">{marks}</div><div class="titles"><p>{Q(label)}</p>'
          f'<h1 lang="fa" dir="rtl">{Q(brand_fa)}</h1></div><div class="caption">{vendor}'
          f'<p lang="fa" dir="rtl">{Q(subtitle)}</p></div>')
    art=f'<div class="stage stagetop">{image_tag(scene,candidate.width,candidate.height,"ترکیب محصولات")}'
    by_id={p["id"]:p for p in products}
    for slot in candidate.slots:
        l,t,r,_=slot.caption_box
        p=by_id[slot.id]
        fields=[]
        for key in ("format_fa","weight","volume"):
            if val:=p.get(key):
                if str(val) not in p["name_fa"]:
                    fields.append(fmt_fa(val))
        text=" · ".join(fields)
        art+=(f'<div class="slot" style="left:{l:.3f}mm;top:{t:.3f}mm;width:{r-l:.3f}mm">'
              f'<div class="label" style="height:{slot.caption_h:.3f}mm"><div class="name" dir="rtl">'
              f'{Q(p["name_fa"])}</div><div class="detail" dir="rtl">{Q(text)}</div>'
              f'<div class="sku" dir="ltr">{Q(p["id"])}</div></div></div>')
    art+="</div>"
    footer=(f'<div class="footer"><span>AKHAVAN</span>{logo(logos,"mark",6,"اخوان")}'
            f'<span>{fmt_fa(f"{page_no:02d}")}</span></div>')
    return f'<section class="page"><main class="content" style="left:{left}mm;right:{right}mm">{head}{art}{footer}</main></section>'


def logo(logos,label,width,alt):
    path,(w,h)=logos[label]
    return image_tag(path,width,width*h/w,alt)


def minimum_height(group):
    # Source-bound narrow/flat packs keep native PPI; visual captions carry the identification.
    return min(22.0,min(max(7.5,(p["source_size"][1]*25.4/310)*.76) for p in group))


def read_edition(manifest):
    spec=inventory.read(manifest)
    items,intake=intelligence.products(spec,manifest.parent)
    for p,r in zip(items,intake["assets"]):
        p["digest"]=r["asset_sha256"]
        p["asset_source_digest"]=r["source_sha256"]
    return spec,items


def route_brand(group,capacity):
    variants=defaultdict(list)
    for p in group:
        variants[p["family"],p["product_type"]].append(p)
    blocks=[b for _,b in sorted(variants.items())]

    @lru_cache(maxsize=None)
    def visit(start):
        if start==len(blocks):
            return 0,0,()
        best=(float("inf"),float("inf"),())
        part=[]
        for stop in range(start,len(blocks)):
            part.extend(blocks[stop])
            if len(part)>capacity:
                break
            native=minimum_height(part)
            if not (dense_layout.candidates(part,141.5,native) or
                    solver.candidates(part,direction.plan(part),budget=1,width=141.5,min_mm=native)):
                continue
            n,p,tail=visit(stop+1)
            families=len({x["family"] for x in part})
            # Minimize pages first, then minimize unrelated families sharing a page.
            rank=(n+1,p+4*(families-1)+1/(len(part)+1),(tuple(part),*tail))
            if rank[:2]<best[:2]:
                best=rank
        return best
    return visit(0)[2]


def plan_pages(items,restore=()):
    priority=("Delpazir","Chavil","ISTAK","Antares","Hype","Black Royal","Royal","Kadbanooye Shargh","Miscaf","Good Bye")
    lookup={p["id"]:p for p in items}
    pages=[tuple(lookup[sku] for sku in row["items"]) for row in restore]
    placed={p["id"] for page in pages for p in page}
    by=defaultdict(list)
    for p in items:
        if p["id"] not in placed:
            by[p["brand"]].append(p)
    for brand in [*priority,*sorted(set(by)-set(priority))]:
        if not by.get(brand):
            continue
        capacity=8 if brand in {"Chavil","Delpazir","ISTAK"} else 6
        batches=route_brand(by[brand],capacity)
        if not batches:
            raise ValueError(f"{brand}: no validated page partition")
        pages.extend(batches)
    flat=[p["id"] for group in pages for p in group]
    if sorted(flat)!=sorted(p["id"] for p in items):
        raise ValueError("Planning omitted a stock record")
    sections=[]
    for i,group in enumerate(pages,4):
        brand=group[0]["brand"]
        if not sections or sections[-1]["brand"]!=brand:
            sections.append({"brand":brand,"start":i,"pages":0,"products":0})
        sections[-1]["pages"]+=1
        sections[-1]["products"]+=len(group)
    return pages,sections


def candidates(group,brief,props,side,no,budget,memory):
    native=minimum_height(group)
    try:
        balanced=book.choose(group,brief,props,side,19+no*231,budget,141.5,tuple(memory[-8:]),native)
    except ValueError:
        balanced=[]
    for dense in dense_layout.candidates(group,141.5,native,side=="right")[:3]:
        preview,info=staging.stage(dense,group,brief,props,side,92)
        balanced.append((dense,critic.estimate(preview,dense,info,tuple(memory[-8:]))))
    if not balanced:
        raise ValueError(f"Page {no}: no safe visual layout at native resolution")
    return sorted(balanced,key=lambda entry:entry[1]["rank"],reverse=True)


def review_spread(rgb,page_numbers,path):
    with fitz.open(rgb) as source,fitz.open() as out:
        sheet=out.new_page(width=340*MM,height=240*MM)
        for i,page_number in enumerate(page_numbers):
            x=170*MM if page_number%2==0 else 0
            clip=fitz.Rect(3*MM,3*MM,173*MM,243*MM)
            sheet.show_pdf_page(fitz.Rect(x,0,x+170*MM,240*MM),source,i,clip=clip)
        out.save(path,garbage=4,deflate=True)


def publish(paths,message):
    relative=[str(p.relative_to(REPO)) for p in paths]
    subprocess.run(["git","-C",str(REPO),"add","--",*relative],check=True)
    result=subprocess.run(["git","-C",str(REPO),"diff","--cached","--quiet"])
    if result.returncode==1:
        subprocess.run(["git","-C",str(REPO),"-c","commit.gpgsign=false","commit","-m",message],check=True)
    subprocess.run(["git","-C",str(REPO),"-c","credential.helper=","-c",
                    "credential.helper=!gh auth git-credential","push","--porcelain",
                    "origin",f"HEAD:refs/heads/{BRANCH}"],check=True,
                   env={**os.environ,"GIT_TERMINAL_PROMPT":"0"})


def report_progress(sequence,record_dir):
    records={}
    for file in record_dir.glob("spread_*.json"):
        data=json.loads(file.read_text())
        for part in data["layout"]:
            records[part["page"]]=data["structural_preflight"]
    target=HERE/"production_progress.json"
    write_json(target,{"opening_status":"rendered, visually inspected, CMYK structurally screened",
                      "print_release":"requires complete edition and printer approval",
                      "product_pages_planned":len(sequence),"product_pages_screened":len(records),
                      "pages":[{**x,"status":records.get(x["page"],"pending")} for x in sequence]})
    return target


def run(manifest,work,chromium,budget,should_publish,limit,refresh=()):
    spec,items=read_edition(manifest)
    current=HERE/"source/assortment_page_plan.json"
    existing=HERE/"validation/production"
    done_ids={page["page"] for result in existing.glob("spread_*.json")
              for page in json.loads(result.read_text())["layout"]}
    restore=[row for row in json.loads(current.read_text())["pages"] if row["page"] in done_ids] if current.exists() else []
    pages,sections=plan_pages(items,restore)
    sequence=[{"page":i+4,"brand":group[0]["brand"],"items":[p["id"] for p in group]} for i,group in enumerate(pages)]
    plan=HERE/"source/assortment_page_plan.json"
    write_json(plan,{"pages":sequence,"sections":sections,"rtl_first_spread":[2,3],
                     "product_pages_start":4,"last_page":len(pages)+4})
    props=assets.asset_library(Path(spec["props"]))
    work.mkdir(parents=True,exist_ok=True)
    drawings=work/"plates"
    drawings.mkdir(exist_ok=True)
    spreads=HERE/"proofs"/"spreads"
    spreads.mkdir(exist_ok=True)
    record_dir=HERE/"validation"/"production"
    record_dir.mkdir(exist_ok=True)
    logos={k:cache_image(KIT/"assets"/f"ak_{k}_br.png",drawings,False) for k in ("fa","en","mark")}
    memory=[]
    for start in range(0,len(pages),2):
        chunk=pages[start:start+2]
        nums=[start+4+i for i in range(len(chunk))]
        block=f"{nums[0]:03d}-{nums[-1]:03d}"
        checkpoint=record_dir/f"spread_{block}.json"
        if limit is not None and start//2>=limit:
            break
        if refresh and set(nums).isdisjoint(refresh):
            if checkpoint.is_file():
                memory.extend(r["strategy"] for r in json.loads(checkpoint.read_text())["layout"])
            continue
        rgb=work/f"spread_{block}_RGB.pdf"
        cmyk=work/f"spread_{block}_CMYK.pdf"
        tag=assets.cache_id([[p["digest"] for p in group] for group in chunk]+[sequence[start:start+2],budget])
        if checkpoint.is_file() and rgb.is_file() and cmyk.is_file():
            observed=json.loads(checkpoint.read_text())
            if observed.get("key")==tag and observed["rgb_sha256"]==inventory.hash_file(rgb):
                memory.extend(r["strategy"] for r in observed["layout"])
                continue
        markup=[]
        records=[]
        results=[]
        for group,no in zip(chunk,nums):
            brief=direction.plan(group)
            side="right" if no%2==0 else "left"
            ranked=candidates(group,brief,props,side,no,budget,memory)
            results.append((group,no,side,brief,ranked))
        if len(results)==2:
            def pairing(a,b):
                return (a[1]["rank"]+b[1]["rank"]-9*(a[0].strategy==b[0].strategy)
                        -10*abs(a[1]["image_metrics"]["saliency_center"][1]-b[1]["image_metrics"]["saliency_center"][1]))
            selected=max(((a,b) for a in results[0][-1][:5] for b in results[1][-1][:5]),key=lambda duo:pairing(*duo))
        else:
            selected=(results[0][-1][0],)
        for (group,no,side,brief,ranked),(design,crit) in zip(results,selected):
            plate,metrics=staging.stage(design,group,brief,props,side,ppi=312)
            scene=drawings/f"page_{no:03d}.png"
            plate.save(scene,icc_profile=SRGB.tobytes())
            markup.append(press_page(group,no,scene,design,logos))
            records.append({"page":no,"brand":group[0]["brand"],"strategy":design.strategy,"render_score":crit,
                            "families":list(dict.fromkeys(p["family"] for p in group)),"artwork":metrics,
                            "candidates":len(ranked),"asset_ids":[s.id for s in design.slots]})
            memory.append(design.strategy)
        with tempfile.TemporaryDirectory() as temp:
            temp=Path(temp)
            what=temp/"edition.html"
            what.write_text('<!doctype html><html lang="fa"><meta charset="utf-8"><style>'+
                            get_fonts({},HERE)+CSS+'</style><body>'+"".join(markup)+"</body></html>",encoding="utf-8")
            render_proof(what,rgb,chromium)
        with fitz.open(rgb) as opened:
            if len(opened)!=len(nums):
                raise ValueError("Product PDF pagination different from plan")
            for page,r in zip(opened,records):
                omitted=[id for id in r["asset_ids"] if id not in page.get_text()]
                if omitted:
                    raise ValueError(f"PDF text omitted {omitted}")
                fm=page.get_pixmap(dpi=95,alpha=False)
                image=Image.frombytes("RGB",(fm.width,fm.height),fm.samples)
                r["exported_page_metrics"]=critic.image_metrics(image)
        process(rgb,cmyk,"AKHAVAN product assortment")
        lint=inspect(cmyk,binding=6,first_left=False)
        if lint["errors"]:
            raise ValueError(f"Spread {block} failed: {lint['errors']}")
        produced=[]
        for i,no in enumerate(nums):
            file=HERE/"pages"/f"{no:03d}_assortment_CMYK.pdf"
            with pikepdf.open(cmyk) as single:
                for j in reversed(range(len(single.pages))):
                    if j!=i:
                        del single.pages[j]
                single.save(file)
            produced.append(file)
        review=spreads/f"spread_{block}_RGB.pdf"
        review_spread(rgb,nums,review)
        produced.append(review)
        write_json(checkpoint,{"key":tag,"spread":block,"rgb_sha256":inventory.hash_file(rgb),
                   "cmyk_sha256":inventory.hash_file(cmyk),"layout":records,"structural_preflight":lint["status"],
                   "verified_products":sum(len(r["asset_ids"]) for r in records)})
        progress=report_progress(sequence,record_dir)
        print("Completed spread",block,"with",sum(len(p) for p in chunk),"product records",flush=True)
        if should_publish:
            publish([*produced,checkpoint,plan,progress,Path(__file__),HERE/"source/archive_reconciliation.json",
                     HERE/"validation/archive_intake_summary.json",HERE/"source/record_classification.py",
                     HERE/"reconcile.py",HERE/"dense_layout.py"],f"Deliver Akhavan commercial spread {block}")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("work",type=Path)
    p.add_argument("--chromium")
    p.add_argument("--budget",type=int,default=6)
    p.add_argument("--publish",action="store_true")
    p.add_argument("--limit",type=int)
    p.add_argument("--refresh",nargs="+",type=int,default=[])
    a=p.parse_args()
    run(a.manifest.resolve(),a.work.resolve(),a.chromium,a.budget,a.publish,a.limit,a.refresh)
