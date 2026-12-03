"""Write checked, nested full and portable V11 distribution archives."""
import argparse
import hashlib
import zipfile
from pathlib import Path


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file,"sha256").hexdigest()


def package(root,destination,lite):
    label="LITE" if lite else "FULL"
    name=f"Akhavan_Master_Catalog_Kit_V11_{label}.zip"
    target=destination/name
    rootname="Akhavan_Master_Catalog_Kit_V11"
    excluded={"__pycache__",".venv","output","models",".akhavan-cache",".git"}
    paths=[]
    for p in sorted(root.rglob("*")):
        relative=p.relative_to(root)
        if not p.is_file() or any(piece in excluded for piece in relative.parts) or p.suffix in {".pyc",".pyo"}:
            continue
        if lite and relative.parts[:2] in (("benchmarks","proofs"),("demos","v10")):
            continue
        paths.append(p)
    manifest="".join(f"{digest(p)}  {p.relative_to(root).as_posix()}\n" for p in paths)
    staged=target.with_suffix(".partial")
    with zipfile.ZipFile(staged,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in paths:
            z.write(p,f"{rootname}/{p.relative_to(root).as_posix()}")
        z.writestr(f"{rootname}/SHA256SUMS.txt",manifest)
    with zipfile.ZipFile(staged) as z:
        if z.testzip():
            raise ValueError(f"{name}: damaged entry")
        for p in paths:
            received=hashlib.sha256(z.read(f"{rootname}/{p.relative_to(root).as_posix()}")).hexdigest()
            if received!=digest(p):
                raise ValueError(f"{name}: checksum mismatch for {p.name}")
    staged.replace(target)
    return target


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination",type=Path)
    a=parser.parse_args()
    a.destination.mkdir(parents=True,exist_ok=True)
    kit=Path(__file__).resolve().parents[1]
    result=[package(kit,a.destination,lite) for lite in (False,True)]
    lines=[f"{digest(p)}  {p.name}" for p in result]
    (a.destination/"SHA256SUMS.txt").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print("\n".join(lines))
