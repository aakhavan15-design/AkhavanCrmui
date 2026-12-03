"""Material intelligence helpers for 2D hybrid compositing.
Category-aware soft lighting hints, roughness proxies, glass edge protection.
Does not invent packaging geometry or labels.
"""
from __future__ import annotations
from typing import Dict, Tuple
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter


CATEGORY_PRESETS: Dict[str, Dict] = {
    "beverage": {
        "highlight_strength": 0.18,
        "shadow_lift": 0.06,
        "saturation": 1.05,
        "edge_protect": True,
        "preferred_direction": (0.18, 0.14),
    },
    "glass": {
        "highlight_strength": 0.22,
        "shadow_lift": 0.04,
        "saturation": 1.0,
        "edge_protect": True,
        "preferred_direction": (0.15, 0.12),
    },
    "spice": {
        "highlight_strength": 0.12,
        "shadow_lift": 0.08,
        "saturation": 1.08,
        "edge_protect": False,
        "preferred_direction": (0.25, 0.16),
    },
    "legume": {
        "highlight_strength": 0.10,
        "shadow_lift": 0.10,
        "saturation": 1.04,
        "edge_protect": False,
        "preferred_direction": (0.22, 0.15),
    },
    "detergent": {
        "highlight_strength": 0.16,
        "shadow_lift": 0.05,
        "saturation": 0.98,
        "edge_protect": False,
        "preferred_direction": (0.20, 0.13),
    },
    "default": {
        "highlight_strength": 0.14,
        "shadow_lift": 0.07,
        "saturation": 1.0,
        "edge_protect": False,
        "preferred_direction": (0.22, 0.18),
    },
}


def get_preset(category: str) -> Dict:
    return CATEGORY_PRESETS.get(category.lower(), CATEGORY_PRESETS["default"]).copy()


def soft_studio_grade(rgba: Image.Image, category: str = "default") -> Image.Image:
    """Non-destructive tonal polish for approved cutouts.
    Preserves alpha and never alters label pixels beyond global curves.
    """
    preset = get_preset(category)
    rgb = rgba.convert("RGB")
    # gentle contrast via brightness/contrast
    enhancer = ImageEnhance.Contrast(rgb)
    rgb = enhancer.enhance(1.0 + preset["highlight_strength"] * 0.4)
    enhancer = ImageEnhance.Brightness(rgb)
    rgb = enhancer.enhance(1.0 + preset["shadow_lift"] * 0.5)
    enhancer = ImageEnhance.Color(rgb)
    rgb = enhancer.enhance(preset["saturation"])
    rgb.putalpha(rgba.getchannel("A"))
    return rgb


def edge_protect_alpha(alpha: Image.Image, radius: int = 2) -> Image.Image:
    """Slightly expand soft edge to reduce haloing on glass/plastic."""
    a = np.asarray(alpha, dtype=np.float32)
    # simple morphological dilation + blend
    from PIL import ImageFilter
    dilated = alpha.filter(ImageFilter.MaxFilter(radius * 2 + 1))
    dil = np.asarray(dilated, dtype=np.float32)
    blended = np.clip(a * 0.7 + dil * 0.3, 0, 255).astype(np.uint8)
    return Image.fromarray(blended, mode="L")
