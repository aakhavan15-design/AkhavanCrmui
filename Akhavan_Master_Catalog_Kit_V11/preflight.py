"""Structural preflight for controlled CMYK catalog PDFs. No PDF/X claim."""
import argparse
import hashlib
import io
import json
from pathlib import Path

import fitz
import pikepdf
from PIL import ImageCms

from advanced.color_management import estimate_tac
from post_cmyk import MEDIA, MM


def inspect(path, binding=6, first_left=False, bleed_art_pages=()):
    report = {"file": str(path), "pages": [], "errors": [], "warnings": [],
              "status": "FAILED", "pdfx_validated": False}
    errors = report["errors"]
    bleed_art_pages=set(bleed_art_pages)
    with fitz.open(path) as doc, pikepdf.open(path) as pdf:
        if not len(doc):
            errors.append("No pages")
        intents = pdf.Root.get("/OutputIntents", [])
        if len(intents) != 1:
            errors.append("Exactly one output intent required")
        else:
            intent = intents[0]
            profile = intent.get("/DestOutputProfile")
            if not isinstance(profile, pikepdf.Stream) or profile.get("/N") != 4:
                errors.append("Four-channel ICC output profile required")
            else:
                try:
                    raw = profile.read_bytes()
                    desc = ImageCms.getProfileDescription(io.BytesIO(raw)).strip()
                    report["output_intent"] = {"description": desc, "sha256": hashlib.sha256(raw).hexdigest()}
                    if desc != "ISO Coated v2 300% (ECI)" or str(intent.get("/OutputConditionIdentifier")) != "FOGRA39":
                        errors.append("Incorrect FOGRA39 output intent")
                except (ValueError, OSError, TypeError) as exc:
                    errors.append(f"Invalid ICC: {exc}")
        seen = set()
        fonts = set()
        max_tac = 0.0

        def walk(container, resources, index):
            nonlocal max_tac
            fills = []
            fill = None
            for instruction in pikepdf.parse_content_stream(container):
                if isinstance(instruction, pikepdf.ContentStreamInlineImage):
                    errors.append(f"Page {index}: inline image")
                    continue
                op = str(instruction.operator)
                if op == "q":
                    fills.append(fill)
                elif op == "Q":
                    fill = fills.pop() if fills else None
                elif op == "k":
                    fill = tuple(float(v) for v in instruction.operands)
                elif op in {"Tj","TJ","'","\""} and fill != (0,0,0,1):
                    errors.append(f"Page {index}: text does not use explicit K100 fill")
                if op in {"rg", "RG", "g", "G", "cs", "CS", "sc", "SC", "scn", "SCN", "sh"}:
                    errors.append(f"Page {index}: unexpected color operator {op}")
                if op in {"k", "K"}:
                    tac = round(sum(float(v) for v in instruction.operands)*100, 4)
                    max_tac = max(max_tac, tac)
                    if tac > 300:
                        errors.append(f"Page {index}: vector TAC {tac}%")
            for _, font in resources.get("/Font", {}).items():
                descriptor = font.get("/DescendantFonts", [font])[0].get("/FontDescriptor")
                name = str(font.get("/BaseFont", "unknown"))
                if not descriptor or not any(isinstance(descriptor.get(k), pikepdf.Stream) for k in ("/FontFile", "/FontFile2", "/FontFile3")):
                    errors.append(f"Page {index}: unembedded font {name}")
                else:
                    fonts.add(name)
            for _, xobj in resources.get("/XObject", {}).items():
                if xobj.objgen in seen:
                    continue
                seen.add(xobj.objgen)
                if xobj.get("/Subtype") == pikepdf.Name.Form:
                    walk(xobj, xobj.get("/Resources", resources), index)
                elif xobj.get("/Subtype") == pikepdf.Name.Image:
                    if xobj.get("/ColorSpace") != pikepdf.Name.DeviceCMYK or any(k in xobj for k in ("/SMask", "/Mask")):
                        errors.append(f"Page {index}: image color space or transparency")
                    else:
                        with pikepdf.PdfImage(xobj).as_pil_image() as image:
                            tac = estimate_tac(image)
                        max_tac = max(max_tac, tac["max_tac"])
                        if tac["status"] != "OK":
                            errors.append(f"Page {index}: image TAC {tac['max_tac']}%")

        for i, (page, raw_page) in enumerate(zip(doc, pdf.pages), 1):
            for key, expected in {
                "/MediaBox": [0, 0, *MEDIA], "/BleedBox": [0, 0, *MEDIA],
                "/TrimBox": [3 * MM, 3 * MM, 173 * MM, 243 * MM],
            }.items():
                actual = raw_page.obj.get(key, [])
                if len(actual) != 4 or max(abs(float(a)-b) for a,b in zip(actual,expected)) > .025:
                    errors.append(f"Page {i}: invalid {key}")
            if page.rotation:
                errors.append(f"Page {i}: page is rotated")
            inside_left = bool(i%2) != first_left
            left,right = (13+binding,13) if inside_left else (13,13+binding)
            tolerance = .75  # sub-point Chromium quantization
            safe = fitz.Rect(left*MM-tolerance,13*MM-tolerance,
                             (176-right)*MM+tolerance,233*MM+tolerance)
            ppis = []
            images=page.get_image_info()
            for item in images:
                rect = fitz.Rect(item["bbox"])
                ppi = min(item["width"]*72/rect.width, item["height"]*72/rect.height)
                ppis.append(round(ppi, 2))
                if ppi < 299.8:
                    errors.append(f"Page {i}: effective image resolution {ppi:.1f} PPI")
                # Authored scenes validate the critical foreground before
                # flattening it with an edge-to-edge backdrop for press.
                is_authored_plate=(i in bleed_art_pages and len(images)==1 and
                    max(abs(actual-expected) for actual,expected in zip(rect,page.rect))<=tolerance)
                if not safe.contains(rect) and not is_authored_plate:
                    errors.append(f"Page {i}: image outside the safe/binding region")
            for word in page.get_text("words"):
                if not safe.contains(fitz.Rect(word[:4])):
                    errors.append(f"Page {i}: text outside the safe/binding region")
                if "\ufffd" in word[4]:
                    errors.append(f"Page {i}: unexpected replacement character in text")
            walk(raw_page, raw_page.Resources, i)
            report["pages"].append({"page": i, "effective_ppi": ppis})
        if not fonts:
            errors.append("No embedded fonts")
        report.update(embedded_fonts=sorted(fonts), max_tac=max_tac)
    report["status"] = "PASSED_STRUCTURAL_PREFLIGHT" if not errors else "FAILED"
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--bleed-art-pages",type=int,nargs="+",default=(),
                        help="1-based PDF page indexes with a validated full-bleed artwork plate")
    args = parser.parse_args()
    result = inspect(args.pdf,bleed_art_pages=args.bleed_art_pages)
    print(json.dumps(result, indent=2))
    raise SystemExit(bool(result["errors"]))
