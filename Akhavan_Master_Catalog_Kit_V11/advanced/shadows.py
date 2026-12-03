"""Advanced projected silhouette + contact shadows for approved front-facing cutouts.
Variable penumbra, distance falloff, optional product occlusion awareness.
Not full ray-tracing; suitable for hybrid photo compositing on flat ground.
"""
from __future__ import annotations
from typing import Tuple, List

import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageDraw


def project(
    alpha: Image.Image,
    canvas: Tuple[int, int],
    x: int,
    baseline: int,
    direction: Tuple[float, float] = (0.22, 0.18),
    opacity: float = 0.32,
    contact_opacity: float = 0.22,
) -> Image.Image:
    """Return L-mode soft shadow mask covering the full canvas."""
    w, h = alpha.size
    W, H = canvas
    dx, dy = direction
    if dy <= 0:
        raise ValueError("positive ground projection required")

    # Affine that maps upright silhouette onto ground plane
    matrix = (1, -dx / dy, -x + dx * baseline / dy, 0, -1 / dy, h + baseline / dy)
    mask = alpha.transform((W, H), Image.Transform.AFFINE, matrix, Image.Resampling.BILINEAR)

    # Multi-scale penumbra: sharper near base, softer far
    near = mask.filter(ImageFilter.GaussianBlur(1.5))
    mid = mask.filter(ImageFilter.GaussianBlur(max(2.5, h * 0.018)))
    far = mask.filter(ImageFilter.GaussianBlur(max(4.0, h * 0.035)))

    # Distance factor from baseline
    t = np.clip((np.arange(H) - baseline) / max(1.0, h * dy * 1.6), 0.0, 1.0)[:, None]
    near_a = np.asarray(near, dtype=np.float32)
    mid_a = np.asarray(mid, dtype=np.float32)
    far_a = np.asarray(far, dtype=np.float32)
    blended = near_a * (1 - t) * 0.55 + mid_a * (1 - np.abs(t - 0.45)) * 0.35 + far_a * t * 0.45
    blended = np.clip(blended * opacity, 0, 255)

    # Contact shadow (tight ellipse under product)
    contact = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(contact)
    cw = max(8, int(w * 0.92))
    ch = max(4, int(h * 0.045))
    cx0 = x + (w - cw) // 2
    cy0 = baseline - ch // 2
    draw.ellipse((cx0, cy0, cx0 + cw, cy0 + ch), fill=int(255 * contact_opacity))
    contact = contact.filter(ImageFilter.GaussianBlur(max(2, ch * 0.6)))
    contact_a = np.asarray(contact, dtype=np.float32)

    result = np.clip(blended + contact_a, 0, 255).astype(np.uint8)
    return Image.fromarray(result, mode="L")


def multi_product_shadows(
    layers: List,
    canvas: Tuple[int, int],
    direction: Tuple[float, float] = (0.22, 0.18),
) -> Image.Image:
    """Composite shadows for multiple products sorted by baseline (depth)."""
    W, H = canvas
    acc = np.zeros((H, W), dtype=np.float32)
    ordered = sorted(layers, key=lambda t: t[2])  # (im, x, baseline)
    for im, x, baseline in ordered:
        a = im.getchannel("A")
        sh = project(a, canvas, x, baseline, direction)
        acc = np.maximum(acc, np.asarray(sh, dtype=np.float32))
    return Image.fromarray(np.clip(acc, 0, 255).astype(np.uint8), mode="L")


def ambient_occlusion_proxy(
    alpha: Image.Image,
    canvas: Tuple[int, int],
    x: int,
    baseline: int,
    radius: int = 18,
    strength: float = 0.18,
) -> Image.Image:
    """Screen-space style AO under the product using alpha dilation.
    Cheap contact darkening, not full 3D AO.
    """
    W, H = canvas
    w, h = alpha.size
    # place alpha on canvas at product location
    base = Image.new("L", (W, H), 0)
    base.paste(alpha, (x, baseline - h))
    # dilate and blur for AO
    side = radius | 1
    footprint = np.ones((side,side),dtype=np.uint8)
    dilated = Image.fromarray(cv2.dilate(np.asarray(base),footprint,borderType=cv2.BORDER_REPLICATE))
    blurred = dilated.filter(ImageFilter.GaussianBlur(radius * 0.55))
    ao = np.asarray(blurred, dtype=np.float32) * strength
    # only keep under and near the product base
    y_coords = np.arange(H)[:, None]
    falloff = np.clip(1.0 - (y_coords - baseline) / max(1, h * 0.35), 0, 1)
    ao = ao * falloff
    return Image.fromarray(np.clip(ao, 0, 255).astype(np.uint8), mode="L")


def full_shadow_stack(
    layers: List,
    canvas: Tuple[int, int],
    direction: Tuple[float, float] = (0.22, 0.18),
) -> Image.Image:
    """Cast + contact + AO proxy combined."""
    W, H = canvas
    acc = np.zeros((H, W), dtype=np.float32)
    ordered = sorted(layers, key=lambda t: t[2])
    for im, x, baseline in ordered:
        a = im.getchannel("A")
        cast = project(a, canvas, x, baseline, direction)
        ao = ambient_occlusion_proxy(a, canvas, x, baseline)
        acc = np.maximum(acc, np.asarray(cast, dtype=np.float32))
        acc = np.maximum(acc, np.asarray(ao, dtype=np.float32))
    return Image.fromarray(np.clip(acc, 0, 255).astype(np.uint8), mode="L")
