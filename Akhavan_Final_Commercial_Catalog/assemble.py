"""Assemble the RTL booklet with mobile proofs, press checks and a complete product index."""
import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from collections import Counter

import fitz
import pikepdf
from PIL import Image

HERE=Path(__file__).resolve().parent
KIT=HERE.parent/"Akhavan_Master_Catalog_Kit_V11"
sys.path.insert(0,str(KIT))

from advanced.color_management import estimate_tac, find_fogra39
from catalog import inventory
from catalog.edition import write_json
from preflight import inspect
from build_corporate import decode_qr

MM=72/25.4
PRINT="AKHAVAN_FINAL_CATALOG_PRINT_CMYK.pdf"
REVIEW="AKHAVAN_FINAL_CATALOG_RGB_REVIEW.pdf"
FACING="AKHAVAN_FINAL_CATALOG_FACING_SPREADS.pdf"


def append_parts(sources,out,is_cmyk=False):
    with pikepdf.Pdf.new() as book:
        for path,selection in sources:
            with pikepdf.open(path) as piece:
                if is_cmyk and "/OutputIntents" not in book.Root:
                    source=piece.Root.OutputIntents[0]
                    icc=book.make_stream(source.DestOutputProfile.read_bytes())
                    icc.N=4
                    book.Root.OutputIntents=pikepdf.Array([pikepdf.Dictionary(
                        Type=pikepdf.Name.OutputIntent,S=pikepdf.Name.GTS_PDFX,
                        OutputConditionIdentifier=pikepdf.String("FOGRA39"),
                        OutputCondition=pikepdf.String("ISO Coated v2 300% (ECI)"),
                        RegistryName=pikepdf.String("http://www.color.org"),
                        Info=pikepdf.String("ISO Coated v2 300% (ECI)"),DestOutputProfile=icc)])
                for n in selection:
                    book.pages.append(piece.pages[n])
        book.docinfo["/Title"]="AKHAVAN / Commercial Product Catalogue"
        if is_cmyk:
            book.docinfo["/Trapped"]=pikepdf.Name.False_
        book.save(out,compress_streams=True,object_stream_mode=pikepdf.ObjectStreamMode.generate)


def make_mobile(master,out):
    import io
    placement={}
    with fitz.open(master) as proof:
        for page in proof:
            for image in page.get_image_info(xrefs=True):
                box=fitz.Rect(image["bbox"])
                ref=image["xref"]
                w,h=placement.get(ref,(0,0))
                placement[ref]=(max(w,round(box.width*132/72)),max(h,round(box.height*132/72)))
    with pikepdf.open(master) as pdf:
        for ref, target in placement.items():
            if not ref:
                continue
            image=pdf.get_object(ref,0)
            color=image.get("/ColorSpace")
            icc_rgb=isinstance(color,pikepdf.Array) and color[0]==pikepdf.Name.ICCBased and color[1].get("/N")==3
            if not icc_rgb and color not in (pikepdf.Name.DeviceRGB,pikepdf.Name.DeviceGray):
                continue
            if "/SMask" in image or "/Mask" in image:
                continue
            with pikepdf.PdfImage(image).as_pil_image() as photo:
                if photo.width<=target[0]*1.17 and photo.height<=target[1]*1.17:
                    continue
                resized=photo.convert("RGB")
                resized.thumbnail(target,Image.Resampling.LANCZOS)
                data=io.BytesIO()
                resized.save(data,format="JPEG",quality=88,subsampling=0,optimize=True)
                image.write(data.getvalue(),filter=pikepdf.Name.DCTDecode)
                for key in ("/DecodeParms","/Decode"):
                    if key in image:
                        del image[key]
                image.Width,image.Height=resized.size
                if not icc_rgb:
                    image.ColorSpace=pikepdf.Name.DeviceRGB
                image.BitsPerComponent=8
        pdf.save(out,object_stream_mode=pikepdf.ObjectStreamMode.generate)


def make_facing(rgb,out):
    with fitz.open(rgb) as source,fitz.open() as proof:
        groups=[[0]]+[list(range(i,min(i+2,len(source)-1))) for i in range(1,len(source)-1,2)]+[[len(source)-1]]
        for group in groups:
            cover=len(group)==1 and (group[0]==0 or group[0]==len(source)-1)
            page=proof.new_page(width=(170 if cover else 340)*MM,height=240*MM)
            for position,k in enumerate(group):
                x=(0 if cover else 170*(1-position))*MM
                page.show_pdf_page(fitz.Rect(x,0,x+170*MM,240*MM),source,k,
                                   clip=fitz.Rect(3*MM,3*MM,173*MM,243*MM),keep_proportion=False)
        proof.save(out,deflate=True,garbage=4)


