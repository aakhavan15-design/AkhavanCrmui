"""Reconcile the approved archive while retaining V11 edits and exact source hashes."""
import argparse
import json
import sys
from pathlib import Path
from collections import Counter

HERE=Path(__file__).resolve().parent
KIT=HERE.parent/"Akhavan_Master_Catalog_Kit_V11"
sys.path.insert(0,str(KIT))

from PIL import Image
from catalog import inventory
from catalog.edition import write_json
from editorial.assets import white_matte
from editorial.intelligence import resolve_archive_asset
from source.record_classification import EXCLUDED,FAMILIES,BRANDS,classify


def production(root,compiled,previous):
    compiled.mkdir(parents=True,exist_ok=True)
    metadata=json.loads((root/"products.json").read_text(encoding="utf-8-sig"))
    old={x["id"]:x for x in inventory.read(previous)["products"]} if previous else {}
    records=[]
    items=[]
    for row in metadata["products"]:
        code=row["product_id"]
        original=resolve_archive_asset(root,row["final_asset_path"]).resolve()
        source_hash=inventory.hash_file(original)
        record={"archive_id":code,"source_file":str(original.relative_to(root)),"sha256":source_hash}
        if code in EXCLUDED:
            state,link,reason=EXCLUDED[code]
            records.append({**record,"disposition":state,"canonical_id":link,"evidence":reason})
            continue
        p=classify(code,row)
        selected=original
        method="unchanged original"
        if code in old and old[code]["source_sha256"]==source_hash and Path(old[code]["image"]).is_file():
            former=old[code]
            selected=Path(former["image"])
            for name in ("label_box","candidate_crop"):
                if former.get(name):
                    p[name]=former[name]
            method="V11 reviewed asset retained"
        else:
            path=compiled/"mattes"/f"{code}.png"
            if p["brand"]!="ISTAK":
                # Supplier-created fruit staging stays intact. Only trim connected studio whites.
                info=white_matte(original,path,single_opaque_pouch=p["brand"]=="Chavil" and p["family"]=="01-beans")
                if info:
                    selected=path
                    p.update(label_box=info["label_box"],candidate_crop=info["candidate_crop"])
                    method=info["method"]
        p.update(image=str(selected),source=str(original),source_sha256=source_hash,approved_sha256=inventory.hash_file(selected),
                 reviewer="Aksha source assortment approved in production response; asset staged from original")
        records.append({**record,"disposition":"product","canonical_id":code,"brand":p["brand"],"supplier":p["supplier"],
                        "family":p["family"],"caption_fa":p["name_fa"],"format_fa":p["format_fa"],
                        "flavor":p["flavor"],"weight":p["weight"],"volume":p["volume"],
                        "identity_review":p["identity_review"],"asset_pathway":method,
                        "placed_asset_sha256":p["approved_sha256"]})
        items.append(p)
    by_id={r["archive_id"]:r for r in records}
    for r in records:
        if r["disposition"]=="same_bytes":
            assert r["sha256"]==by_id[r["canonical_id"]]["sha256"],r["archive_id"]
    result,report=inventory.validate({"products":items},compiled)
    if report["errors"]:
        raise ValueError(report["errors"])
    for p,r in zip(items,report["assets"]):
        p["native_pixels"]=r["pixel_size"]
    write_json(compiled/"manifest.json",{"products":items,"relationship":"rtl","binding_extra_mm":6,
               "families":FAMILIES,"brand_fa":BRANDS,"props":str(KIT/"benchmarks/props/library.json")})
    write_json(HERE/"source/archive_reconciliation.json",records)
    write_json(HERE/"validation/archive_intake_summary.json",{
        "records":len(records),"dispositions":dict(Counter(r["disposition"] for r in records)),
        "products_by_brand":dict(Counter(p["brand"] for p in items)),
        "classification_review":sum(bool(p["identity_review"]) for p in items),
        "dimensions":"No approved measured physical dimensions supplied; output keeps source aspect ratios",
        "source_archive_sha256":"b29bf85e59c515bca967c40044ee801c8b340079e6997dfb62d51b43d593a7c3",
    })
    print(len(records),"records,",len(items),"product entries staged")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive_directory",type=Path)
    p.add_argument("work",type=Path)
    p.add_argument("--v11-manifest",type=Path)
    a=p.parse_args()
    production(a.archive_directory.resolve(),a.work.resolve(),a.v11_manifest.resolve() if a.v11_manifest else None)
