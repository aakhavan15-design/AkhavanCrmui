"""Prepare, compare, and publish the five-category synthetic validation catalog."""
import argparse
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

from advanced.denoise import denoise
from catalog.edition import run, write_json
from catalog.inventory import hash_file
from scripts.demo_scenes import CATEGORIES, FONT, OUT

CONTENT = {
    "beverage": ("Citrus beverages","نوشیدنی‌های مرکبات",
                 "Glass and liquid under soft studio light. Citrus cross-sections frame the pair.",
                 "نمایش شیشه و مایع با نور نرم استودیویی.",
                 ["پرتقال","پرتقال خونی"],"volume",["330 mL","250 mL"]),
    "coffee": ("Coffee","قهوه",
               "Two kraft packs in a warm setting, with a ceramic bowl of roasted beans.",
               "دو بستهٔ کاغذی قهوه کنار دانه‌های برشته.",
               ["برشتهٔ تیره","برشتهٔ متوسط"],"weight",["900 g","400 g"]),
    "legume": ("Legumes","حبوبات",
               "Earth-toned flexible packs, whole grains and a low ceramic serving bowl.",
               "بسته‌بندی حبوبات با رنگ‌های طبیعی و ظرف سرامیکی.",
               ["نخود","عدس سبز"],"weight",["900 g","400 g"]),
    "spice": ("Spices","ادویه‌ها",
              "Warm side light picks out the glass walls and machined lids.",
              "نور مایل گرم برای نمایش شیشه و درپوش فلزی.",
              ["پاپریکا","زیره"],"weight",["160 g","100 g"]),
    "detergent": ("Surface care","شوینده‌های سطوح",
                  "Cool light and a blue riser bring out the molded bodies and height differences.",
                  "نور سرد و سکوی آبی برای نمایش فرم و اختلاف ارتفاع.",
                  ["پاک‌کنندهٔ سطوح","پاک‌کنندهٔ شیشه"],"volume",["750 mL","500 mL"]),
}


def pair(before,after,output):
    canvas=Image.new("RGB",(1500,542),"white")
    draw=ImageDraw.Draw(canvas)
    font=ImageFont.truetype(FONT/"Vazirmatn-UI-Medium.ttf",22)
    for i,(path,title) in enumerate(((before,"BEFORE  /  FIRST CYCLES DRAFT"),(after,"AFTER  /  REVISED LIGHTING + OIDN"))):
        with Image.open(path) as source:
            image=ImageOps.contain(source.convert("RGB"),(716,464))
        x = i*750+17
        draw.text((x,19),title,fill="black",font=font)
        canvas.paste(image,(x,55))
    draw.text((17,511),"SYNTHETIC FIXTURES  /  MATERIAL AND COMPOSITION STUDY",fill="black",font=font)
    canvas.save(output,quality=92,subsampling=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oidn",default="oidnDenoise")
    parser.add_argument("--chromium")
    parser.add_argument("--output",type=Path,default=OUT/"edition")
    args = parser.parse_args()
    finished = OUT/"finished"
    finished.mkdir(exist_ok=True)
    validation = OUT/"validation"
    validation.mkdir(exist_ok=True)
    products,families = [],{}
    for cat, (title,rtl,note,rtl_note,names,unit,values) in CONTENT.items():
        for tag in ("hero","0","1"):
            name=f"{cat}_{tag}.png"
            if not (finished/name).exists():
                denoise(OUT/name,finished/name,args.oidn)
        hero=finished/f"{cat}_hero.png"
        pair(OUT/f"{cat}_hero_draft.png",hero,validation/f"{cat}_before_after.jpg")
        families[title] = {"title_fa":rtl,"description_en":note,"description_fa":rtl_note,
                           "hero":{"image":str(hero.relative_to(OUT).as_posix()),"sha256":hash_file(hero),
                                   "reviewer":"V10 synthetic validation"}}
        for i in range(2):
            asset=finished/f"{cat}_{i}.png"
            d=hash_file(asset)
            products.append({"id":f"{cat[:3].upper()}-STUDIO-{i+1:02d}", "category":cat,
                             "supplier":"V10 Material Studies", "family":title, "product_type":cat,
                             "name_en":CATEGORIES[cat][1][i], "name_fa":names[i],
                             "image":str(asset.relative_to(OUT).as_posix()), unit:values[i],
                             "height_mm":[212,177][i], "source_sha256":d,"approved_sha256":d,
                             "reviewer":"V10 synthetic validation"})
    data=OUT/"fixture_inventory.json"
    write_json(data,{"synthetic":True,"title":"Akhavan synthetic material studies V10",
                     "families":families,"products":products})
    run(data,args.output,args.chromium,True)


if __name__=="__main__":
    main()