def rip_scan(pdf,page_count,report):
    gs=shutil.which("gs")
    if not gs:
        raise RuntimeError("Ghostscript required for independent ink scan")
    profile=find_fogra39()
    results=[]
    for first in range(1,page_count+1,4):
        last=min(first+3,page_count)
        with tempfile.TemporaryDirectory() as work:
            folder=Path(work)
            cmd=[gs,"-q","-dBATCH","-dNOPAUSE","-dSAFER","-sDEVICE=tiff32nc","-r300",
                 f"-dFirstPage={first}",f"-dLastPage={last}",f"-sOutputICCProfile={profile}",
                 f"-sDefaultCMYKProfile={profile}",f"-sOutputFile={folder/'rip-%03d.tif'}",str(pdf)]
            subprocess.run(cmd,check=True)
            generated=sorted(folder.glob("rip-*.tif"))
            if len(generated)!=last-first+1:
                raise RuntimeError("Ghostscript emitted the wrong page count")
            for number,path in enumerate(generated,first):
                with Image.open(path) as image:
                    stats=estimate_tac(image)
                results.append({"page":number,**stats})
        print("RIP verified through page",last,flush=True)
    data={"ppi":300,"pixels_scanned":sum(p["samples"] for p in results),"pages":results,
          "peak_tac":max(p["max_tac"] for p in results),
          "passed":all(p["status"]=="OK" for p in results)}
    write_json(report,data)
    if not data["passed"]:
        raise ValueError("Independent TAC scan failed")
    return data


def product_index(printed,plan,assets):
    page_for={}
    with fitz.open(printed) as doc:
        for row in plan["pages"]:
            txt=doc[row["page"]-1].get_text()
            for id in row["items"]:
                if id in page_for or id not in txt:
                    raise ValueError(f"{id}: omitted or redundant placement")
                page_for[id]=row["page"]
    with fitz.open(printed) as pdf:
        visible=Counter(code for page in pdf for code in re.findall(
            r"(?<![A-Z0-9])(?:ANT|CHA|DEL|HYP|IST|KAD)-[0-9]{4}(?![A-Z0-9])",page.get_text()))
    expected=Counter({code:1 for code in page_for})
    if visible != expected:
        raise ValueError(f"Catalog ID text coverage: missing {expected-visible}; extra {visible-expected}")
    records=[]
    for item in assets:
        record=dict(item)
        record["page"]=page_for.get(record["canonical_id"])
        if item["disposition"]=="product" and not record["page"]:
            raise ValueError(f"Unplaced product {item['archive_id']}")
        records.append(record)
    with (HERE/"product_to_page_index.csv").open("w",encoding="utf-8-sig",newline="") as file:
        fields=["archive_id","canonical_id","disposition","page","supplier","brand","caption_fa",
                "flavor","weight","volume","format_fa","identity_review","source_file"]
        output=csv.DictWriter(file,fieldnames=fields,extrasaction="ignore",lineterminator="\n")
        output.writeheader()
        output.writerows(records)
    write_json(HERE/"validation"/"final_sku_reconciliation.json",
               {"archive_records":len(records),"product_records_visible_once":len(page_for),
                "review_items":sum(bool(r.get("identity_review")) for r in records),"records":records})
    return page_for


def report_pdf(path,summary,minimum):
    with fitz.open() as doc:
        page=doc.new_page(width=612,height=792)
        page.insert_text((38,57),"AKHAVAN / Offset preflight",fontname="hebo",fontsize=24)
        page.insert_text((38,81),"Commercial catalog press candidate",fontsize=11)
        page.draw_line((38,105),(574,105),color=(.56,.40,.26),width=1)
        rip=summary["independent_rip"]
        lines=[
            f"Pages / documented product entries: {summary['pages']} / {summary['products']}",
            "Trim 170 x 240 mm. Media and bleed 176 x 246 mm.",
            "RTL pagination. Inside clearance 16 mm from trim; safe margin 10 mm.",
            f"Effective stage and logo placement PPI: {minimum:.2f} minimum.",
            f"Native SKU photo placement PPI: {summary['native_product_ppi_min']:.2f} minimum.",
            "FOGRA39 / ISO Coated v2 300% (ECI) ICC output intent.",
            "K100 text and embedded Vazirmatn UI Black, Bold and Medium.",
            f"Structural TAC maximum: {summary['structure']['max_tac']:.2f}%.",
            f"Independent RIP peak: {rip['peak_tac']:.2f}% on {rip['pixels_scanned']:,} pixels." if rip else "Independent RIP pending.",
            "Rendered Instagram QR verified on the corporate spread and back cover.",
            "Printer profile approval, contract proof and independent PDF/X required."
        ]
        for n,line in enumerate(lines):
            page.insert_text((38,141+n*29),line,fontsize=11)
        doc.save(path,garbage=4,deflate=True)


