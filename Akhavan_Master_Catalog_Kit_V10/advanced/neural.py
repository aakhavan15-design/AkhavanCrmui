"""ONNX inference adapters for BiRefNet Lite and Depth Anything V2 Small."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from advanced.neural_matting import guided_filter_refine
from catalog.inventory import hash_file
from advanced.color_management import srgb


@lru_cache(maxsize=3)
def session(path):
    try:
        import onnxruntime as ort
    except ImportError as exc:
        raise RuntimeError("Install requirements-neural.txt") from exc
    if not Path(path).is_file():
        raise FileNotFoundError(f"Missing ONNX weights: {path}")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return ort.InferenceSession(str(path),sess_options=options,providers=["CPUExecutionProvider"])


def original(source, output):
    if source.resolve() == output.resolve():
        raise ValueError("Choose a separate output file")
    with Image.open(source) as opened:
        return ImageOps.exif_transpose(opened)


def inference(image, model, size):
    rgb = srgb(image).convert("RGB")
    pixels = np.asarray(rgb.resize(size,Image.Resampling.BICUBIC), np.float32)/255
    pixels = (pixels-np.array([.485,.456,.406],np.float32))/np.array([.229,.224,.225],np.float32)
    runner = session(model.resolve())
    prediction = runner.run(None,{runner.get_inputs()[0].name:np.ascontiguousarray(pixels.transpose(2,0,1)[None])})[0]
    prediction = np.squeeze(prediction)
    if prediction.ndim != 2 or not np.isfinite(prediction).all():
        raise ValueError("Model did not produce a finite single-channel prediction")
    return prediction


def matte(source, output, model, label=None, background=None, material="opaque"):
    source,output,model = map(Path,(source,output,model))
    im = original(source,output)
    rgba = im.convert("RGBA")
    if im.mode == "CMYK":
        raise ValueError("Review an RGB export before computing an alpha matte")
    supplied = rgba.getchannel("A")
    initial_alpha = supplied.getextrema() != (255,255)
    if material == "transparent" and not initial_alpha:
        raise ValueError("Clear substrates require a reviewed alpha channel or the original photograph")
    if initial_alpha:
        engine = "original-alpha"
        alpha = np.asarray(supplied).copy()
    else:
        logits = inference(im,model,(1024,1024))
        probabilities = 1/(1+np.exp(-np.clip(logits,-45,45)))
        coarse = cv2.resize(probabilities.astype(np.float32),im.size,interpolation=cv2.INTER_LINEAR)
        coarse = np.uint8(np.clip((coarse-.035)/.93,0,1)*255)
        guided = guided_filter_refine(np.asarray(rgba)[:,:,:3],coarse,radius=7)
        alpha = np.where((coarse>12)&(coarse<243),guided,coarse).astype(np.uint8)
        engine = "BiRefNet Lite + guided edge refinement"
    pixels = np.array(rgba)
    if background is not None and not initial_alpha:
        # Transparent results over the assumed uniform photographed backdrop.
        # Estimate foreground color from C = aF + (1-a)B only at uncertain edges.
        edge = (alpha>45)&(alpha<245)
        amount = alpha[edge,None]/255
        recovered = (pixels[edge,:3]-(1-amount)*np.asarray(background)[None,:])/amount
        pixels[edge,:3] = np.uint8(np.clip(recovered,0,255))
    pixels[:,:,3] = alpha
    if label:
        x0,y0,x1,y1 = label
        if not (0<=x0<x1<=im.width and 0<=y0<y1<=im.height):
            raise ValueError("Invalid source label box")
        pixels[y0:y1,x0:x1] = np.asarray(rgba)[y0:y1,x0:x1]
    result = Image.fromarray(pixels)
    if not result.getchannel("A").getbbox():
        raise ValueError("Neural prediction did not isolate a foreground")
    output.parent.mkdir(parents=True,exist_ok=True)
    result.save(output,icc_profile=im.info.get("icc_profile") if im.mode in ("RGB","RGBA","P") else None)
    return {"status":"REVIEW_REQUIRED","engine":engine,"source_sha256":hash_file(source),
            "candidate_sha256":hash_file(output), "label_box":label,"candidate_crop":[0,0,*im.size],
            "model_sha256":hash_file(model) if not initial_alpha else None}


def depth(source, output, model):
    source,output,model = map(Path,(source,output,model))
    im = original(source,output)
    shape = tuple(max(14,round(side * 518/min(im.size)/14)*14) for side in im.size)
    if max(shape)>896:
        shape = tuple(max(14,round(side * 896/max(im.size)/14)*14) for side in im.size)
    values = inference(im,model,shape)
    values = cv2.resize(values,im.size,interpolation=cv2.INTER_CUBIC)
    lo,hi = np.percentile(values,(1,99))
    scaled = (values-lo)/max(float(hi-lo),1e-8)
    output.parent.mkdir(parents=True,exist_ok=True)
    Image.fromarray(np.uint16(np.clip(scaled,0,1)*65535)).save(output)
    return {"status":"RELATIVE_DEPTH_REVIEW","engine":"Depth Anything V2 Small",
            "model_sha256":hash_file(model),"higher_is_nearer":True}
