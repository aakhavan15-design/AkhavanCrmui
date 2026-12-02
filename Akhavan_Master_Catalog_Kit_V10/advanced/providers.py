"""Build background-only briefs and import reviewed plates or use a white fallback."""
import json
import shlex
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from catalog.edition import DIRECTIONS
from catalog.inventory import hash_file


def plate(category, output, approved=None, digest=None, command=None, ingredients=()):
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    if approved:
        source = Path(approved).resolve()
        if hash_file(source) != digest:
            raise ValueError("Approved plate hash mismatch")
        with Image.open(source) as im:
            im.convert("RGB").save(output,icc_profile=im.info.get("icc_profile"))
        return {"mode":"approved plate","requires_review":True}
    if not command:
        Image.new("RGB",(1800,1200),"white").save(output)
        return {"mode":"white background for original product photos","requires_review":True}
    prompt = DIRECTIONS.get(category,"Restrained studio environment.")
    props = ", ".join(ingredients) or "No ingredients supplied. Leave the staging area clear."
    request = {"category":category,"prompt":f"{prompt} Verified props: {props}. Empty studio staging area. No products, labels, logos or text.",
               "resolution":[1800,1200]}
    with tempfile.TemporaryDirectory() as tmp:
        brief, candidate = Path(tmp)/"request.json",Path(tmp)/"plate.png"
        brief.write_text(json.dumps(request,ensure_ascii=False),encoding="utf-8")
        argv = command if isinstance(command,list) else shlex.split(command)
        subprocess.run([*argv,str(brief),str(candidate)],check=True,timeout=600)
        with Image.open(candidate) as im:
            if im.width < 1200 or im.height < 800:
                raise ValueError("Provider plate resolution too low")
            im.convert("RGB").save(output,icc_profile=im.info.get("icc_profile"))
    return {"mode":"external background candidate","sha256":hash_file(output),"requires_review":True}
