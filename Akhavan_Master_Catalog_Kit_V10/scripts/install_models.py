"""Download selected optional models and verify their published bytes."""
import argparse
import hashlib
import shutil
import tempfile
from pathlib import Path
from urllib.request import urlopen

MODELS = {
    "matte": ("birefnet.onnx",
        "https://huggingface.co/onnx-community/BiRefNet_lite-ONNX/resolve/de15b22ba131738a16dff04aab8bdf8dc32e3ac1/onnx/model.onnx",
        "5600024376f572a557870a5eb0afb1e5961636bef4e1e22132025467d0f03333"),
    "depth": ("depth.onnx",
        "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/4472b7362082ad9968fee890ca0f1e5aca36b93d/onnx/model_quantized.onnx",
        "fcf51f1b230362b28690bb9d1809bf0431f29cad20534e3f589bd7285547f20d"),
    "super-res": ("subpixel.onnx",
        "https://media.githubusercontent.com/media/onnx/models/main/validated/vision/super_resolution/sub_pixel_cnn_2016/model/super-resolution-10.onnx",
        "85f36ff88cc504a24af5e0602148bc56a8aa09a58eca8c0da2756f3e8186035e"),
}


def same(path, digest):
    if not path.is_file():
        return False
    with path.open("rb") as file:
        return hashlib.file_digest(file,"sha256").hexdigest() == digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models",choices=MODELS,nargs="+")
    parser.add_argument("--out",type=Path,default=Path("models"))
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    for model in args.models:
        name, url, expected = MODELS[model]
        target = args.out/name
        if not same(target,expected):
            with tempfile.TemporaryDirectory(dir=args.out) as folder:
                part = Path(folder)/name
                with urlopen(url,timeout=60) as response, part.open("wb") as buffer:
                    shutil.copyfileobj(response,buffer)
                if not same(part,expected):
                    raise ValueError(f"{name}: downloaded checksum does not match the locked model")
                part.replace(target)
        print(target)


if __name__=="__main__":
    main()