def run(work,only_structure=False):
    work.mkdir(parents=True,exist_ok=True)
    proofs=HERE/"proofs"
    validation=HERE/"validation"
    sources=[]
    plan=json.loads((HERE/"source"/"assortment_page_plan.json").read_text())
    records=[]
    for p in sorted((validation/"production").glob("spread_*.json")):
        evidence=json.loads(p.read_text())
        record=evidence["spread"]
        rgb=work/f"spread_{record}_RGB.pdf"
        cmyk=work/f"spread_{record}_CMYK.pdf"
        if not (rgb.is_file() and cmyk.is_file()) or inventory.hash_file(rgb)!=evidence["rgb_sha256"] or inventory.hash_file(cmyk)!=evidence["cmyk_sha256"]:
            raise ValueError(f"{record}: staging file is missing or changed")
        se=range(len(evidence["layout"]))
        sources.extend([(rgb,cmyk,se)])
        records.extend(evidence["layout"])
    if [r["page"] for r in records]!=[p["page"] for p in plan["pages"]]:
        raise ValueError("Assemble only after all planned pages are validated")
    open_rgb=proofs/"AKHAVAN_OPENING_AND_BACK_RGB.pdf"
    open_cmyk=proofs/"AKHAVAN_OPENING_AND_BACK_CMYK.pdf"
    press=proofs/PRINT
    rgb=work/"complete_master_rgb.pdf"
    append_parts([(open_rgb,[0,1,2]),*[(a,n) for a,b,n in sources],(open_rgb,[3])],rgb)
    append_parts([(open_cmyk,[0,1,2]),*[(b,n) for a,b,n in sources],(open_cmyk,[3])],press,True)
    check=inspect(press,binding=6,first_left=True)
    if check["errors"]:
        raise ValueError(check["errors"])
    check["file"]=press.name
    size=len(check["pages"])
    edges=json.loads((HERE/"source"/"official_corporate_profile.json").read_text())
    scans={3:decode_qr(press,2),size:decode_qr(press,size-1)}
    if any(v!=edges["instagram_url"] for v in scans.values()):
        raise ValueError("Instagram QR failed in final CMYK output")
    input_assets=json.loads((HERE/"source"/"archive_reconciliation.json").read_text())
    count=len(product_index(press,plan,input_assets))
    mobile=proofs/REVIEW
    make_mobile(rgb,mobile)
    make_facing(mobile,proofs/FACING)
    rip=None if only_structure else rip_scan(press,size,validation/"independent_rip_tac.json")
    native=min(p["ppi"] for r in records for p in r["artwork"]["native"])
    result={"scope":"AKHAVAN commercial catalog, offset CMYK candidate",
            "pages":size,"products":count,"native_product_ppi_min":native,
            "qr":scans,"profile":"ISO Coated v2 300% ECI / FOGRA39","structure":check,
            "independent_rip":rip,"pdfx_certification":False,
            "external_approval":"Printer profile approval, contract proof and independent PDF/X required"}
    write_json(validation/"final_print_preflight.json",result)
    report=validation/"FINAL_PRINT_PREFLIGHT_REPORT.md"
    effective=min(v for p in check["pages"] for v in p["effective_ppi"])
    report.write_text(
        f"# Final print preflight\n\n"
        f"- {size} portrait pages in RTL order · {count} product entries.\n"
        f"- Trim 170 × 240 mm · bleed 3 mm · 10 mm safe margin plus 6 mm inner spiral allowance.\n"
        f"- Native product placement minimum {native:.2f} PPI · PDF image placement minimum {effective:.2f} PPI.\n"
        f"- Embedded FOGRA39 ISO Coated v2 300% ECI · explicit K100 text · all three Vazirmatn UI weights.\n"
        f"- Structural peak TAC {check['max_tac']:.2f}%. "
        +(f"Independent 300 PPI scan {rip['peak_tac']:.2f}%, {rip['pixels_scanned']:,} pixels." if rip else "Independent RIP pending.")
        +f"\n- Instagram QR decoded after CMYK conversion on pages 3 and {size}.\n"
        f"- Printer profile approval, contract proof and independent PDF/X verification remain pending.\n",encoding="utf-8")
    pdf_report=validation/"FINAL_PRINT_PREFLIGHT_REPORT.pdf"
    report_pdf(pdf_report,result,effective)
    outputs=[press,mobile,proofs/FACING,HERE/"product_to_page_index.csv",report,pdf_report,validation/"final_print_preflight.json",
             validation/"final_sku_reconciliation.json",
             *sorted(validation.glob("independent_rip_tac.json")),
             *sorted((HERE/"pages").glob("*.pdf")),*sorted((proofs/"spreads").glob("*.pdf"))]
    manifest={"source_archive_sha256":"b29bf85e59c515bca967c40044ee801c8b340079e6997dfb62d51b43d593a7c3",
              "production_assets":[{"path":str(f.relative_to(HERE)),"sha256":inventory.hash_file(f),
                                    "size":f.stat().st_size} for f in outputs],
              "approved_source_records":input_assets}
    write_json(validation/"FINAL_PRODUCTION_ASSET_MANIFEST.json",manifest)
    print(f"{size} pages / {count} reconciled products / checks passed",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    p.add_argument("--only-structure",action="store_true")
    args=p.parse_args()
    run(args.work.resolve(),args.only_structure)
