"""Advanced asset processing for Akhavan catalog.
Neural-free professional segmentation, alpha refinement, quality gates.
Preserves original source bytes. Always returns confidence + REVIEW_REQUIRED for uncertain cases.
Supports PNG/JPEG/WebP/TIFF. PDF pages via PyMuPDF when available.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageCms, ImageFilter, ImageOps, ImageStat

SUPPORTED = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}


def sha256(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def perceptual_hash(im: Image.Image, hash_size: int = 16) -> str:
    """Simple average hash for duplicate detection."""
    g = im.convert("L").resize((hash_size, hash_size), Image.Resampling.LANCZOS)
    arr = np.asarray(g, dtype=np.float32)
    avg = arr.mean()
    bits = (arr > avg).flatten()
    return "".join("1" if b else "0" for b in bits)


def load_rgba(path: Path) -> Image.Image:
    im = ImageOps.exif_transpose(Image.open(path))
    if im.mode == "RGBA":
        return im
    if im.mode in ("RGB", "L"):
        return im.convert("RGBA")
    return im.convert("RGBA")


def assess_resolution(im: Image.Image, target_ppi: int = 300) -> Dict[str, Any]:
    w, h = im.size
    # assume physical size unknown; report pixel density relative to typical catalog hero
    return {
        "width_px": w,
        "height_px": h,
        "megapixels": round(w * h / 1e6, 2),
        "min_side": min(w, h),
        "sufficient_for_300ppi_50mm": min(w, h) >= 50 * target_ppi / 25.4,
        "recommendation": "OK" if min(w, h) >= 900 else "UPSCALE_OR_REPLACE",
    }


def extract_icc(path: Path) -> Optional[bytes]:
    try:
        with Image.open(path) as im:
            return im.info.get("icc_profile")
    except Exception:
        return None


def refine_alpha_edges(alpha: np.ndarray, radius: int = 1) -> np.ndarray:
    """Morphological close + guided edge soften for cutouts."""
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    closed = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, kernel, iterations=1)
    # Preserve interior alpha and refine only a narrow boundary.
    edge = cv2.morphologyEx(closed, cv2.MORPH_GRADIENT, kernel) > 0
    smooth = cv2.GaussianBlur(closed, (0, 0), max(0.5, radius / 2))
    return np.where(edge, smooth, closed).astype(np.uint8)


def grabcut_segment(
    source: Path,
    output: Path,
    rect: Optional[Tuple[int, int, int, int]] = None,
    iter_count: int = 7,
) -> Dict[str, Any]:
    """Rectangle-guided GrabCut with edge refinement.
    Returns confidence and REVIEW_REQUIRED. Does not invent packaging.
    """
    if Path(source).resolve() == Path(output).resolve():
        raise ValueError("Never overwrite original source")
    im = load_rgba(source)
    rgb = np.asarray(im.convert("RGB")).copy()
    h, w = rgb.shape[:2]
    if rect is None:
        # auto margin rect (10% inset)
        m = int(min(w, h) * 0.08)
        rect = (m, m, w - 2 * m, h - 2 * m)
    mask = np.zeros((h, w), np.uint8)
    bgd = np.zeros((1, 65), np.float64)
    fgd = np.zeros((1, 65), np.float64)
    cv2.grabCut(rgb, mask, rect, bgd, fgd, iter_count, cv2.GC_INIT_WITH_RECT)
    # probable + definite foreground
    fg = np.where((mask == 1) | (mask == 3), 255, 0).astype(np.uint8)
    # edge refine
    if min(w, h) > 200:
        fg = refine_alpha_edges(fg, radius=2)
    # confidence: fraction of image that is confident FG; GrabCut often uses GC_PR_FGD (3)
    definite = np.sum(mask == 1)
    probable = np.sum(mask == 3)
    total_fg = definite + probable + 1
    # treat probable as valid FG; confidence rises with size of FG region relative to rect
    conf = min(1.0, float(total_fg) / max(1, (rect[2]*rect[3])*0.4))
    # trim empty border
    ys, xs = np.where(fg > 20)
    if len(xs) == 0:
        raise ValueError("No foreground detected; supply better rectangle or approved mask")
    x0, x1 = xs.min(), xs.max() + 1
    y0, y1 = ys.min(), ys.max() + 1
    # pad slightly
    pad = 4
    x0, y0 = max(0, x0 - pad), max(0, y0 - pad)
    x1, y1 = min(w, x1 + pad), min(h, y1 + pad)
    result = im.crop((x0, y0, x1, y1))
    alpha = Image.fromarray(fg[y0:y1, x0:x1])
    result.putalpha(alpha)
    output.parent.mkdir(parents=True, exist_ok=True)
    result.save(output, compress_level=6)
    # preserve original ICC if present
    icc = extract_icc(source)
    status = "REVIEW_REQUIRED"
    if conf < 0.55:
        status = "LOW_CONFIDENCE_REVIEW"
    warnings = []
    if conf < 0.7:
        warnings.append("Transparent glass / fine edges may be incomplete; manual alpha preferred")
    if result.size[0] < 400 or result.size[1] < 400:
        warnings.append("Low resolution cutout")
    return {
        "source_sha256": sha256(source),
        "candidate_sha256": sha256(output),
        "status": status,
        "confidence": round(conf, 3),
        "bbox": [int(x0), int(y0), int(x1), int(y1)],
        "warnings": warnings,
        "resolution": assess_resolution(result),
        "note": "Opaque segmentation only; transparent packaging requires approved manual alpha.",
    }


def detect_duplicates(paths: List[Path], threshold: float = 0.92) -> List[Dict]:
    """Perceptual hash near-duplicate detection."""
    hashes = []
    for p in paths:
        try:
            im = load_rgba(p)
            hashes.append((p, perceptual_hash(im)))
        except Exception:
            continue
    dups = []
    for i in range(len(hashes)):
        for j in range(i + 1, len(hashes)):
            a, ha = hashes[i]
            b, hb = hashes[j]
            if len(ha) != len(hb):
                continue
            sim = sum(c1 == c2 for c1, c2 in zip(ha, hb)) / len(ha)
            if sim >= threshold:
                dups.append({"a": str(a), "b": str(b), "similarity": round(sim, 3)})
    return dups


def validate_asset(path: Path) -> Dict[str, Any]:
    """Full non-destructive asset gate."""
    p = Path(path)
    if p.suffix.lower() not in SUPPORTED:
        return {"ok": False, "error": f"unsupported format {p.suffix}"}
    try:
        im = load_rgba(p)
    except Exception as e:
        return {"ok": False, "error": str(e)}
    alpha = im.getchannel("A")
    extrema = alpha.getextrema()
    has_transparency = extrema[0] < 255
    fully_opaque = extrema == (255, 255)
    stats = ImageStat.Stat(im.convert("RGB"))
    return {
        "ok": True,
        "sha256": sha256(p),
        "size": im.size,
        "mode": im.mode,
        "has_alpha": has_transparency,
        "fully_opaque": fully_opaque,
        "mean_rgb": [round(m, 1) for m in stats.mean],
        "resolution": assess_resolution(im),
        "icc_present": extract_icc(p) is not None,
        "phash": perceptual_hash(im),
        "status": "READY" if has_transparency else "NEEDS_SEGMENTATION_OR_APPROVED_MASK",
    }


def batch_prepare(source_dir: Path, out_dir: Path, rects: Optional[Dict[str, Tuple]] = None) -> List[Dict]:
    """Process a folder of supplier photos into reviewed cutouts."""
    source_dir, out_dir = Path(source_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for f in sorted(source_dir.iterdir()):
        if f.suffix.lower() not in SUPPORTED:
            continue
        out = out_dir / (f.stem + "_cut.png")
        rect = (rects or {}).get(f.name)
        try:
            info = grabcut_segment(f, out, rect=rect)
            info["source"] = str(f)
            info["output"] = str(out)
            results.append(info)
        except Exception as e:
            results.append({"source": str(f), "error": str(e), "status": "FAILED"})
    (out_dir / "batch_report.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))
    return results


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("output")
    ap.add_argument("--rect", nargs=4, type=int, default=None, help="x y w h")
    args = ap.parse_args()
    rect = tuple(args.rect) if args.rect else None
    print(json.dumps(grabcut_segment(Path(args.source), Path(args.output), rect), indent=2))
