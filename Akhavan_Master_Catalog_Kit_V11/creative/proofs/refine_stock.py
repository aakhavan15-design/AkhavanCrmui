"""Reproduce the reviewed proof-only alpha refinement from existing approved mattes."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageChops

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from catalog import inventory

# These source-pixel bounds were set by inspecting each stock photo's horizon.
# The selective records retain the colored pouch edge above the gray ellipse.
BASES={"CHA-0051":(1826,False),"CHA-0125":(1834,False),"CHA-0112":(1812,True),
       "CHA-0113":(1812,True),"CHA-0098":(1813,True),"CHA-0099":(1812,True)}


def run(manifest):
    root=manifest.parent
    data=json.loads(manifest.read_text(encoding="utf-8"))
    for row in data["products"]:
        if row["id"] not in BASES:
            continue
        top,selective=BASES[row["id"]]
        source=root/row.get("base_approved_image",row["image"])
        approved=row.get("base_approved_sha256",row["approved_sha256"])
        if inventory.hash_file(source)!=approved:
            raise ValueError(f"{row['id']}: pre-refinement stock hash mismatch")
        with Image.open(source) as opened:
            raw=opened.convert("RGBA")
            profile=opened.info.get("icc_profile")
        mask=np.full((raw.height,raw.width),255,dtype=np.uint8)
        if selective:
            pixels=np.asarray(raw)[top:,:,:3].astype(np.float32)
            chroma=np.ptp(pixels,axis=2)
            matte=np.clip((chroma-8)/9,0,1)
            matte=np.maximum(matte,np.clip((151-pixels.max(axis=2))/33,0,1))
            mask[top:]=np.uint8(matte*255)
        else:
            mask[top:]=0
        mask_path=root/"stock"/f"{row['id']}-contact-mask.png"
        Image.fromarray(mask).save(mask_path,optimize=True)
        raw.putalpha(ImageChops.multiply(raw.getchannel("A"),Image.fromarray(mask)))
        original=inventory.exif_image(root/row["source"])
        if not inventory.protected_pixels(original,raw,row["label_box"],row["candidate_crop"]):
            raise ValueError(f"{row['id']}: registered label moved during refinement")
        target=root/"stock"/f"{row['id']}-studio.png"
        raw.save(target,icc_profile=profile,optimize=True)
        row.update(image=target.relative_to(root).as_posix(),approved_sha256=inventory.hash_file(target),
                   base_approved_image=source.relative_to(root).as_posix(),base_approved_sha256=approved,
                   contact_mask=mask_path.relative_to(root).as_posix(),
                   contact_mask_sha256=inventory.hash_file(mask_path))
    manifest.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory",type=Path)
    run(parser.parse_args().inventory.resolve())
