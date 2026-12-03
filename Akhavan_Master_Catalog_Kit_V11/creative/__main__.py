"""Command line entry point for editable, provider-independent art direction."""
import argparse
import json
from pathlib import Path

from catalog.edition import write_json

from . import assembly, export, inputs, lighting, policy, scene


def checked(path, products, library):
    design=inputs.read(path,"scene")
    return (design,*scene.validate(design,products,library))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="action",required=True)
    for action,document in (("render","scene"),("edition","edition")):
        command=commands.add_parser(action)
        command.add_argument(document,type=Path)
        command.add_argument("--inventory",required=True,type=Path)
        command.add_argument("--library",required=True,type=Path)
        if action=="render":
            command.add_argument("--output",required=True,type=Path)
            command.add_argument("--chromium")
        else:
            command.add_argument("--output",type=Path,help="Render and assemble the reconciled edition")
            command.add_argument("--chromium")
            command.add_argument("--opening-rgb",type=Path)
            command.add_argument("--opening-cmyk",type=Path)
        command.add_argument("--cmyk",action="store_true",help="Render a structurally preflighted CMYK candidate")
    request=commands.add_parser("request",help="Write the brief for a designer or ingredient-only provider")
    request.add_argument("--inventory",required=True,type=Path)
    request.add_argument("--skus",nargs="+",required=True)
    request.add_argument("--brief",default="")
    request.add_argument("--output",required=True,type=Path)
    review=commands.add_parser("review",help="Verify artistic review bound to the exact rendered proof")
    review.add_argument("technicals",type=Path)
    review.add_argument("decisions",type=Path)
    a=parser.parse_args()
    try:
        if a.action=="review":
            read=lambda p:json.loads(p.read_text(encoding="utf-8-sig"))
            if not export.verify_review(read(a.technicals),read(a.decisions)):
                parser.exit(1,"Art direction changes required; review findings remain open.\n")
            print("Visual review accepted for this exact proof; printer approval still required.")
            return
        products=inputs.product_inventory(a.inventory)
        if a.action=="request":
            selected=[products[id] for id in a.skus]
            write_json(a.output,lighting.design_request(selected,a.brief))
            return
        library=inputs.library(a.library)
        if a.action=="edition":
            edition=inputs.read(a.edition,"edition")
            listed=set(edition["approved"])|set(edition.get("excluded",{}))
            if listed!=set(products):
                raise ValueError(f"Edition inventory reconciliation differs: {sorted(listed^set(products))}")
            checked_scenes=[checked(a.edition.parent/item,products,library) for item in edition["scenes"]]
            rows=[page for _,_,pages,_ in checked_scenes for page in pages]
            result=policy.validate_edition(edition,rows)
            if a.output:
                binding={d.get("binding_mm",6) for d,_,_,_ in checked_scenes}
                if len(binding)!=1:
                    raise ValueError("Use one binding clearance for the entire printed edition")
                bundles=[]
                for design,layers,pages,notes in checked_scenes:
                    folder=a.output/f"page-{pages[0]['number']:03d}"
                    export.make_bundle(design,layers,pages,notes,library,folder,a.chromium,a.cmyk)
                    bundles.append((folder,len(pages)))
                assembly.export_book(bundles,result,a.output,binding.pop(),a.opening_rgb,a.opening_cmyk,a.cmyk)
            print(json.dumps(result,ensure_ascii=False,indent=2))
            return
        result=export.make_bundle(*checked(a.scene,products,library),library,a.output,a.chromium,a.cmyk)
        print(f"{len(result['pages'])} checked page(s), {len(result['heroes'])} hero(s); artistic review pending.")
    except (ValueError,OSError,KeyError) as error:
        parser.exit(1,f"{error}\n")


if __name__=="__main__":
    main()
