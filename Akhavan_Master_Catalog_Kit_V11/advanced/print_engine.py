"""ICC-separated image proofs and color round-trip diagnostics."""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from advanced.color_management import SRGB, convert_to_cmyk, estimate_tac, find_fogra39, soft_proof, srgb


def convert_image_to_fogra39(src, dst, intent=1):
    out = Path(dst)
    if Path(src).resolve() == out.resolve():
        raise ValueError("Choose a separate output TIFF")
    with Image.open(src) as im:
        converted, meta = convert_to_cmyk(im,intent=intent)
        coverage = estimate_tac(converted)
        out.parent.mkdir(parents=True,exist_ok=True)
        if coverage["status"] == "OK":
            converted.save(out,compression="tiff_adobe_deflate",icc_profile=converted.info["icc_profile"],
                           dpi=im.info.get("dpi",(300,300)))
    return {"output":str(out) if coverage["status"] == "OK" else None,
            "meta":meta,"tac":coverage,"status":coverage["status"]}


def soft_proof_file(src,dst):
    out = Path(dst)
    if Path(src).resolve() == out.resolve():
        raise ValueError("Choose a separate soft proof PNG")
    with Image.open(src) as im:
        rgba = srgb(im)
        source = Image.alpha_composite(Image.new("RGBA",rgba.size,"white"),rgba).convert("RGB")
        proof = soft_proof(im)
    def lab(image):
        return cv2.cvtColor(np.asarray(image,dtype=np.float32)/255,cv2.COLOR_RGB2LAB)
    delta = np.linalg.norm(lab(source)-lab(proof),axis=2)
    heat = out.with_name(out.stem+".delta-e.png")
    out.parent.mkdir(parents=True,exist_ok=True)
    proof.save(out,icc_profile=SRGB.tobytes())
    Image.fromarray(np.uint8(np.clip(delta/20,0,1)*255)).save(heat)
    return {"output":str(out),"status":"SOFT_PROOF_READY","gamut_proxy":str(heat),
            "median_delta_e76":round(float(np.median(delta)),2),"p95_delta_e76":round(float(np.percentile(delta,95)),2),
            "pct_delta_e76_over_5":round(float((delta>5).mean())*100,2),
            "note":"Round-trip difference proxy. It includes mapping and quantization. White in the map is delta E 20 or more."}


def full_print_check(image_path):
    p = Path(image_path)
    return {"source":str(p),"cmyk":convert_image_to_fogra39(p,p.with_suffix(".cmyk.tif")),
            "soft_proof":soft_proof_file(p,p.with_suffix(".proof.png")),
            "fogra39_found":find_fogra39() is not None}
