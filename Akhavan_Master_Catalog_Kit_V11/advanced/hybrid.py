"""Approved photo layers over an approved studio plate. No generative product edits.
Uses improved multi-scale shadows. Depth-sorted. Strict authenticity gates.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from PIL import Image, ImageCms
from advanced.shadows import full_shadow_stack
from advanced.color_management import srgb
from catalog.inventory import exif_image, hash_file


def run(spec: Dict[str, Any], root: Path) -> Tuple[Image.Image, List[Dict]]:
    W, H = spec["canvas"]
    if spec.get("plate"):
        plate_path = root / spec["plate"]
        if hash_file(plate_path) != spec.get("plate_sha256"):
            raise ValueError("Approved studio plate hash required")
        plate = srgb(exif_image(plate_path))
        if plate.size != (W, H):
            raise ValueError("Plate must match canvas")
    else:
        plate = Image.new("RGBA", (W, H), "white")

    layers: List[Tuple[Image.Image, int, int]] = []
    report: List[Dict] = []
    seen = set()
    direction = tuple(spec.get("direction", [0.22, 0.18]))

    for p in spec["products"]:
        if p["id"] in seen:
            raise ValueError("Duplicate SKU")
        seen.add(p["id"])
        path = root / p["image"]
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != p["approved_sha256"]:
            raise ValueError("Unapproved asset " + p["id"])
        im = srgb(exif_image(path))
        a = im.getchannel("A")
        bbox = a.getbbox()
        if not bbox or (a.getextrema() == (255, 255) and not p.get("use_original_photo")):
            raise ValueError("Approved alpha required for " + p["id"])
        im = im.crop(bbox)
        source = im.size
        h = int(p["height"])
        w = round(h * im.width / im.height)
        im = im.resize((w, h), Image.Resampling.LANCZOS)
        x, y = int(p["x"]), int(p["baseline"])
        box = (x, y - h, x + w, y)
        if min(box[:2]) < 0 or box[2] > W or y > H:
            raise ValueError("Clipped SKU " + p["id"])
        for r in report:
            b = r["box"]
            overlap = max(0, min(b[2], box[2]) - max(b[0], box[0])) * max(
                0, min(b[3], box[3]) - max(b[1], box[1])
            )
            if overlap:
                raise ValueError("Overlapping SKU requires separate reviewed composition: " + p["id"])
        report.append(
            dict(
                id=p["id"],
                box=box,
                sha256=digest,
                source_pixels=source,
                upscaled=h > source[1],
            )
        )
        layers.append((im, x, y))

    # Unified multi-product shadow pass
    shadow_layers = [layer for layer, product in zip(layers,spec["products"])
                     if not product.get("use_original_photo")]
    shadow_mask = full_shadow_stack(shadow_layers, (W, H), direction)
    shadow = Image.new("RGBA", (W, H))
    shadow.putalpha(shadow_mask)
    plate = Image.alpha_composite(plate, shadow)

    # Composite products front-to-back
    for im, x, y in sorted(layers, key=lambda l: l[2]):
        plate.alpha_composite(im, (x, y - im.height))

    return plate.convert("RGB"), report


def main():
    p = argparse.ArgumentParser()
    p.add_argument("spec")
    p.add_argument("output")
    a = p.parse_args()
    s = Path(a.spec)
    im, r = run(json.loads(s.read_text(encoding="utf-8")), s.parent)
    im.save(
        a.output,
        dpi=(300, 300),
        icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes(),
    )
    Path(a.output + ".json").write_text(json.dumps(r, indent=2))


if __name__ == "__main__":
    main()
