"""Normalize reviewed product facts and report evidence without promoting guesses."""
import io
import json
import re
import shutil
import subprocess
import unicodedata
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageStat

from advanced.color_management import srgb
from catalog import inventory

UNKNOWN = {"", "unknown", "none", "n/a", "نامشخص"}
MATERIALS = {"beverage", "energy", "coffee", "legume", "spice", "sauce", "canned", "dairy", "detergent", "paperboard"}


def normalize(value):
    return " ".join(unicodedata.normalize("NFC", str(value or "")).split()).strip()


def verified(value):
    value = normalize(value)
    return value if value.casefold() not in UNKNOWN else None


def key(value):
    return normalize(value).casefold()


def resolve_archive_asset(root, relative):
    """Match archive paths with a unique canonical Unicode spelling."""
    trail = Path(relative)
    if trail.is_absolute() or ".." in trail.parts:
        raise ValueError(f"Unsafe archive asset path: {relative}")
    path = root
    for part in trail.parts:
        direct = path / part
        if direct.exists():
            path = direct
            continue
        options = [p for p in path.iterdir() if key(p.name) == key(part)]
        if len(options) != 1:
            raise FileNotFoundError(relative)
        path = options[0]
    if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        raise FileNotFoundError(relative)
    return path


def inspect_archive(root):
    root = Path(root)
    source = json.loads((root / "products.json").read_text(encoding="utf-8-sig"))
    proposals = []
    for row in source["products"]:
        filename = row.get("original_filename")
        try:
            photo = resolve_archive_asset(root, row["final_asset_path"])
        except (OSError, ValueError, KeyError):
            photo = None
        proposals.append({
            "archive_id": row["product_id"], "supplier_record": row.get("supplier"),
            "filename": filename, "archive_brand_hint": row.get("brand"),
            "path": str(photo.relative_to(root)) if photo else None,
            "classification": "needs verification",
        })
    return proposals


def ocr(path, language="eng"):
    binary = shutil.which("tesseract")
    if not binary:
        raise RuntimeError("Install Tesseract and the requested language data")
    image = srgb(inventory.exif_image(path))
    image.thumbnail((1450,1450))
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer,format="PNG")
    command = [binary, "stdin", "stdout", "-l", language, "--psm", "11"]
    result = subprocess.run(command,input=buffer.getvalue(),capture_output=True,timeout=40)
    if result.returncode:
        raise ValueError(result.stderr.decode("utf-8",errors="replace").strip())
    return result.stdout.decode("utf-8").strip()


def vision_evidence(path, command):
    """Run an explicitly configured provider. Its observations never become product facts."""
    result = subprocess.run([*command,str(path)],capture_output=True,check=True,timeout=120)
    data = json.loads(result.stdout)
    if not isinstance(data,dict):
        raise ValueError("Vision provider must return an observations object")
    return data


def measurements(path, shape):
    image = srgb(inventory.exif_image(path))
    image.thumbnail((160,160))
    pixels=np.asarray(image)
    selected=pixels[:,:,:3][(pixels[:,:,3]>224)&(pixels[:,:,:3].min(axis=2)<225)]
    if not selected.size:
        selected=pixels[:,:,:3].reshape(-1,3)
    palette=Image.fromarray(selected.reshape(1,-1,3)).quantize(5)
    histogram=sorted(palette.getcolors() or [],reverse=True)
    colors=[list(palette.getpalette()[i*3:i*3+3]) for _,i in histogram[:3]]
    gray=np.asarray(image.convert("L"))
    edge=float(cv2.Laplacian(gray,cv2.CV_32F).var())
    return {"pixels": list(shape), "palette": colors, "edge_energy": round(edge,2),
            "orientation": "portrait" if shape[1]>shape[0]*1.12 else "landscape" if shape[0]>shape[1]*1.12 else "near-square",
            "contrast": round(ImageStat.Stat(image.convert("L")).stddev[0],2)}


def products(spec, root):
    accepted,report=inventory.validate(spec,root)
    if report["errors"]:
        raise ValueError("; ".join(report["errors"]))
    for p,r in zip(accepted,report["assets"]):
        p["brand"]=verified(p.get("brand"))
        category=key(p.get("category"))
        p["semantic_category"]=category if category in MATERIALS else None
        ingredients=p.get("ingredients") or []
        if isinstance(ingredients,str):
            ingredients=re.split(r"[,،]",ingredients)
        p["ingredients"]=tuple(v for raw in ingredients if (v:=verified(raw)))
        optional=("subtype","flavor","weight","volume","material","package_shape","ingredient_evidence")
        for field in optional:
            p[field]=verified(p.get(field))
        p["intelligence"]=measurements(p["asset"],p["source_size"])
        p["intelligence"]["alpha"]=r["alpha"]
        p["intelligence"]["confidence"]="reviewed" if (
            p["brand"] and p["semantic_category"] and p.get("classification_evidence")) else "needs review"
        p["intelligence"]["authenticity"]="source-bound" if p["verified"] else "needs reviewer"
        if p["intelligence"]["confidence"]!="reviewed":
            report["warnings"].append(f"{p['id']}: brand/category classification requires review")
    return accepted,report


def graph(items):
    nodes,edges={},set()
    families=defaultdict(list)
    variants=defaultdict(list)
    for p in items:
        parts=(("supplier",p["supplier"]),("brand",p.get("brand") or "Unverified brand"),
               ("family",p["family"]),("type",p["product_type"]),("flavor",p.get("flavor")),
               ("size",p.get("weight") or p.get("volume")),("sku",p["id"]))
        trail=()
        parent=None
        for kind,name in parts:
            if not name:
                continue
            trail=(*trail,(kind,key(name)))
            nodes[trail]={"kind":kind,"label":name}
            if parent:
                edges.add((parent,trail))
            parent=trail
        family=(key(p["supplier"]),key(p.get("brand")),key(p["family"]))
        families[family].append(p)
        variants[(*family,key(p["product_type"]))].append(p["id"])
    index={k:i for i,k in enumerate(nodes)}
    return families, {"nodes":[{"id":index[k],**v} for k,v in nodes.items()],
                      "edges":[[index[a],index[b]] for a,b in sorted(edges)],
                      "variant_groups":list(variants.values())}
