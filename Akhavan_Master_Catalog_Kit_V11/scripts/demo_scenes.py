"""Generate reproducible synthetic print labels and Cycles jobs."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from advanced.external import cycles

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "demos/fixtures"
FONT = ROOT / "fonts/reference"
CATEGORIES = {
    "beverage": ("CITRUS", ["Orange", "Blood orange"], ["#c8582a", "#8d3330"]),
    "coffee": ("COFFEE", ["Dark roast", "Medium roast"], ["#514238", "#735933"]),
    "spice": ("SPICES", ["Paprika", "Cumin"], ["#9c4733", "#8b623d"]),
    "legume": ("LEGUMES", ["Chickpea", "Green lentil"], ["#837044", "#64704e"]),
    "detergent": ("CLEANING", ["Surface wash", "Glass wash"], ["#357487", "#466483"]),
}


def artwork(category, variant):
    line, variants, colors = CATEGORIES[category]
    im = Image.new("RGB", (1000, 680), "#f4ead6")
    d = ImageDraw.Draw(im)
    bold = ImageFont.truetype(FONT / "Vazirmatn-UI-Bold.ttf", 99)
    medium = ImageFont.truetype(FONT / "Vazirmatn-UI-Medium.ttf", 39)
    d.rectangle((0, 0, 1000, 112), fill=colors[variant])
    d.rectangle((0, 568, 1000, 680), fill=colors[variant])
    d.text((500, 60), "STUDIO  /  MATERIAL STUDIES", font=medium, anchor="mm", fill="white")
    d.text((500, 281), line, font=bold, anchor="mm", fill="#201e19")
    d.line((210, 371, 790, 371), width=3, fill=colors[variant])
    d.text((500, 453), variants[variant], font=medium, anchor="mm", fill="#302b25")
    d.text((500, 629), "SYNTHETIC FIXTURE", font=medium, anchor="mm", fill="white")
    im.save(OUT / "scenes" / f"{category}_{variant}.png")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--blender", default="blender")
    parser.add_argument("--no-denoise", action="store_true")
    parser.add_argument("--only", choices=CATEGORIES)
    args = parser.parse_args()
    jobs = []
    for category in ([args.only] if args.only else CATEGORIES):
        for v in range(2):
            artwork(category, v)
        for tag in (["hero"] if args.draft else ["hero", "0", "1"]):
            hero = tag == "hero"
            camera = None if hero else {"position": [0,-5.7,2.18], "target": [0,0,1.08], "lens": 55}
            spec = {"category": category, "fixture": "hero" if hero else "solo",
                    "denoise": not args.no_denoise, "samples": 12 if args.draft else (32 if hero else 20), "device": "auto",
                    "resolution": [760,520] if args.draft else ([1630,1040] if hero else [950,1390])}
            if camera:
                spec.update(camera=camera, variant=int(tag), transparent=True)
            file = OUT / "scenes" / f"{category}_{tag}.json"
            file.write_text(json.dumps(spec, indent=2), encoding="utf-8")
            output = OUT / f"{category}_{tag}{'_draft' if args.draft else ''}.png"
            if not output.exists():
                jobs.append((file, output))
    jobs.sort(key=lambda pair: ("_hero" not in pair[0].stem, pair[0].name))
    with ThreadPoolExecutor(max_workers=args.jobs) as executor:
        list(executor.map(lambda pair: cycles(*pair, executable=args.blender, threads=3), jobs))


if __name__ == "__main__":
    main()
