"""Non-destructive, human-reviewed derivative processing."""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageFilter

from advanced.color_management import SRGB, srgb
from catalog.inventory import exif_image, hash_file


def neural_enlarge(im, model, target):
    """Tile the ONNX Model Zoo sub-pixel CNN, keeping only the central area of each patch."""
    from advanced.neural import session
    model_session = session(Path(model).resolve())
    y, cb, cr = im.convert("RGB").convert("YCbCr").split()
    if im.width * im.height > 4_000_000:
        raise ValueError("Neural candidates are capped at 4 MP input")
    side, border, zoom = 224, 8, 3
    stride = side-2*border
    src = np.asarray(y,dtype=np.float32)/255
    extended = np.pad(src,((border,side),(border,side)),mode="edge")
    result = np.empty((im.height*zoom,im.width*zoom),dtype=np.uint8)
    name = model_session.get_inputs()[0].name
    for top in range(0,im.height,stride):
        for left in range(0,im.width,stride):
            tile = np.ascontiguousarray(extended[top:top+side,left:left+side])
            values = np.squeeze(model_session.run(None,{name:tile[None,None]})[0])
            if values.shape != (side*zoom,side*zoom) or not np.isfinite(values).all():
                raise ValueError("Expected the ONNX Model Zoo 3× sub-pixel CNN")
            tw,th = min(stride,im.width-left)*zoom,min(stride,im.height-top)*zoom
            start = border*zoom
            result[top*zoom:top*zoom+th,left*zoom:left*zoom+tw] = np.uint8(
                np.rint(np.clip(values[start:start+th,start:start+tw],0,1)*255))
    resize = Image.Resampling.LANCZOS
    output = Image.merge("YCbCr",(Image.fromarray(result).resize(target,resize),
                                 cb.resize(target,resize),cr.resize(target,resize))).convert("RGB")
    output.putalpha(im.getchannel("A").resize(target,resize))
    return output


def enhance(source, output, scale=1, quad=None, sharpen=False, model=None):
    source,output = Path(source),Path(output)
    if source.resolve() == output.resolve():
        raise ValueError("Choose a separate output path")
    if not 1 <= scale <= 2:
        raise ValueError("Interpolation is capped at 2× and never counts as native print resolution")
    im = exif_image(source)
    pixels = srgb(im)
    if quad:
        points = np.float32(quad).reshape(4,2)
        if not cv2.isContourConvex(points):
            raise ValueError("Perspective needs ordered convex TL/TR/BR/BL points")
        if np.any(points<0) or np.any(points>np.array(im.size)):
            raise ValueError("Perspective points fall outside source")
        width = round(max(np.linalg.norm(points[1]-points[0]),np.linalg.norm(points[2]-points[3])))
        height = round(max(np.linalg.norm(points[3]-points[0]),np.linalg.norm(points[2]-points[1])))
        dst = np.float32([(0,0),(width-1,0),(width-1,height-1),(0,height-1)])
        transform = cv2.getPerspectiveTransform(points,dst)
        pixels = Image.fromarray(cv2.warpPerspective(np.asarray(pixels.convert("RGBa")),transform,(width,height))).convert("RGBa").convert("RGBA")
    alpha = pixels.getchannel("A")
    if sharpen:
        rgb = pixels.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1,percent=45,threshold=4))
        rgb.putalpha(alpha)
        pixels = rgb
    target = tuple(round(v*scale) for v in pixels.size)
    if model and scale == 1:
        raise ValueError("Choose a scale greater than 1 for neural enlargement")
    pixels = neural_enlarge(pixels,model,target) if model else pixels.resize(target,Image.Resampling.LANCZOS)
    output.parent.mkdir(parents=True,exist_ok=True)
    pixels.save(output,icc_profile=SRGB.tobytes())
    return {"status":"REVIEW_REQUIRED","source_sha256":hash_file(source),"candidate_sha256":hash_file(output),
            "native_size":list(im.size),"output_size":list(pixels.size),"scale":scale,
            "engine":"Sub-pixel ONNX CNN" if model else "Lanczos",
            "note":"Interpolated pixels do not qualify toward native PPI; protected label registration must pass."}
