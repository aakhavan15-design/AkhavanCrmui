"""Supplier workbook intake. File paths are relative to the workbook or JSON."""
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook
from PIL import Image, ImageOps, ImageStat

COLUMNS = ("id", "supplier", "family", "product_type", "category", "subcategory", "name_en",
           "name_fa", "flavor", "weight", "volume", "pack_count", "image", "height_mm",
           "width_mm", "depth_mm", "priority", "supplier_logo", "model", "model_sha256",
           "source", "source_sha256", "approved_sha256", "reviewer", "label_box", "candidate_crop")
REQUIRED = ("id", "supplier", "family", "product_type", "category", "image", "name_en")


def hash_file(path):
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def read(path):
    if path.suffix.lower() == ".xlsx":
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            rows = iter(wb["Inventory"].values)
            headers = next(rows)
            names = [str(h).strip() for h in headers if h is not None]
            if len(names) != len(set(names)):
                raise ValueError("Duplicate workbook headers")
            items = [{str(k).strip(): v for k,v in zip(headers,row) if k is not None and v is not None}
                     for row in rows if any(v is not None for v in row)]
            result = {"products": items}
        finally:
            wb.close()
        sidecar = path.with_suffix(".json")
        if sidecar.exists():
            settings = json.loads(sidecar.read_text(encoding="utf-8-sig"))
            if "products" in settings:
                raise ValueError("The Excel configuration JSON must omit products")
            result.update(settings)
    else:
        result = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(result, list):
            result = {"products": result}
    return result


def file_at(root, value):
    path = (root / str(value)).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    return path


def exif_image(path):
    with Image.open(path) as original:
        return ImageOps.exif_transpose(original)


def protected_pixels(source, asset, box, crop):
    """Check registered label pixels at native resolution, including alpha and ICC."""
    try:
        box = tuple(map(int, box.split(","))) if isinstance(box, str) else tuple(box)
        crop = tuple(map(int, crop.split(","))) if isinstance(crop, str) else tuple(crop)
        x0,y0,x1,y1 = box
        l,t,r,b = crop
        if not (0 <= l <= x0 < x1 <= r <= source.width and
                0 <= t <= y0 < y1 <= b <= source.height and asset.size == (r-l,b-t)):
            return False
    except (ValueError, TypeError):
        return False
    if source.info.get("icc_profile") != asset.info.get("icc_profile"):
        return False
    return (source.convert("RGBA").crop(box).tobytes() ==
            asset.convert("RGBA").crop((x0-l,y0-t,x1-l,y1-t)).tobytes())


def validate(spec, root):
    errors, warnings, records, accepted = [], [], [], []
    items = spec.get("products", [])
    if not isinstance(items, list) or not items:
        return [], {"errors": ["Inventory needs at least one product"], "warnings": [], "assets": []}
    if not all(isinstance(item,dict) for item in items):
        return [], {"errors": ["Each inventory row must be an object"], "warnings": [], "assets": []}
    duplic = Counter(str(it.get("id", "")).strip() for it in items)
    fingerprints = {}
    for number, item in enumerate(items, 1):
        p = {k: (v.strip() if isinstance(v, str) else v) for k,v in item.items()}
        sku = str(p.get("id", "")).strip()
        choice = f"Row {number} ({sku or 'no SKU'})"
        try:
            missing = [k for k in REQUIRED if not str(p.get(k) or "").strip()]
            if missing:
                raise ValueError(f"missing fields {', '.join(missing)}")
            if duplic[sku] > 1:
                raise ValueError("duplicate SKU ID")
            if type(p["id"]) is not str:
                raise ValueError("store SKU IDs as text to preserve leading zeroes")
            for k in ("height_mm","width_mm","depth_mm", "priority", "pack_count"):
                if p.get(k) not in ("", None):
                    p[k] = float(p[k])
                    if not math.isfinite(p[k]) or p[k] <= 0 or (k == "pack_count" and not p[k].is_integer()):
                        raise ValueError(f"invalid {k}")
            asset = file_at(root, p["image"])
            digest = hash_file(asset)
            if digest in fingerprints:
                warnings.append(f"{choice}: identical image bytes to {fingerprints[digest]}")
            fingerprints[digest] = sku
            im = exif_image(asset)
            alpha = im.convert("RGBA").getchannel("A")
            box = alpha.getbbox()
            if box is None:
                raise ValueError("empty alpha")
            source = file_at(root,p.get("source") or p["image"])
            source_hash = hash_file(source)
            if p.get("source_sha256") and p["source_sha256"] != source_hash:
                raise ValueError("source hash mismatch")
            if p.get("approved_sha256") and p["approved_sha256"] != digest:
                raise ValueError("approved image hash mismatch")
            if source_hash != digest:
                if not protected_pixels(exif_image(source), im, p.get("label_box"), p.get("candidate_crop")):
                    raise ValueError("registered label pixels changed, or label box and crop are missing")
            approved = bool(p.get("reviewer") and p.get("source_sha256") and p.get("approved_sha256"))
            if not approved:
                warnings.append(f"{choice}: pending source and candidate approval")
            if p.get("model"):
                model = file_at(root, p["model"])
                if model.suffix.lower() != ".glb" or hash_file(model) != p.get("model_sha256"):
                    raise ValueError("approved GLB requires matching model_sha256")
            if p.get("supplier_logo"):
                logo = file_at(root,p["supplier_logo"])
                with Image.open(logo) as artwork:
                    artwork.verify()
            else:
                warnings.append(f"{choice}: supplier logo not provided")
            if not p.get("name_fa"):
                warnings.append(f"{choice}: Persian display name not provided")
            width,height = box[2]-box[0],box[3]-box[1]
            probe = im.crop(box).convert("L")
            probe.thumbnail((512,512))
            contrast = round(ImageStat.Stat(probe).stddev[0],2)
            if contrast < 8:
                warnings.append(f"{choice}: low tonal separation; inspect the photo")
            if height * 25.4 / 307 < 22:
                warnings.append(f"{choice}: insufficient native resolution for the minimum catalog placement")
            record = {"id": sku, "contrast_luma_stddev": contrast, "source_sha256": source_hash, "asset_sha256": digest,
                      "pixel_size": [width,height], "alpha": alpha.getextrema() != (255,255),
                      "icc_embedded": bool(im.info.get("icc_profile")), "approved": approved,
                      "max_print_mm_300ppi": [round(v*25.4/300,2) for v in (width,height)]}
            records.append(record)
            p.update(id=sku, asset=asset, source_file=source, source_size=(width,height), verified=approved)
            accepted.append(p)
        except (ValueError, OSError, TypeError) as exc:
            errors.append(f"{choice}: {exc}")
    return accepted, {"errors": errors, "warnings": warnings, "assets": records}
