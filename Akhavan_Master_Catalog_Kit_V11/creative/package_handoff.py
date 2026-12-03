"""Package rendered SVG proofs with deduplicated full-resolution editable layers."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image

KIT=Path(__file__).resolve().parents[1]
SVG="{http://www.w3.org/2000/svg}"


def package(renders,output):
    assets=set()
    with ZipFile(output,"w",compression=ZIP_DEFLATED,compresslevel=5) as archive:
        def add(name,data):
            entry=ZipInfo(str(name))
            entry.compress_type=ZIP_DEFLATED
            archive.writestr(entry,data)
        for file in ("CATALOG_RULES.md","CREATIVE_DESIGNER_GUIDE.md"):
            add(file,(KIT/file).read_bytes())
        add("START_HERE.txt",(
            "Open a proof's editable.svg in Inkscape and keep the assets folder with it. Install the "
            "included Vazirmatn UI fonts. The preview JPEG records its reviewed appearance. "
            "The SVG layers are editable at original resolution. Move the related shadow "
            "layer with the object or edit the JSON and render from the canonical V11 kit. "
            "Original registered inventory, approved mattes, provenance, assembly tooling and "
            "preflight are in the akhavan-final-commercial-catalog branch under the V11 kit.\n"
            "https://github.com/aakhavan15-design/AkhavanCrmui/tree/akhavan-final-commercial-catalog/Akhavan_Master_Catalog_Kit_V11\n"
            "Proof artwork uses original commercial product assets, controlled ingredients and rendered set pieces. "
            "Read the owner rules and artist review notes before using these proofs in a new edition.\n").encode())
        for file in sorted((KIT/"creative/schemas").glob("*.json")):
            add("schemas/"+file.name,file.read_bytes())
        for file in sorted((KIT/"fonts/reference").glob("*")):
            if file.suffix.lower()==".ttf" or "OFL" in file.name:
                add("fonts/"+file.name,file.read_bytes())
        ET.register_namespace("","http://www.w3.org/2000/svg")
        ET.register_namespace("inkscape","http://www.inkscape.org/namespaces/inkscape")
        for folder in sorted(renders):
            name=folder.name
            svg=ET.parse(folder/"editable.svg")
            for image in svg.iter(SVG+"image"):
                file=folder/image.attrib["href"]
                raw=file.read_bytes()
                id=sha256(raw).hexdigest()+file.suffix.lower()
                if id not in assets:
                    add("assets/"+id,raw)
                    assets.add(id)
                image.set("href","../assets/"+id)
            add(f"{name}/editable.svg",ET.tostring(svg.getroot(),encoding="utf-8",xml_declaration=True))
            add(f"{name}/scene.json",(folder/"scene.json").read_bytes())
            with Image.open(folder/"preview.png") as preview:
                buffer=BytesIO()
                preview.thumbnail((1650,1200))
                preview.convert("RGB").save(buffer,format="JPEG",quality=90,optimize=True)
                add(f"{name}/preview.jpg",buffer.getvalue())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("renders",type=Path,nargs="+")
    args=parser.parse_args()
    package(args.renders,args.output)
