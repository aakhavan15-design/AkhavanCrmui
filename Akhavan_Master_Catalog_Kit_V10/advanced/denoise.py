"""Standalone Open Image Denoise fallback for Cycles builds without OIDN."""
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image


def denoise(source, output, executable="oidnDenoise"):
    binary = shutil.which(executable)
    if not binary:
        raise RuntimeError("Install Open Image Denoise and pass the oidnDenoise executable")
    source, output = Path(source).resolve(), Path(output).resolve()
    if source == output:
        raise ValueError("Keep the original render")
    output.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as image, tempfile.TemporaryDirectory() as tmp:
        rgb = np.asarray(image.convert("RGB"), dtype="<f4")/255
        data = Path(tmp)/"source.pfm"
        filtered = Path(tmp)/"denoised.pfm"
        with data.open("wb") as file:
            file.write(f"PF\n{image.width} {image.height}\n-1.0\n".encode())
            file.write(rgb[::-1].tobytes())
        subprocess.run([binary,"--device","cpu","--ldr",str(data),"--srgb",
                        "--threads","2","--output",str(filtered)],check=True)
        with filtered.open("rb") as file:
            kind,size,scale = file.readline().strip(),file.readline().split(),float(file.readline())
            if kind != b"PF" or list(map(int,size)) != list(image.size):
                raise ValueError("Unexpected denoiser output")
            array = np.frombuffer(file.read(),dtype="<f4" if scale<0 else ">f4")
        out = Image.fromarray(np.uint8(np.rint(np.clip(array.reshape(rgb.shape)[::-1],0,1)*255)))
        if "A" in image.getbands():
            out.putalpha(image.getchannel("A"))
        out.save(output,icc_profile=image.info.get("icc_profile"))
