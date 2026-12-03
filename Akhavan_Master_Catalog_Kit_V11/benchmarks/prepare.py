"""Reconcile the selected Aksha evidence and stage source-bound proof candidates."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from catalog.edition import write_json
from catalog import inventory
from advanced.color_management import srgb
from editorial.assets import white_matte
from editorial.intelligence import resolve_archive_asset

HERE=Path(__file__).resolve().parent
BRANDS={"Delpazir":"Delpazir","Chavil":"Chavil","Black Royal":"Black_Royal","Miscaf":"Miscaf"}


def prepare(root,output,selection):
    output.mkdir(parents=True,exist_ok=True)
    metadata=json.loads((root/"products.json").read_text(encoding="utf-8-sig"))
    located={r["product_id"]:r for r in metadata["products"]}
    products,families,report=[],{},[]
    groups=json.loads(selection.read_text(encoding="utf-8"))["sections"]
    for brand in groups:
        for family in brand["families"]:
            families[family["family"]]={"title_fa":family["fa"],"brand_fa":brand["brand_fa"]}
            for sku,en,fa,type_,weight,volume,ingredients in family["rows"]:
                archive_row=located[sku]
                original=resolve_archive_asset(root,archive_row["final_asset_path"]).resolve()
                candidate=output/"mattes"/f"{sku}.png"
                crop=white_matte(original,candidate,single_opaque_pouch=family.get("category")=="legume")
                file=candidate if crop else original
                source_sha=inventory.hash_file(original)
                item={"id":sku,"supplier":brand["supplier"],"brand":brand["brand"],
                      "family":family["family"],"product_type":type_,"category":family["category"],
                      "name_en":en,"name_fa":fa,"weight":weight,"volume":volume,"ingredients":ingredients,
                      "ingredient_evidence":"Named food visible in product identity or stated in supplied photograph filename" if ingredients else None,
                      "material":family.get("material"),"source":str(original),"image":str(file),
                      "source_sha256":source_sha,"approved_sha256":inventory.hash_file(file),
                      "classification_evidence":"Media label and filename examined in benchmark selection",
                      "reviewer":"V11 benchmark identification and candidate assembly; commercial approval pending"}
                if crop:
                    item["label_box"]=crop["label_box"]
                    item["candidate_crop"]=crop["candidate_crop"]
                if sku in {"KAD-0230","KAD-0235"}:
                    item["pack_count"]=50 if sku=="KAD-0230" else 20
                if sku.startswith("KAD-02") and family["category"]=="energy":
                    item["material"]="printed aluminum" if type_=="energy-cans" else "plastic bottle"
                report.append({"id":sku,"archive_path":str(original.relative_to(root)),"sha256":source_sha,
                               "filename":archive_row["original_filename"],"asset_pathway":crop["method"] if crop else "intact original"})
                products.append(item)
    settings={"title":"Akhavan / V11 product studies","relationship":"ltr","proof_only":True,
              "budgets":{s["brand"]:{"exact":2,"capacity":6} for s in groups},
              "families":families,"products":products,"props":str(HERE/"props/library.json")}
    write_json(output/"benchmark.json",settings)
    write_json(output/"source_reconciliation.json",report)
    for brand,suffix in BRANDS.items():
        write_json(output/f"{suffix}.json",{**settings,"products":[p for p in products if p["brand"]==brand]})
    sheet=Image.new("RGB",(1500,((len(products)+5)//6)*226),"#efede8")
    draw=ImageDraw.Draw(sheet)
    font=ImageFont.truetype(HERE.parent/"fonts/reference/Vazirmatn-UI-Medium.ttf",14)
    for n,item in enumerate(products):
        x,y=n%6*250,n//6*226
        for j,k in enumerate(("source","image")):
            im=srgb(inventory.exif_image(Path(item[k])))
            if j:
                im=im.crop(im.getchannel("A").getbbox())
            thumbnail=ImageOps.contain(im,(120,194))
            patch=Image.new("RGBA",thumbnail.size,"white" if not j else "#ead9c3")
            patch.alpha_composite(thumbnail)
            sheet.paste(patch.convert("RGB"),(x+j*121+(120-thumbnail.width)//2,y+5))
        draw.text((x+4,y+202),item["id"]+"  "+item["name_en"],font=font,fill="#251b16")
    sheet.save(output/"source_vs_matte.jpg",quality=92)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive_directory",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    prepare(a.archive_directory.resolve(),a.output.resolve(),HERE/"selection.json")
