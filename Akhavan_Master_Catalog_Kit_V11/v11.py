"""Akhavan V11 editorial catalog commands."""
import argparse
import json
import sys
from pathlib import Path

from catalog.edition import write_json
from catalog.inventory import hash_file
from editorial import critic, imports
from editorial import book,intelligence


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="action",required=True)
    build=subs.add_parser("build")
    build.add_argument("manifest",type=Path)
    build.add_argument("output",type=Path)
    build.add_argument("--mode",choices=book.BUDGETS,default="final")
    build.add_argument("--chromium")
    build.add_argument("--cmyk",action="store_true")
    build.add_argument("--supplier")
    build.add_argument("--spread",type=int)
    build.add_argument("--resume",action="store_true")
    archive=subs.add_parser("archive")
    archive.add_argument("root",type=Path)
    archive.add_argument("report",type=Path)
    archive.add_argument("--extract-to",type=Path)
    review=subs.add_parser("review")
    review.add_argument("pdf",type=Path)
    review.add_argument("review",type=Path)
    evidence=subs.add_parser("ocr")
    evidence.add_argument("source",type=Path)
    evidence.add_argument("--lang",default="eng")
    a=parser.parse_args()
    if a.action=="build":
        r=book.run(a.manifest,a.output,a.mode,a.chromium,a.cmyk,a.supplier,a.resume,a.spread)
        print(json.dumps({"pages":len(r["pages"]),"status":r["status"],"output":str(a.output)},indent=2))
    elif a.action=="archive":
        root=imports.extract_zip(a.root,a.extract_to) if a.extract_to else a.root
        write_json(a.report,imports.discover(root))
    elif a.action=="review":
        record=json.loads(a.review.read_text(encoding="utf-8"))
        print(json.dumps(critic.verify_human_review(record,hash_file(a.pdf)),indent=2))
    else:
        print(intelligence.ocr(a.source,a.lang))


if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError,RuntimeError) as error:
        print(f"Akhavan V11: {error}",file=sys.stderr)
        raise SystemExit(1) from error
