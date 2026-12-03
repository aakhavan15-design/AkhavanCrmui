"""Read-only asset discovery and bounded ZIP intake."""
import stat
import zipfile
from pathlib import Path, PurePosixPath

from editorial.intelligence import inspect_archive

IMAGE={".jpg",".jpeg",".png",".tif",".tiff",".webp"}


def extract_zip(source,destination):
    destination=Path(destination).resolve()
    with zipfile.ZipFile(source) as archive:
        members=[info for info in archive.infolist() if not info.filename.startswith("__MACOSX/")]
        if len(members)>50000 or sum(info.file_size for info in members)>2_000_000_000:
            raise ValueError("Archive exceeds the default extraction budget")
        targets=set()
        for info in members:
            path=PurePosixPath(info.filename)
            if path.is_absolute() or "\\" in info.filename or ".." in path.parts or stat.S_ISLNK(info.external_attr>>16):
                raise ValueError("Unsafe ZIP entry")
            target=(destination/Path(*path.parts)).resolve()
            if target in targets or not target.is_relative_to(destination):
                raise ValueError("Duplicate or escaping ZIP entry")
            targets.add(target)
        destination.mkdir(parents=True,exist_ok=False)
        archive.extractall(destination,members)
    return destination


def discover(root):
    root=Path(root).resolve()
    metadata=list(root.glob("*/products.json"))
    if (root/"products.json").is_file():
        return inspect_archive(root)
    if len(metadata)==1:
        return inspect_archive(metadata[0].parent)
    return [{"path":p.relative_to(root).as_posix(),"filename":p.name,"classification":"needs verification"}
            for p in sorted(root.rglob("*")) if p.is_file() and p.suffix.lower() in IMAGE]
