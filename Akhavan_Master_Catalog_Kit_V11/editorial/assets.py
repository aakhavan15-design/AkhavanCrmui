"""Reproducible source-bound candidate mattes and licensed scene props."""
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageFilter

from advanced.color_management import srgb
from catalog import inventory


def white_matte(source, path, single_opaque_pouch=False):
    """Remove only a connected pale backdrop. Keep enclosed label and highlight pixels."""
    im=inventory.exif_image(source)
    raw=im.convert("RGBA")
    if raw.getchannel("A").getextrema()[0]<255:
        return None
    if im.mode not in ("RGB","RGBA"):
        return None
    rgb=np.asarray(raw)[:,:,:3]
    height,width=rgb.shape[:2]
    frame=np.concatenate([rgb[:5].reshape(-1,3),rgb[-5:].reshape(-1,3),rgb[:,:5].reshape(-1,3),rgb[:,-5:].reshape(-1,3)])
    background=np.median(frame,axis=0)
    if background.min()<215 or np.median(frame.min(axis=1))<210 or np.ptp(background)>23:
        return None
    light=np.min(rgb,axis=2)
    chroma=np.ptp(rgb,axis=2)
    pale=np.uint8((light>=max(214,background.min()-29)) & (chroma<max(21,np.ptp(background)+15)))
    _,labels=cv2.connectedComponents(pale,connectivity=8)
    outside=np.unique(np.r_[labels[0],labels[-1],labels[:,0],labels[:,-1]])
    outside=outside[outside!=0]
    fg=np.uint8(~np.isin(labels,outside))*255
    # Ignore tiny disconnected texture specks while keeping real sachets or attached artwork.
    total,objects,statistics,_=cv2.connectedComponentsWithStats(fg,connectivity=8)
    major=max(statistics[1:,cv2.CC_STAT_AREA],default=0)
    if major < width*height*.035:
        return None
    kept=np.where(statistics[:,cv2.CC_STAT_AREA]>=max(40,major*.014))[0]
    mask=np.uint8(np.isin(objects,kept[kept!=0]))*255
    if single_opaque_pouch:
        # The identified single pouch may have a white printed face. Enclose its
        # connected footprint, rather than treating those interior pixels as backdrop.
        for row in mask:
            cols=np.flatnonzero(row)
            if cols.size>5:
                row[cols[0]:cols[-1]+1]=255
    alpha=Image.fromarray(mask).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(.62))
    copy=raw.copy()
    copy.putalpha(alpha)
    bbox=alpha.point(lambda v:255 if v>80 else 0).getbbox()
    if not bbox:
        return None
    left,top,right,bottom=bbox
    if (right-left)*(bottom-top)>width*height*.96:
        return None
    # A registered center patch stays byte-identical; human review covers the full outline.
    label=(round(left+(right-left)*.29),round(top+(bottom-top)*.34),
           round(left+(right-left)*.71),round(top+(bottom-top)*.67))
    copy.paste(raw.crop(label),label)
    path.parent.mkdir(parents=True,exist_ok=True)
    copy.save(path,icc_profile=im.info.get("icc_profile"))
    return {"label_box":label,"candidate_crop":[0,0,width,height],"method":"border-connected pale backdrop"}


def asset_library(path):
    if path is None:
        return {}
    path=Path(path).resolve()
    entries=json.loads(path.read_text(encoding="utf-8"))
    seen={}
    for entry in entries:
        for field in ("ingredient","source","rights","sha256","image","category"):
            if not entry.get(field):
                raise ValueError(f"Scene asset missing {field}")
        if not entry.get("reviewed"):
            continue
        file=inventory.file_at(path.parent,entry["image"])
        if inventory.hash_file(file)!=entry["sha256"]:
            raise ValueError(f"Scene asset hash changed: {file.name}")
        with Image.open(file) as im:
            if "A" not in im.getbands() or im.getchannel("A").getbbox() is None:
                raise ValueError(f"Scene prop requires a valid alpha channel: {file.name}")
            data={**entry,"asset":file,"pixels":im.size,"icc":bool(im.info.get("icc_profile"))}
        seen.setdefault(entry["ingredient"].casefold(),[]).append(data)
    return seen


def cache_id(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,default=str).encode()).hexdigest()
