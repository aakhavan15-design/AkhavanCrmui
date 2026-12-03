"""Independently rasterize the CMYK PDF with Ghostscript and scan every pixel."""
import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from advanced.color_management import estimate_tac, find_fogra39


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf",type=Path)
    parser.add_argument("report",type=Path)
    parser.add_argument("--gs",default=shutil.which("gs") or shutil.which("gswin64c"))
    args = parser.parse_args()
    if not args.gs:
        parser.error("Provide the installed Ghostscript executable with --gs")
    profile = find_fogra39()
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([args.gs,"-q","-dBATCH","-dNOPAUSE","-dSAFER","-sDEVICE=tiff32nc",
                        "-r300",f"-sOutputICCProfile={profile}",f"-sDefaultCMYKProfile={profile}",
                        f"-sOutputFile={Path(tmp)/'page-%04d.tif'}",str(args.pdf.resolve())],check=True)
        reports = []
        for i,file in enumerate(sorted(Path(tmp).glob("*.tif")),1):
            with Image.open(file) as im:
                reports.append({"page":i,**estimate_tac(im)})
    valid = bool(reports) and all(p["status"]=="OK" for p in reports)
    args.report.write_text(json.dumps({"ghostscript_pass":valid,"ppi":300,"pages":reports},indent=2)+"\n",encoding="utf-8")
    return not valid


if __name__ == "__main__":
    raise SystemExit(main())
