"""Generate human-readable print evidence and a matched-source V10 comparison."""
import argparse
import json
from pathlib import Path

import fitz


def comparison(older,newer,output):
    result=fitz.open()
    with fitz.open(older) as v10,fitz.open(newer) as v11:
        for i in range(min(len(v10),len(v11))):
            page=result.new_page(width=1020,height=790)
            page.insert_text((32,32),"Chavil legumes / matched-source comparison",fontsize=19,fontname="hebo")
            page.insert_text((32,52),"Both editions use the same eight source-bound Chavil photographs across their two pages.",fontsize=11)
            for x,label,source in ((34,"V10 / single-page planning",v10),(523,"V11 / coordinated spread planning",v11)):
                page.insert_text((x,78),label,fontsize=12,fontname="hebo")
                page.show_pdf_page(fitz.Rect(x,94,x+460,749),source,i)
    result.save(output,garbage=4,deflate=True)
    result.close()


def print_report(output):
    lint=json.loads((output/"print_preflight.json").read_text())["structure"]
    rip=json.loads((output/"rip_check.json").read_text())
    review=json.loads((output/"editorial_review.json").read_text())
    doc=fitz.open()
    page=doc.new_page(width=620,height=790)
    page.insert_text((42,67),"Akhavan / V11 print preflight",fontsize=25,fontname="hebo")
    page.insert_text((42,90),"Real-product press candidate  /  Review and printer approval required",fontsize=11)
    text=[
        "Trim: 170 × 240 mm. Media and bleed: 176 × 246 mm.",
        f'Safe margin: 10 mm plus {review["binding_extra_mm"]:g} mm inside allowance.',
        f'Output intent: {lint["output_intent"]["description"]} / FOGRA39.',
        "Black text: explicit K100. Fonts: three embedded UI weight subsets.",
        f'Structural gate: {lint["status"]}. PDF/X validation: pending.',
        "Per-page results (native product PPI / PDF placement PPI / RIP TAC):",
    ]
    text += [f'{page["number"]:02d}   {page["brand"]:<13}   '
             f'{min(row["ppi"] for row in page["evidence"]["native"]):.1f} / '
             f'{min(parsed["effective_ppi"]):.1f} PPI   /   {press["max_tac"]:.2f} %'
             for page,parsed,press in zip(review["pages"],lint["pages"],rip["pages"])]
    text+=["","The PDF has not been validated against an independent PDF/X specification.",
           "The automated visual ranking is an estimate. No approval score is assigned."]
    for index,line in enumerate(text):
        page.insert_text((42,138+index*27),line,fontsize=11,fontname="helv")
    doc.save(output/"Print_Preflight_Report.pdf",deflate=True)
    doc.close()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--v10",type=Path)
    a=p.parse_args()
    print_report(a.output)
    if a.v10:
        comparison(a.v10,a.output/"Chavil_Legumes_V11_Proof.pdf",a.output/"V10_vs_V11_Visual_Comparison.pdf")
