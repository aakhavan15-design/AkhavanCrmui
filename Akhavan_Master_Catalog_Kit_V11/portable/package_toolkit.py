"""Build the offline toolkit from Canonical V11, reusing one verified HDRI render."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageChops, ImageDraw, ImageOps

from .compose import ICC, render

KIT=Path(__file__).resolve().parents[1]
SKUS=("IST-0223","CHA-0051","CHA-0125","CHA-0112","CHA-0113","CHA-0098","CHA-0099","KAD-0246","KAD-0249")


def write(path,payload):
    path.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


def stage(root,studio):
    library={}
    directory=root/"images"
    directory.mkdir()
    def register(id,role,img,**metadata):
        target=directory/f"{id}.png"
        img.save(target,icc_profile=ICC,optimize=True)
        library[id]={"kind":role,"image":target.relative_to(root).as_posix(),
                     "sha256":sha256(target.read_bytes()).hexdigest(),**metadata}
        return target

    def crop(im):
        return im.crop(im.getchannel("A").point(lambda x:255 if x>=12 else 0).getbbox())

    stock=KIT/"creative/proofs"
    # The same inventory gate as Full validates source hash, derivative hash,
    # label RGB/ICC registration and approved identity before packaging.
    from creative.inputs import product_inventory
    from creative.scene import rgba
    products=product_inventory(stock/"inventory.json")
    for sku in SKUS:
        item=products[sku]
        image=rgba(item["asset"])
        bounds=image.getchannel("A").point(lambda x:255 if x>=12 else 0).getbbox()
        layer=image.crop(bounds)
        labels=item.get("label_box")
        if labels is not None:
            l,t,r,b=labels
            dx,dy,*_=item["candidate_crop"]
            norm=[(l-dx-bounds[0])/layer.width,(t-dy-bounds[1])/layer.height,
                  (r-dx-bounds[0])/layer.width,(b-dy-bounds[1])/layer.height]
        else:
            norm=[.18,.27,.85,.82]
        register(sku,"product",layer,native_px=list(item.get("native_pixels",item["source_size"])),
                      ingredients=list(item["ingredients"]) if item.get("ingredient_evidence") else [],
                      name_fa=item.get("name_fa"),source_sha256=item["source_sha256"],
                      derivative_sha256=item["digest"],label_box=norm,
                      rights="Approved Akhavan commercial stock for this catalog")
        if item.get("contact_mask"):
            with Image.open(item["contact_mask"]) as source:
                target=root/"images"/f"{sku}-contact-mask.png"
                source.crop(bounds).save(target,optimize=True)
            data=library[sku]
            # For source evidence. The loaded matte already has the mask applied.
            data["applied_contact_mask"]=target.relative_to(root).as_posix()
        if sku=="IST-0223":
            reflected=ImageOps.flip(layer)
            depth=round(reflected.height*.24)
            reflected=reflected.crop((0,0,reflected.width,depth))
            opacity=Image.linear_gradient("L").rotate(180).resize(reflected.size).point(lambda x:round(x*.24))
            reflected.putalpha(ImageChops.multiply(reflected.getchannel("A"),opacity))
            register("peach-mirror","reflection",reflected,
                     source="Optional reflected silhouette of the verified ISTAK photo for polished receiving surfaces")
    props=KIT/"creative/props"
    for id in ("peach","cinnamon","coffee","chickpea","red-kidney-beans","pinto-beans"):
        path=(props if id in {"peach","cinnamon"} else KIT/"benchmarks/props")/f"{id}.png"
        with Image.open(path) as image:
            register(id,"ingredient",crop(image.convert("RGBA")),ingredient=id.replace("-"," "),
                     source="Existing AKHAVAN ingredient-only generated artwork",rights="For approved Akhavan catalog use")
    with Image.open(KIT/"assets/ak_fa_br.png") as logo:
        register("ak-fa","brand",crop(logo.convert("RGBA")),source="Approved AKHAVAN Persian identity")
    with Image.open(studio) as plate:
        register("softbox-platform","surface",crop(plate.convert("RGBA")),
                 source="Blender Cycles with Studio Small 03 (Poly Haven) and Paper001 (ambientCG, CC0)")
    size=800
    for name in ("ring","bubble","glint"):
        overlay=Image.new("RGBA",(size,size))
        draw=ImageDraw.Draw(overlay)
        if name=="ring":
            draw.ellipse((26,26,size-27,size-27),outline=(213,176,112,175),width=6)
        elif name=="bubble":
            draw.ellipse((31,31,size-32,size-32),outline=(145,197,213,170),width=8)
            draw.arc((63,63,size-64,size-64),195,260,fill=(229,248,255,225),width=15)
        else:
            draw.polygon(((400,70),(429,367),(730,400),(429,429),(400,730),(370,429),(70,400),(370,367)),
                         fill=(249,216,160,197))
        register(name,"overlay",overlay,source="Original vector-style decorative accent, use selectively")
    # Use the same directional ground-shadow primitive as the Full engine.
    from creative.rendering import surface_contact
    with Image.open(directory/"softbox-platform.png") as plate:
        shadow,_=surface_contact(plate,(0,0),12.28,{"strength":0.83})
    register("platform-ground","shadow",shadow,source="Contact derived from the ray-traced platform silhouette")
    write(root/"library.json",library)
    return library


def peach_scene():
    def layer(id,x,y,h,**extras):
        return {"asset":id,"placement_mm":[x,y,h],**extras}
    def text(value,x,y,w,h,size,weight=700,dir="rtl",**extras):
        return {"value":value,"box_mm":[x,y,w,h],"size_pt":size,"weight":weight,"dir":dir,**extras}
    # The product leads, the fruit crosses the lower contour, and the receiving
    # surface is a transparent set piece on a continuous white substrate.
    return {"title":"ISTAK | نوشیدنی هلو","pages":[{"number":4,"layers":[
        layer("ak-fa",128,15,7),
        layer("platform-ground",34,149,23),
        layer("softbox-platform",36,151,20),
        layer("IST-0223",93,81,77),
        layer("peach",55,131,28,target="IST-0223"),
    ],"text":[
        text("نوشیدنی هلو",24,28,125,21,32,900),
        text("ایستک · نوشیدنی میوه‌ای",34,52,115,9,10,500),
        text("نوشیدنی هلو",77,186,66,8,11),
        text("IST-0223",77,197,66,6,8,500,"ltr",sku="IST-0223"),
        text("ISTAK  /  AKHAVAN",18,221,90,6,8,700,"ltr"),
        text("۰۴",125,220,18,8,9),
    ]}]}


def package(output,studio):
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)
        stage(root,studio)
        for file in ("KIT_README.md","LICENSES.md"):
            shutil.copyfile(KIT/file,root/file)
        shutil.copytree(KIT/"fonts/reference",root/"fonts")
        shutil.copytree(KIT/"portable",root/"portable",
                        ignore=shutil.ignore_patterns("__pycache__","package_toolkit.py"))
        shutil.copyfile(KIT/"references/AKHAVAN_REFERENCE_BOARD.webp",root/"reference-board.webp")
        write(root/"peach.json",peach_scene())
        render(root/"peach.json",root/"library.json",root/"fonts",root/"output")
        # A one-page group and its split page contain the same artwork. Keep
        # only group.pdf in this example archive; future renders export both.
        shutil.rmtree(root/"output/pages")
        output.mkdir(parents=True,exist_ok=True)
        for file in ("group.pdf","page-004-preview.png"):
            shutil.copyfile(root/"output"/file,output/file)
        release=output/"AKHAVAN_CLAUDE_GRAPHICS_TOOLKIT.zip"
        with ZipFile(release,"w",compression=ZIP_DEFLATED,compresslevel=5) as zip:
            for file in sorted(root.rglob("*")):
                if file.is_file():
                    zip.write(file,file.relative_to(root))
        with ZipFile(release) as zip:
            damaged=zip.testzip()
            if damaged:
                raise ValueError(f"Bad ZIP member {damaged}")
        return release


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("studio",type=Path,help="Rendered transparent Cycles softbox set")
    cli.add_argument("output",type=Path)
    args=cli.parse_args()
    print(package(args.output,args.studio))
