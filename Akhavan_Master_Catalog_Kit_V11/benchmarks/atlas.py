"""Render strategy examples from the unchanged Delpazir selection and inspected source mattes."""
import argparse
from pathlib import Path

import fitz
from PIL import Image,ImageOps

from catalog.edition import ROOT,write_json
from catalog import inventory
from editorial import assets,critic,direction,intelligence,solver,staging
from editorial.strategies import STRATEGIES


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("output",type=Path)
    a=parser.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    spec=inventory.read(a.manifest)
    items,report=intelligence.products(spec,a.manifest.parent)
    for item,record in zip(items,report["assets"]):
        item.update(digest=record["asset_sha256"],asset_source_digest=record["source_sha256"])
    reference=[p for p in items if p["family"]=="Canned pantry"]
    alternates=[p for p in items if p["family"]=="Dried legumes"]
    props=assets.asset_library(Path(spec["props"]))
    doc=fitz.open()
    font=ROOT/"fonts/reference/Vazirmatn-UI-Medium.ttf"
    logs=[]
    page=None
    for i,grammar in enumerate(STRATEGIES):
        if i%6==0:
            page=doc.new_page(width=920,height=720)
            page.insert_text((30,33),"Composition strategy atlas",fontsize=19, fontname="hebo")
            page.insert_text((30,51),"Real Aksha photographs • candidate layouts • for review",fontsize=10,color=(.25,.25,.25))
        x,y=30+(i%3)*298,66+((i%6)//3)*315
        proposal=group=brief=None
        counts=range(min(5,grammar.maximum),grammar.minimum-1,-1)
        for n in counts:
            for assortment in (reference,alternates):
                if len(assortment)<n:
                    continue
                chosen=assortment[:n]
                plan=direction.plan(chosen)
                for k in range(13):
                    proposal=solver.candidate(chosen,grammar,plan,70+i*11+k*71,min_mm=20)
                    if proposal:
                        group,brief=chosen,plan
                        break
                if proposal:
                    break
            if proposal:
                break
        title=grammar.name.replace("-"," ").capitalize()
        page.insert_text((x,y+16),title,fontsize=12,fontname="hebo")
        if proposal:
            image,evidence=staging.stage(proposal,group,brief,props,"left",108,True,font)
            filename=a.output/f"{i+1:02d}-{grammar.name}.jpg"
            image.save(filename,quality=91,subsampling=0)
            target=fitz.Rect(x,y+25,x+268,y+265)
            page.insert_image(target,filename=filename,keep_proportion=True)
            result=critic.estimate(image,proposal,evidence,())
            logs.append({"name":grammar.name,"image":filename.name,
                         "items":[s.id for s in proposal.slots],"rank":result["rank"],"field":grammar.field})
        else:
            page.insert_text((x,y+50),"No safe composition for this assortment",fontsize=10)
            logs.append({"name":grammar.name,"status":"no safe placement"})
    doc.save(a.output/"Composition_Strategy_Atlas.pdf",garbage=4,deflate=True)
    write_json(a.output/"strategy_evidence.json",logs)
    print(f"{sum('image' in row for row in logs)} of {len(logs)} atlas strategies rendered")


if __name__=="__main__":
    main()
