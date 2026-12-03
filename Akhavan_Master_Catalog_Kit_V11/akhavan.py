"""Akhavan V10 command-line workflow."""
import argparse
import json
import shutil
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action",required=True)
    env = commands.add_parser("verify",help="Report rendering tools and optional runtimes")
    env.add_argument("--blender",default="blender")
    intake = commands.add_parser("validate",help="Validate inventory and assets")
    intake.add_argument("manifest",type=Path)
    intake.add_argument("report",type=Path)
    build = commands.add_parser("build",help="Generate a catalog proof and optional CMYK candidate")
    build.add_argument("manifest",type=Path)
    build.add_argument("output",type=Path)
    build.add_argument("--chromium")
    build.add_argument("--cmyk",action="store_true")
    for action in ("matte","depth"):
        neural = commands.add_parser(action)
        neural.add_argument("source",type=Path)
        neural.add_argument("output",type=Path)
        neural.add_argument("model",type=Path)
        if action=="matte":
            neural.add_argument("--label",type=int,nargs=4)
            neural.add_argument("--background",type=int,nargs=3,choices=range(256),metavar="RGB")
            neural.add_argument("--transparent",action="store_true")
    derivative = commands.add_parser("enhance")
    derivative.add_argument("source",type=Path)
    derivative.add_argument("output",type=Path)
    derivative.add_argument("--scale",type=float,default=1)
    derivative.add_argument("--quad",nargs=8,type=float)
    derivative.add_argument("--sharpen",action="store_true")
    derivative.add_argument("--super-model",type=Path)
    compare = commands.add_parser("compare")
    compare.add_argument("source",type=Path)
    compare.add_argument("candidate",type=Path)
    compare.add_argument("output",type=Path)
    scene = commands.add_parser("cycles")
    scene.add_argument("spec",type=Path)
    scene.add_argument("output",type=Path)
    scene.add_argument("--blender",default="blender")
    scene.add_argument("--threads",type=int,default=8)
    clean = commands.add_parser("denoise")
    clean.add_argument("source",type=Path)
    clean.add_argument("output",type=Path)
    clean.add_argument("--oidn",default="oidnDenoise")
    plate = commands.add_parser("plate")
    plate.add_argument("category")
    plate.add_argument("output",type=Path)
    plate.add_argument("--approved",type=Path)
    plate.add_argument("--sha256")
    plate.add_argument("--command")
    plate.add_argument("--ingredient",action="append",default=[])
    args = parser.parse_args()
    action = args.action
    if action == "verify":
        from importlib.metadata import PackageNotFoundError, version
        import subprocess
        from advanced.color_management import find_fogra39
        versions = {}
        for package in ("Pillow","numpy","pikepdf","playwright","PyMuPDF","opencv-python-headless","openpyxl","onnxruntime"):
            try:
                versions[package] = version(package)
            except PackageNotFoundError:
                versions[package] = None
        blender = shutil.which(args.blender)
        result = {"python":sys.version.split()[0],"packages":versions,"blender":blender,
                  "nvidia_smi":shutil.which("nvidia-smi"),"oidn":shutil.which("oidnDenoise"),
                  "ghostscript":shutil.which("gs") or shutil.which("gswin64c"),
                  "print_profile":str(find_fogra39())}
        if blender:
            probe = subprocess.run([blender,"--version"],check=True,capture_output=True,text=True)
            result["blender_version"] = probe.stdout.splitlines()[0]
        if not find_fogra39() or any(v is None for k,v in versions.items() if k != "onnxruntime"):
            print(json.dumps(result,indent=2))
            return 1
    elif action == "validate":
        from catalog import inventory
        _,result = inventory.validate(inventory.read(args.manifest.resolve()),args.manifest.resolve().parent)
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        return int(bool(result["errors"]))
    elif action == "build":
        from catalog.edition import run
        result = run(args.manifest,args.output,args.chromium,args.cmyk)
    elif action == "cycles":
        from advanced.external import cycles
        result = {"output":str(cycles(args.spec,args.output,args.blender,args.threads))}
    elif action == "compare":
        from advanced.authenticity import compare as compare_assets
        if args.output.resolve() in (args.source.resolve(),args.candidate.resolve()):
            raise ValueError("Comparison output must use a separate path")
        result = compare_assets(args.source,args.candidate,args.output)
    elif action == "denoise":
        from advanced.denoise import denoise
        denoise(args.source,args.output,args.oidn)
        result = {"output":str(args.output)}
    elif action == "matte":
        from advanced.neural import matte
        result = matte(args.source,args.output,args.model,args.label,args.background,
                       "transparent" if args.transparent else "opaque")
    elif action == "depth":
        from advanced.neural import depth
        result = depth(args.source,args.output,args.model)
    elif action == "enhance":
        from advanced.candidates import enhance
        result = enhance(args.source,args.output,args.scale,args.quad,args.sharpen,args.super_model)
    elif action == "plate":
        from advanced.providers import plate as provide
        result = provide(args.category,args.output,args.approved,args.sha256,args.command,args.ingredient)
    print(json.dumps(result,indent=2,ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError,OSError,RuntimeError) as error:
        print(f"Akhavan: {error}",file=sys.stderr)
        raise SystemExit(1) from error
