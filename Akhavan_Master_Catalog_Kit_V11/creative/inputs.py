"""Read reviewed inventory and provenance-tagged artwork."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator
from PIL import Image, ImageCms

from catalog import inventory
from editorial import intelligence

SCHEMAS=Path(__file__).with_name("schemas")


def read(path, schema):
    path=Path(path).resolve()
    data=json.loads(path.read_text(encoding="utf-8-sig"))
    definition=json.loads((SCHEMAS/f"{schema}.schema.json").read_text(encoding="utf-8"))
    errors=sorted(Draft202012Validator(definition).iter_errors(data),key=lambda e:str(e.json_path))
    if errors:
        raise ValueError(f"{path.name}: " + "; ".join(f"{e.json_path}: {e.message}" for e in errors))
    return data


def product_inventory(path):
    path=Path(path).resolve()
    rows,report=intelligence.products(inventory.read(path),path.parent)
    for row,entry in zip(rows,report["assets"]):
        row["digest"]=entry["asset_sha256"]
        row["source_sha256"]=entry["source_sha256"]
        for key in ("base_approved_image","contact_mask"):
            if key in row:
                file=inventory.file_at(path.parent,row[key])
                digest_key="base_approved_sha256" if key=="base_approved_image" else "contact_mask_sha256"
                if inventory.hash_file(file)!=row.get(digest_key):
                    raise ValueError(f"{row['id']}: pre-refinement stock or alpha mask differs")
                row[key]=file
    return {p["id"]:p for p in rows}


def library(path):
    path=Path(path).resolve()
    entries=read(path,"library")
    result={}
    for entry in entries["assets"]:
        label=entry["id"]
        if label in result:
            raise ValueError(f"Duplicate artwork ID: {label}")
        file=inventory.file_at(path.parent,entry["image"])
        if inventory.hash_file(file)!=entry["sha256"]:
            raise ValueError(f"{label}: artwork hash mismatch")
        with Image.open(file) as im:
            im.verify()
        with Image.open(file) as im:
            profile=im.info.get("icc_profile")
            if profile:
                import io
                profile=ImageCms.getProfileDescription(io.BytesIO(profile)).strip()
            result[label]={**entry,"path":file,"pixels":im.size,"source_profile":profile}
    return result
