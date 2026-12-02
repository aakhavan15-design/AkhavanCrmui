"""Run an isolated Blender background render and publish only verified images."""
import shutil
import subprocess
import tempfile
from pathlib import Path
from PIL import Image


def cycles(scene, output, executable="blender", threads=8):
    binary = shutil.which(executable)
    if not binary:
        raise RuntimeError("Install Blender 4.x and set its executable path")
    scene, output = Path(scene).resolve(), Path(output).resolve()
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "render.png"
        subprocess.run([binary, "-b", "-t", str(threads), "--python-exit-code", "1",
                        "-P", str(Path(__file__).with_name("cycles.py")), "--", str(scene), str(stage)], check=True)
        with Image.open(stage) as im:
            im.verify()
        stage.with_suffix(".render.json").replace(output.with_suffix(".render.json"))
        stage.replace(output)
    return output
