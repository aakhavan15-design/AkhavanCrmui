"""Convert controlled catalog RGB PDFs to unclaimed CMYK production candidates."""
import argparse
import io
import zlib
from functools import lru_cache
from pathlib import Path

import pikepdf
from pikepdf import Array, Dictionary, Name, PdfImage, String
from PIL import Image, ImageCms

from advanced.color_management import convert_to_cmyk, estimate_tac, find_fogra39

MM = 72 / 25.4
MEDIA = (176 * MM, 246 * MM)
RICH_BLACK = (.6, .4, .4, 1.0)


def process(src, dst, title="Catalogue", profile=None):
    if Path(src).resolve() == Path(dst).resolve():
        raise ValueError("Choose a separate output PDF")
    profile = Path(profile) if profile else find_fogra39()
    if not profile:
        raise FileNotFoundError("Install the ISO Coated v2 300% (ECI) ICC profile")
    if ImageCms.getProfileDescription(str(profile)).strip() != "ISO Coated v2 300% (ECI)":
        raise ValueError("Expected the printer-approved ISO Coated v2 300% (ECI) profile")
    raw_icc = profile.read_bytes()
    stats = {"images": 0, "max_tac": 0.0, "text_black": "K100", "image_tac": []}

    @lru_cache(maxsize=2048)
    def flat(rgb):
        if max(rgb) == 0:
            return (0, 0, 0, 1)
        if min(rgb) == 255:
            return (0, 0, 0, 0)
        # Named rich-black swatch in the controlled RGB template.
        if rgb == (1, 1, 1):
            return RICH_BLACK
        image, _ = convert_to_cmyk(Image.new("RGB", (1, 1), rgb), profile)
        value = image.getpixel((0, 0))
        if sum(value) > 765:
            raise ValueError(f"TAC exceeds 300% for vector color {rgb}")
        return tuple(v / 255 for v in value)

    def convert_ops(container):
        ops = []
        for instruction in pikepdf.parse_content_stream(container):
            if isinstance(instruction, pikepdf.ContentStreamInlineImage):
                raise ValueError("Inline images require an upstream PDF render with image resources")
            operator = str(instruction.operator)
            if operator in {"rg", "RG", "g", "G"}:
                rgb = tuple(round(float(value) * 255) for value in instruction.operands)
                if len(rgb) == 1:
                    rgb *= 3
                target = "k" if operator.islower() else "K"
                ops.append(pikepdf.ContentStreamInstruction(flat(rgb), pikepdf.Operator(target)))
            elif operator in {"k", "K"}:
                if sum(float(v) for v in instruction.operands) > 3:
                    raise ValueError("CMYK vector TAC exceeds 300%")
                ops.append(instruction)
            elif operator in {"cs", "CS", "sc", "SC", "scn", "SCN", "sh"}:
                raise ValueError(f"Unsupported PDF color operation {operator}. Flatten the artwork in RGB upstream.")
            else:
                ops.append(instruction)
        return pikepdf.unparse_content_stream(ops)

    with pikepdf.open(src) as pdf:
        icc = pdf.make_stream(raw_icc)
        icc.N = 4
        seen = set()

        def convert_resources(resources):
            for _, image in resources.get("/XObject", {}).items():
                if image.objgen in seen:
                    continue
                seen.add(image.objgen)
                if image.get("/Subtype") == Name.Form:
                    if "/Group" in image:
                        raise ValueError("Flatten transparency groups in source artwork")
                    image.write(convert_ops(image))
                    convert_resources(image.get("/Resources", resources))
                    continue
                if image.get("/Subtype") != Name.Image or image.get("/ImageMask", False):
                    continue
                if any(key in image for key in ("/SMask", "/Mask")):
                    raise ValueError("Flatten images onto their reviewed backgrounds upstream")
                space = image.get("/ColorSpace")
                with PdfImage(image).as_pil_image() as decoded:
                    if isinstance(space, Array) and space[0] == Name.ICCBased:
                        decoded.info["icc_profile"] = space[1].read_bytes()
                    if decoded.mode == "CMYK":
                        if decoded.info.get("icc_profile") != raw_icc:
                            raise ValueError("Incoming CMYK image uses an unknown output profile")
                        converted = decoded
                    else:
                        converted, _ = convert_to_cmyk(decoded, profile)
                    tac = estimate_tac(converted)
                    if tac["status"] != "OK":
                        raise ValueError(f"Image TAC {tac['max_tac']}% exceeds 300%; inspect separation")
                    stats["images"] += 1
                    stats["max_tac"] = max(stats["max_tac"], tac["max_tac"])
                    stats["image_tac"].append(tac)
                    data = converted.tobytes()
                for key in ("/DecodeParms", "/Decode", "/Intent"):
                    if key in image:
                        del image[key]
                image.write(zlib.compress(data), filter=Name.FlateDecode)
                image.ColorSpace = Name.DeviceCMYK
                image.BitsPerComponent = 8

        for page in pdf.pages:
            measured = [float(v) for v in page.MediaBox]
            if abs(measured[2] - MEDIA[0]) > 1 or abs(measured[3] - MEDIA[1]) > 1 or measured[:2] != [0, 0]:
                raise ValueError(f"RGB page must already be 176 × 246 mm, got {measured}")
            page.MediaBox = Array([0, 0, *MEDIA])
            page.CropBox = page.MediaBox
            page.BleedBox = page.MediaBox
            page.TrimBox = Array([3 * MM, 3 * MM, 173 * MM, 243 * MM])
            page.Contents = pdf.make_stream(convert_ops(page))
            convert_resources(page.Resources)
        pdf.Root.OutputIntents = Array([Dictionary(
            Type=Name.OutputIntent, S=Name.GTS_PDFX, OutputConditionIdentifier=String("FOGRA39"),
            Info=String("ISO Coated v2 300% (ECI)"), RegistryName=String("http://www.color.org"),
            OutputCondition=String("FOGRA39 coated offset, 300% TAC"), DestOutputProfile=icc,
        )])
        pdf.docinfo["/Title"] = title
        pdf.docinfo["/Trapped"] = Name.False_
        pdf.save(dst)
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("output")
    parser.add_argument("title", nargs="?", default="Catalogue")
    parser.add_argument("--profile", type=Path)
    args = parser.parse_args()
    print(process(args.source, args.output, args.title, args.profile))
