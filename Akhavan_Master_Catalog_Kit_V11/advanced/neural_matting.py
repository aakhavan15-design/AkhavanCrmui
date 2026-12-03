"""Advanced alpha matting and segmentation engine.
Practical high-quality classical pipeline (OpenCV + guided filter style refine).
The separate advanced.neural module runs BiRefNet Lite and Depth Anything V2.
Preserves transparent glass/plastic edges better than plain GrabCut.
Always returns confidence + REVIEW_REQUIRED for commercial packaging.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageOps

from advanced.asset_engine import sha256, assess_resolution, refine_alpha_edges


def _to_rgb_uint8(im: Image.Image) -> np.ndarray:
    return np.asarray(im.convert("RGB"), dtype=np.uint8)


def guided_filter_refine(guide: np.ndarray, src: np.ndarray, radius: int = 4, eps: float = 1e-3) -> np.ndarray:
    """Fast guided filter approximation for edge-aware alpha refinement."""
    guide = guide.astype(np.float32) / 255.0
    src = src.astype(np.float32) / 255.0
    if guide.ndim == 3:
        guide = cv2.cvtColor(guide, cv2.COLOR_RGB2GRAY)
    mean_I = cv2.boxFilter(guide, -1, (radius, radius))
    mean_p = cv2.boxFilter(src, -1, (radius, radius))
    mean_Ip = cv2.boxFilter(guide * src, -1, (radius, radius))
    cov_Ip = mean_Ip - mean_I * mean_p
    mean_II = cv2.boxFilter(guide * guide, -1, (radius, radius))
    var_I = mean_II - mean_I * mean_I
    a = cov_Ip / (var_I + eps)
    b = mean_p - a * mean_I
    mean_a = cv2.boxFilter(a, -1, (radius, radius))
    mean_b = cv2.boxFilter(b, -1, (radius, radius))
    q = mean_a * guide + mean_b
    return np.clip(q * 255, 0, 255).astype(np.uint8)


def detect_glass_like_regions(rgb: np.ndarray, alpha_hint: Optional[np.ndarray] = None) -> np.ndarray:
    """Heuristic for high-transparency / specular regions (glass, clear plastic).
    Returns a soft mask (0-255) of candidate transparent areas.
    """
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    # high value + low saturation often indicates glass highlights / clear areas
    sat = hsv[:, :, 1].astype(np.float32)
    val = hsv[:, :, 2].astype(np.float32)
    # also look at local variance of luminance (specular)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    local_var = cv2.GaussianBlur(gray * gray, (0, 0), 3) - cv2.GaussianBlur(gray, (0, 0), 3) ** 2
    glass = np.clip((val / 255.0) * (1.0 - sat / 255.0) * 1.4 + local_var / 2000.0, 0, 1)
    glass = (glass * 255).astype(np.uint8)
    if alpha_hint is not None:
        # only keep glass candidates near existing alpha edges
        edge = cv2.Canny(alpha_hint, 50, 150)
        edge = cv2.dilate(edge, np.ones((5, 5), np.uint8))
        glass = cv2.bitwise_and(glass, edge)
    return glass


def advanced_matting(
    source: Path | str,
    output: Path | str,
    rect: Optional[Tuple[int, int, int, int]] = None,
    preserve_glass: bool = True,
    iter_count: int = 8,
) -> Dict[str, Any]:
    """High-quality matting pipeline:
    1. GrabCut for coarse FG
    2. Edge-aware guided refine
    3. Glass/plastic soft edge preservation
    4. Morphological cleanup
    Returns confidence and always REVIEW_REQUIRED for packaging.
    """
    src_path = Path(source)
    out_path = Path(output)
    if Path(source).resolve() == Path(output).resolve():
        raise ValueError("Never overwrite original source")
    im = ImageOps.exif_transpose(Image.open(src_path)).convert("RGBA")
    rgb = _to_rgb_uint8(im)
    h, w = rgb.shape[:2]

    if rect is None:
        m = int(min(w, h) * 0.06)
        rect = (m, m, w - 2 * m, h - 2 * m)

    mask = np.zeros((h, w), np.uint8)
    bgd = np.zeros((1, 65), np.float64)
    fgd = np.zeros((1, 65), np.float64)
    cv2.grabCut(rgb, mask, rect, bgd, fgd, iter_count, cv2.GC_INIT_WITH_RECT)

    # coarse alpha
    fg = np.where((mask == 1) | (mask == 3), 255, 0).astype(np.uint8)

    # guided refine using original luminance as guide
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    refined = guided_filter_refine(gray, fg, radius=5, eps=5e-4)

    # glass preservation: soften edges in glass-like regions
    if preserve_glass:
        glass = detect_glass_like_regions(rgb, refined)
        # blend soft glass edges into alpha
        soft = cv2.GaussianBlur(refined, (0, 0), 1.5)
        alpha = np.where(glass > 40, np.maximum(refined, soft), refined)
    else:
        alpha = refined

    # final morphological clean
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, kernel, iterations=1)
    alpha = refine_alpha_edges(alpha, radius=2) if min(w, h) > 250 else alpha

    # crop to content
    ys, xs = np.where(alpha > 12)
    if len(xs) == 0:
        raise ValueError("No foreground detected")
    pad = 6
    x0, x1 = max(0, xs.min() - pad), min(w, xs.max() + 1 + pad)
    y0, y1 = max(0, ys.min() - pad), min(h, ys.max() + 1 + pad)

    result = im.crop((x0, y0, x1, y1))
    a_crop = Image.fromarray(alpha[y0:y1, x0:x1])
    result.putalpha(a_crop)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    result.save(out_path, compress_level=6)

    # confidence heuristic
    definite = np.sum(mask == 1)
    probable = np.sum(mask == 3)
    total = definite + probable + 1
    conf = min(1.0, float(total) / max(1, rect[2] * rect[3] * 0.35))
    if conf < 0.45:
        status = "LOW_CONFIDENCE_REVIEW"
    else:
        status = "REVIEW_REQUIRED"

    warnings = []
    if preserve_glass:
        warnings.append("Glass/plastic soft edges applied; verify label and bottle silhouette")
    if result.size[0] < 400:
        warnings.append("Low resolution cutout")

    return {
        "source_sha256": sha256(src_path),
        "candidate_sha256": sha256(out_path),
        "status": status,
        "confidence": round(float(conf), 3),
        "bbox": [int(x0), int(y0), int(x1), int(y1)],
        "preserve_glass": preserve_glass,
        "warnings": warnings,
        "resolution": assess_resolution(result),
        "engine": "advanced_classical_matting_v1",
        "note": "Not neural SAM/DepthAnything. External ONNX/SAM models can be plugged via onnx_matting(). Commercial packaging requires human review.",
    }


def onnx_matting_stub(source: Path, output: Path, model_path: Path) -> Dict[str, Any]:
    """Compatibility entry point. Runs the supported BiRefNet Lite ONNX export."""
    from advanced.neural import matte
    return matte(source, output, model_path)


def depth_estimate_classical(rgb: np.ndarray) -> np.ndarray:
    """Classical depth proxy (not Depth Anything V2).
    Uses defocus + intensity + edge density as relative depth cue.
    Returns 0-255 depth map (higher = closer).
    """
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    # local contrast as proxy for focus/depth
    blur = cv2.GaussianBlur(gray, (0, 0), 4)
    contrast = np.abs(gray - blur)
    # edge density
    edges = cv2.Canny(gray.astype(np.uint8), 40, 120).astype(np.float32)
    edges = cv2.GaussianBlur(edges, (0, 0), 2)
    depth = 0.55 * contrast + 0.45 * edges
    depth = cv2.normalize(depth, None, 0, 255, cv2.NORM_MINMAX)
    return depth.astype(np.uint8)


def depth_map(source: Path | str, output: Path | str) -> Dict[str, Any]:
    """Write classical depth map. For neural Depth Anything V2 use external."""
    im = Image.open(source).convert("RGB")
    rgb = _to_rgb_uint8(im)
    d = depth_estimate_classical(rgb)
    out = Path(output)
    Image.fromarray(d).save(out)
    return {
        "status": "CLASSICAL_PROXY",
        "engine": "contrast_edge_depth_v1",
        "output": str(out),
        "note": "Not Depth Anything V2. Relative depth only; use for soft AO / layering hints.",
    }
