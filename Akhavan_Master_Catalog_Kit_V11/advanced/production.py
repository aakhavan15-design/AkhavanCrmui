"""Integrated reviewed-photo production. No generative modification of products.
Uses advanced asset_engine for segmentation and improved hybrid + shadows.
"""
from __future__ import annotations
import argparse

import cv2
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image, ImageDraw, ImageFont, ImageCms, features
from advanced.layout import allocate, positions
from advanced.hybrid import run
from advanced.asset_engine import grabcut_segment, validate_asset
from advanced.neural_matting import advanced_matting


def digest(p: Path | str) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def segment(source, output, rect=None, preserve_glass=True):
    """Prefer advanced classical matting; falls back to GrabCut."""
    try:
        return advanced_matting(Path(source), Path(output), rect=rect, preserve_glass=preserve_glass)
    except cv2.error as exc:
        result = grabcut_segment(Path(source), Path(output), rect=rect)
        result["fallback_reason"] = str(exc)
        return result


def produce(manifest: str | Path, out: str | Path) -> List[Dict]:
    manifest = Path(manifest)
    root = manifest.parent
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    spec = json.loads(manifest.read_text())
    items = spec["products"]
    pages = allocate(items, spec.get("capacity", 6))
    reports = []
    try:
        font = ImageFont.truetype(spec["font"], 42)
        small = ImageFont.truetype(spec["font"], 32)
    except (OSError, KeyError) as exc:
        raise ValueError("Supply an installed approved font in manifest") from exc

    if any(not p["skus"] for p in pages):
        raise ValueError("Supply reviewed editorial content or revise grouping before rendering")
    for i, page in enumerate(pages, 1):
        W, H = 2079, 2906  # ~170x240 mm @ 300 ppi + bleed margin
        canvas = Image.new("RGB", (W, H), "white")
        d = ImageDraw.Draw(canvas)
        d.text((W // 2, 180), page["family"], font=font, fill="black", anchor="mm")
        products = page["skus"]
        if not products:
            raise ValueError("Editorial page requires reviewed content; cannot export empty page")
        ratios = []
        for p in products:
            path = root / p["image"]
            im = Image.open(path)
            box = im.convert("RGBA").getchannel("A").getbbox()
            if not box:
                raise ValueError(f"No alpha bbox for {p['id']}")
            ratios.append((box[2] - box[0]) / max(1, box[3] - box[1]))
        coords = positions(ratios, width=144, height=165, gap=5)
        layers = []
        for p, (x, y, w, h) in zip(products, coords):
            layers.append(
                dict(
                    id=p["id"],
                    image=p["image"],
                    approved_sha256=p["approved_sha256"],
                    height=round(h * 11.81),
                    x=round((16 + x) * 11.81),
                    baseline=round((36 + y + h) * 11.81),
                )
            )
        scene, records = run(
            {"canvas": [W, H], "products": layers, "direction": [0.12, 0.04]}, root
        )
        # paste scene leaving header/footer
        canvas.paste(scene.crop((0, 300, W, H - 150)), (0, 300))
        d = ImageDraw.Draw(canvas)
        for p, r in zip(products, records):
            x0, y0, x1, y1 = r["box"]
            label = p.get("name", p["id"])
            d.text(((x0 + x1) // 2, y1 + 38), label, font=small, fill="black", anchor="mt")
            r["effective_ppi"] = round(
                r["source_pixels"][1] / max(1e-3, (y1 - y0) / 300), 1
            )
            if r["effective_ppi"] < 300:
                r["resolution_review"] = True
            if d.textlength(label, font=small) > x1 - x0 + 35:
                r["label_review"] = True
        d.text((W // 2, H - 160), str(i), font=small, fill="black", anchor="mm")
        canvas.save(out / f"page_{i:02}.png", dpi=(300, 300), icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
        reports.append({"page": i, "products": records, "family": page["family"]})
    (out / "review.json").write_text(
        json.dumps({"status": "VISUAL_REVIEW_REQUIRED", "pages": reports}, indent=2, ensure_ascii=False)
    )
    return reports


def main():
    p = argparse.ArgumentParser()
    p.add_argument("manifest")
    p.add_argument("output")
    a = p.parse_args()
    produce(a.manifest, a.output)


if __name__ == "__main__":
    main()
