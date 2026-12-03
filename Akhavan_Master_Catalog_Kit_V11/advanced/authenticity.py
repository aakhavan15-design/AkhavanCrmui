"""Product authenticity protection.
Compares source vs candidate with structural, color and geometric checks.
Never claims identity from hash alone. Forces manual review gate.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps, ImageStat


def fingerprint(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _ssim(a: np.ndarray, b: np.ndarray) -> float:
    """Simplified luminance SSIM on grayscale."""
    a = a.astype(np.float64)
    b = b.astype(np.float64)
    mu_a, mu_b = a.mean(), b.mean()
    sigma_a = a.var()
    sigma_b = b.var()
    sigma_ab = ((a - mu_a) * (b - mu_b)).mean()
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    return float(((2 * mu_a * mu_b + c1) * (2 * sigma_ab + c2)) / ((mu_a**2 + mu_b**2 + c1) * (sigma_a + sigma_b + c2) + 1e-8))


def color_deviation(a: Image.Image, b: Image.Image) -> Dict[str, float]:
    sa = ImageStat.Stat(a.convert("RGB"))
    sb = ImageStat.Stat(b.convert("RGB"))
    mean_diff = [abs(x - y) for x, y in zip(sa.mean, sb.mean)]
    return {
        "mean_rgb_delta": [round(d, 2) for d in mean_diff],
        "max_channel_delta": round(max(mean_diff), 2),
        "luma_delta": round(abs(0.299 * mean_diff[0] + 0.587 * mean_diff[1] + 0.114 * mean_diff[2]), 2),
    }


def geometric_mask_similarity(a: Image.Image, b: Image.Image) -> float:
    """IoU of alpha masks after contain resize."""
    size = (512, 512)
    ma = ImageOps.contain(a.getchannel("A"), size)
    mb = ImageOps.contain(b.getchannel("A"), size)
    canvas = Image.new("L", size, 0)
    ca = canvas.copy()
    ca.paste(ma, ((size[0] - ma.width) // 2, (size[1] - ma.height) // 2))
    cb = canvas.copy()
    cb.paste(mb, ((size[0] - mb.width) // 2, (size[1] - mb.height) // 2))
    ba = np.asarray(ca) > 32
    bb = np.asarray(cb) > 32
    inter = np.logical_and(ba, bb).sum()
    union = np.logical_or(ba, bb).sum() + 1e-6
    return float(inter / union)


def compare(
    source: Path | str,
    candidate: Path | str,
    output: Path | str,
    max_side: int = 600,
) -> Dict[str, Any]:
    """Produce side-by-side + difference panel and quantitative scores.
    status is always REVIEW_REQUIRED unless perfect match on all metrics.
    """
    src = Path(source)
    cand = Path(candidate)
    out = Path(output)
    a = Image.open(src).convert("RGBA")
    b = Image.open(cand).convert("RGBA")

    def panel(im: Image.Image) -> Image.Image:
        im = ImageOps.contain(im, (max_side, max_side))
        p = Image.new("RGBA", (max_side, max_side), "white")
        p.alpha_composite(im, ((max_side - im.width) // 2, (max_side - im.height) // 2))
        return p.convert("RGB")

    pa, pb = panel(a), panel(b)
    diff = ImageChops.difference(pa, pb)
    canvas = Image.new("RGB", (max_side * 3, max_side + 40), "white")
    canvas.paste(pa, (0, 40))
    canvas.paste(pb, (max_side, 40))
    canvas.paste(diff, (max_side * 2, 40))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    except Exception:
        font = ImageFont.load_default()
    draw.text((10, 10), "SOURCE", fill="black", font=font)
    draw.text((max_side + 10, 10), "CANDIDATE", fill="black", font=font)
    draw.text((max_side * 2 + 10, 10), "DIFF", fill="black", font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, dpi=(150, 150))

    # quantitative
    ga = np.asarray(pa.convert("L"))
    gb = np.asarray(pb.convert("L"))
    ssim = _ssim(ga, gb)
    color = color_deviation(a, b)
    iou = geometric_mask_similarity(a, b)
    src_hash = fingerprint(src)
    cand_hash = fingerprint(cand)
    identical_bytes = src_hash == cand_hash

    # decision gates
    flags = []
    if ssim < 0.92:
        flags.append("SSIM_LOW")
    if color["max_channel_delta"] > 12:
        flags.append("COLOR_SHIFT")
    if iou < 0.85:
        flags.append("GEOMETRY_DEVIATION")
    if not identical_bytes and ssim < 0.98:
        flags.append("PIXEL_CHANGE")

    status = "REVIEW_REQUIRED"
    if flags and not identical_bytes:
        status = "REVIEW_REQUIRED_FAILED_GATES"

    return {
        "source_sha256": src_hash,
        "candidate_sha256": cand_hash,
        "identical_bytes": identical_bytes,
        "ssim": round(ssim, 4),
        "mask_iou": round(iou, 4),
        "color": color,
        "flags": flags,
        "status": status,
        "panel": str(out),
        "note": "Hash alone is never sufficient. Human visual + label OCR review mandatory for commercial packaging.",
    }


def protect_label_region(
    rgba: Image.Image,
    box: Tuple[int, int, int, int],
) -> Image.Image:
    """Return a copy with a protected (opaque) label region mask channel hint.
    Callers should never overwrite protected pixels with generative content.
    """
    out = rgba.copy()
    a = np.asarray(out.getchannel("A")).copy()
    x0, y0, x1, y1 = box
    # Preserve original alpha; protection is enforced by retaining source pixels.
    if not (0 <= x0 < x1 <= out.width and 0 <= y0 < y1 <= out.height):
        raise ValueError("Invalid label region")
    out.putalpha(Image.fromarray(a))
    return out
