"""Professional ICC color management using Pillow (LittleCMS backend).
FOGRA39 CMYK conversion, soft-proofing, TAC estimation, profile embedding.
"""
from __future__ import annotations
import json
import io
import numpy as np
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from PIL import Image, ImageCms

# Standard intents
INTENT_PERCEPTUAL = ImageCms.Intent.PERCEPTUAL
INTENT_RELATIVE = ImageCms.Intent.RELATIVE_COLORIMETRIC
INTENT_SATURATION = ImageCms.Intent.SATURATION
INTENT_ABSOLUTE = ImageCms.Intent.ABSOLUTE_COLORIMETRIC

ASSET_DIR = Path(__file__).resolve().parent.parent / "assets"
FOGRA39_PATH_CANDIDATES = [ASSET_DIR / "ISOcoated_v2_300_eci.icc"]


def find_fogra39() -> Optional[Path]:
    return next((p for p in FOGRA39_PATH_CANDIDATES if p.is_file()), None)


def load_profile(path: Path | str) -> ImageCms.ImageCmsProfile:
    return ImageCms.getOpenProfile(str(path))


def srgb_profile() -> ImageCms.ImageCmsProfile:
    return ImageCms.createProfile("sRGB")


def convert_to_cmyk(
    im: Image.Image,
    fogra_path: Optional[Path] = None,
    intent: int = INTENT_RELATIVE,
    black_point_compensation: bool = True,
) -> Tuple[Image.Image, Dict[str, Any]]:
    """Convert RGB/RGBA image to CMYK using FOGRA39.
    Returns CMYK image + metadata. Alpha is dropped (print assumes opaque).
    """
    fogra = fogra_path or find_fogra39()
    if fogra is None:
        raise FileNotFoundError("FOGRA39 ICC profile not found in assets/")

    embedded = im.info.get("icc_profile")
    if im.mode == "CMYK" and not embedded:
        raise ValueError("Untagged CMYK requires source ICC")
    if im.mode in ("RGBA", "LA", "P") or "transparency" in im.info:
        rgba = srgb(im)
        src = Image.alpha_composite(Image.new("RGBA",rgba.size,"white"),rgba).convert("RGB")
        src_profile = SRGB
    else:
        src = im if im.mode in ("RGB", "CMYK", "L") else im.convert("RGB")
        if src.mode == "L" and not embedded:
            src = src.convert("RGB")
        src_profile = ImageCms.getOpenProfile(io.BytesIO(embedded)) if embedded else srgb_profile()
    dst_profile = load_profile(fogra)

    # Pillow ImageCms.transform
    transformed = ImageCms.profileToProfile(
        src,
        src_profile,
        dst_profile,
        renderingIntent=intent,
        outputMode="CMYK",
        inPlace=False,
        flags=ImageCms.Flags.BLACKPOINTCOMPENSATION if black_point_compensation else 0,
    )
    transformed.info["icc_profile"] = dst_profile.tobytes()
    meta = {
        "source_mode": im.mode,
        "target_profile": str(fogra),
        "intent": intent,
        "bpc": black_point_compensation,
        "size": transformed.size,
    }
    return transformed, meta


def estimate_tac(cmyk: Image.Image, sample_step: int = 8) -> Dict[str, Any]:
    """Scan all pixels for TAC. The legacy sample_step argument is ignored."""
    if cmyk.mode != "CMYK":
        raise ValueError("CMYK image required")
    # Full pixel scan: sampling can miss isolated violations.
    tacs = np.asarray(cmyk, dtype=np.uint16).sum(axis=2)
    maximum = int(tacs.max())
    return {"max_tac": round(maximum / 2.55, 2), "mean_tac": round(float(tacs.mean()) / 2.55, 2),
            "pct_over_300": round(float((tacs > 765).mean()) * 100, 4), "samples": int(tacs.size),
            "limit": 300, "status": "OK" if maximum <= 765 else "TAC_EXCEEDED"}


def soft_proof(
    im: Image.Image,
    fogra_path: Optional[Path] = None,
    intent: int = INTENT_RELATIVE,
) -> Image.Image:
    """Soft-proof: convert to FOGRA39 then back to sRGB for screen preview."""
    fogra = fogra_path or find_fogra39()
    if fogra is None:
        raise FileNotFoundError("FOGRA39 profile missing")
    cmyk, _ = convert_to_cmyk(im, fogra, intent)
    # back to sRGB
    dst = ImageCms.profileToProfile(
        cmyk,
        load_profile(fogra),
        srgb_profile(),
        renderingIntent=intent,
        outputMode="RGB",
    )
    return dst


def embed_profile(im: Image.Image, profile_path: Path | str) -> Image.Image:
    """Return copy with ICC profile embedded (for RGB outputs)."""
    out = im.copy()
    with open(profile_path, "rb") as f:
        out.info["icc_profile"] = f.read()
    return out


def validate_print_ready(cmyk_path: Path, fogra_path: Optional[Path] = None) -> Dict[str, Any]:
    """Basic print readiness report for a CMYK TIFF/PDF-extracted image."""
    im = Image.open(cmyk_path)
    report: Dict[str, Any] = {"file": str(cmyk_path), "mode": im.mode}
    if im.mode != "CMYK":
        report["status"] = "NOT_CMYK"
        return report
    tac = estimate_tac(im)
    report["tac"] = tac
    report["status"] = tac["status"]
    report["size"] = im.size
    return report


SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))

def srgb(image):
    src = image.info.get("icc_profile")
    if image.mode in ("RGB", "RGBA", "P", "LA", "L"):
        rgba = image.convert("RGBA")
        alpha = rgba.getchannel("A")
        rgb = image.getchannel("L") if image.mode in ("L", "LA") and src else rgba.convert("RGB")
    elif image.mode == "CMYK" and src:
        alpha, rgb = None, image
    else:
        raise ValueError(f"{image.mode} image needs an approved RGB or profiled CMYK conversion")
    if src:
        rgb = ImageCms.profileToProfile(rgb, io.BytesIO(src), SRGB, outputMode="RGB")
    if alpha:
        rgb.putalpha(alpha)
    return rgb.convert("RGBA")

