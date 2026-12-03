"""Catalog transcription from the approved Aksha photos and their filenames."""
import re
import unicodedata
from pathlib import Path

DIGITS=str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩يك","01234567890123456789یک")
BRANDS={"Delpazir":"دلپذیر","Chavil":"چویل","ISTAK":"ایستک","Antares":"آنتارس","Hype":"هایپ",
        "Black Royal":"بلک رویال","Miscaf":"میسکاف","Good Bye":"گودبای","Royal":"رویال",
        "Kadbanooye Shargh":"کدبانو شرق"}
FAMILIES={
 "01-cans":("Canned foods","کنسروها"),"02-ketchup":("Ketchup","کچاپ"),
 "03-mayo":("Mayonnaise","مایونز"),"04-mustard":("Mustard","خردل"),
 "05-dressings":("Salad dressings","سس‌های سالاد"),"06-chili":("Chili and garlic sauces","سس‌های چیلی و سیر"),
 "07-pantry-sauces":("Other sauces and tomato paste","دیگر سس‌ها و رب گوجه"),
 "01-beans":("Dried legumes","حبوبات"),"02-grains":("Flours and cereals","آرد و غلات"),
 "03-spices":("Spices","ادویه‌ها"),"04-herbs":("Dried herbs","سبزی‌های خشک"),
 "05-baking":("Baking and pantry essentials","مواد پخت و خوراکی‌های پایه"),
 "06-dried":("Dried fruit, seeds and nuts","میوه خشک، دانه و مغزها"),
 "07-soup":("Soup mixes","سوپ‌های نیمه‌آماده"),"08-saffron":("Saffron displays","بسته‌های نمایشی زعفران"),
 "01-fruit-glass":("Carbonated fruit drinks · glass","نوشیدنی گازدار میوه‌ای، بطری شیشه‌ای"),
 "02-malt-can":("Non-alcoholic malt drinks · can","نوشیدنی مالت بدون الکل، قوطی"),
 "03-malt-glass":("Non-alcoholic malt drinks · glass","نوشیدنی مالت بدون الکل، بطری شیشه‌ای"),
 "04-malt-pet":("Non-alcoholic malt drinks · PET","نوشیدنی مالت بدون الکل، بطری پت"),
 "05-juice":("Fruit drinks","نوشیدنی‌های میوه‌ای"),
 "01-energy":("Energy drinks","نوشابه‌های انرژی‌زا"),"02-vitamin":("Vitamin C drinks","نوشیدنی‌های ویتامین سی"),
 "03-flavored":("Flavored drinks","نوشیدنی‌های طعم‌دار"),"04-seed":("Basil seed drinks","نوشیدنی‌های تخم شربتی"),
 "01-coffee":("Coffee mixes and cappuccino","کافی‌میکس و کاپوچینو"),
 "02-instant":("Instant coffee","قهوه فوری"),"03-hot":("Hot chocolate and masala","هات چاکلت و چای ماسالا"),
 "01-still":("Fruit and aloe drinks","نوشیدنی‌های میوه‌ای و آلوئه‌ورا"),
 "01-sparkling":("Sparkling drinks","نوشیدنی‌های گازدار")
}
FLAVORS={"Apple":"سیب","Cherry":"آلبالو","Grape":"انگور","Lemonade":"لیموناد","Mango-Passionfruit":"انبه و پشن‌فروت",
         "Orange":"پرتقال","Peach":"هلو","Pineapple":"آناناس","Lemon-Mint":"لیمو و نعناع","Lemon":"لیمو",
         "Malt-Plain":"مالت ساده","Pomegranate":"انار","Tropical":"استوایی","Coconut":"نارگیل",
         "Coffee":"قهوه","Mango":"انبه","Strawberry":"توت‌فرنگی"}

EXCLUDED={
 "ANT-0007":("brand_artwork",None,"Standalone Antares logo, no package"),
 "HYP-0183":("brand_artwork",None,"Standalone Hype logo, no package"),
 "IST-0194":("brand_artwork",None,"Standalone ISTAK logo badge"),
 "IST-0221":("assortment_image",None,"Multi-product assortment photograph"),
 "DEL-0157":("same_bytes","DEL-0156","Exact same file checksum and yogurt dressing package"),
 "HYP-0182":("alternate_view","HYP-0184","Three rotations of the green-top Hype MFP can also pictured on the individual asset"),
}
REVIEWS={
 "ANT-0003":"Verify the complete fruit flavor wording",
 "ANT-0005":"Confirm exact tropical flavor wording",
 "ANT-0006":"Confirm blue bottle variant name and volume",
 "ANT-0012":"Confirm the second fruit in this seed drink",
 "ANT-0016":"Confirm exact tropical flavor wording",
 "ANT-0018":"Confirm blue bottle variant name and volume",
 "ANT-0021":"Verify the complete fruit flavor wording",
 "HYP-0178":"Confirm whether orange-top and green-top MFP are separate sales SKUs",
 "HYP-0179":"Confirm label flavor and volume",
 "HYP-0180":"Confirm formula name, volume, and case quantity",
 "HYP-0181":"Confirm the blue-band can variant name and volume",
 "HYP-0185":"Bottle volume and exact formula unavailable",
 "KAD-0228":"Aloe package appears in three different sizes. Confirm exact label brand and net volumes",
 "KAD-0233":"Aloe package appears in three different sizes. Confirm exact label brand and net volumes",
 "KAD-0236":"Aloe package appears in three different sizes. Confirm exact label brand and net volumes",
 "KAD-0229":"Small front mark requires brand transcription; product and flavor verified from supplied filename",
 "KAD-0234":"Small front mark requires brand transcription; product and flavor verified from supplied filename",
 "KAD-0237":"Small front mark requires brand transcription; product and flavor verified from supplied filename",
 "KAD-0240":"Small front mark requires brand transcription; product and flavor verified from supplied filename",
 "KAD-0244":"Small front mark requires brand transcription; product and flavor verified from supplied filename",
 "KAD-0248":"Small front mark requires brand transcription; product and flavor verified from supplied filename",
 "KAD-0251":"Confirm carton or pouch count and its relationship to the labeled Classic formats",
 "KAD-0252":"Confirm pouch count and its relationship to the horizontal Hot Chocolate pack",
 "KAD-0253":"Confirm pouch count and its relationship to the horizontal Cappuccino pack",
 "KAD-0259":"Confirm pouch count and its relationship to the horizontal Masala pack",
 "CHA-0029":"Unmarked cap image. Confirm weight versus the 200 g and 500 g jars.",
 "CHA-0089":"Unmarked cap image. Confirm weight versus the 80 g, 200 g and 500 g jars.",
 "CHA-0116":"Unmarked cap image. Confirm weight versus the 200 g and 500 g jars.",
}
ANT={
 1:("01-energy","انرژی‌زا فول تورین","Original Full Taurine","بطری",None),
 2:("03-flavored","نوشیدنی طالبی","Melon","بطری درپیچ‌دار","طالبی"),
 3:("03-flavored","نوشیدنی با تصویر نارگیل","Coconut illustration","بطری درپیچ‌دار",None),
 4:("03-flavored","نوشیدنی پرتقال","Orange","بطری درپیچ‌دار","پرتقال"),
 5:("03-flavored","نوشیدنی استوایی","Tropical","بطری درپیچ‌دار",None),
 6:("03-flavored","نوشیدنی طعم‌دار","Blue-label drink","بطری درپیچ‌دار",None),
 8:("04-seed","تخم شربتی با لیمو","Lemon basil seed drink","بطری شیشه‌ای","لیمو"),
 9:("04-seed","تخم شربتی با انار","Pomegranate basil seed drink","بطری شیشه‌ای","انار"),
 10:("04-seed","تخم شربتی با انبه","Mango basil seed drink","بطری شیشه‌ای","انبه"),
 11:("04-seed","تخم شربتی با آلبالو","Cherry basil seed drink","بطری شیشه‌ای","آلبالو"),
 12:("04-seed","تخم شربتی با تصویر انبه","Basil seed drink with mango imagery","بطری شیشه‌ای",None),
 13:("04-seed","تخم شربتی با بلوبری","Blueberry basil seed drink","بطری شیشه‌ای","بلوبری"),
 14:("04-seed","تخم شربتی با سیب","Apple basil seed drink","بطری شیشه‌ای","سیب"),
 15:("01-energy","انرژی‌زا فول تورین","Original Full Taurine","قوطی",None),
 16:("03-flavored","نوشیدنی استوایی","Tropical","بطری در سفید",None),
 17:("03-flavored","نوشیدنی انبه","Mango","بطری در سفید","انبه"),
 18:("03-flavored","نوشیدنی طعم‌دار","Blue-label drink","بطری در سفید",None),
 19:("03-flavored","نوشیدنی پرتقال","Orange","بطری در سفید","پرتقال"),
 20:("03-flavored","نوشیدنی طالبی","Melon","بطری در سفید","طالبی"),
 21:("03-flavored","نوشیدنی با تصویر نارگیل","Coconut illustration","بطری در سفید",None),
}
KAD={
 227:("Black Royal","01-energy","نوشابه انرژی‌زا","Energy drink","قوطی","500 mL"),
 232:("Black Royal","01-energy","نوشابه انرژی‌زا","Energy drink","قوطی","250 mL"),
 243:("Black Royal","01-energy","نوشابه انرژی‌زا","Energy drink","بطری","1 L"),
 247:("Black Royal","01-energy","نوشابه انرژی‌زا","Energy drink","بطری","500 mL"),
 238:("Black Royal","02-vitamin","نوشیدنی ویتامین سی","Vitamin C drink","بطری شیشه‌ای",None),
 241:("Black Royal","02-vitamin","نوشیدنی ویتامین سی","Vitamin C drink","بطری شیشه‌ای",None),
 250:("Black Royal","02-vitamin","نوشیدنی ویتامین سی","Vitamin C drink","بطری زرد",None),
 230:("Miscaf","01-coffee","کافی‌میکس کلاسیک ۳ در ۱","Classic 3-in-1","۵۰ عددی",None),
 235:("Miscaf","01-coffee","کافی‌میکس کلاسیک ۳ در ۱","Classic 3-in-1","۲۰ عددی",None),
 242:("Miscaf","01-coffee","کاپوچینو","Cappuccino","جعبه‌ای",None),
 246:("Miscaf","02-instant","قهوه گلد","Gold coffee","پاکتی",None),
 249:("Miscaf","02-instant","قهوه اسپرسو فوری","Instant espresso","پاکتی",None),
 239:("Miscaf","03-hot","هات چاکلت","Hot chocolate","جعبه‌ای",None),
 245:("Miscaf","03-hot","چای ماسالا","Masala tea","جعبه‌ای",None),
 251:("Miscaf","01-coffee","کافی‌میکس کلاسیک ۳ در ۱","Classic 3-in-1","پاکتی",None),
 252:("Miscaf","03-hot","هات چاکلت","Hot chocolate","پاکتی",None),
 253:("Miscaf","01-coffee","کاپوچینو","Cappuccino","پاکتی",None),
 259:("Miscaf","03-hot","چای ماسالا","Masala tea","پاکتی",None),
 231:("Good Bye","01-coffee","کاپوچینو","Cappuccino","جعبه‌ای",None),
 254:("Royal","01-sparkling","سودا گازدار","Sparkling soda","بطری",None),
 255:("Royal","01-sparkling","رویال پانچ","Royal Punch","بطری شیشه‌ای",None),
 256:("Royal","01-sparkling","انگور شیراز","Shiraz grape","بطری شیشه‌ای",None),
 257:("Royal","01-sparkling","رویال پانچ","Royal Punch","بطری پت",None),
 258:("Royal","01-sparkling","انگور شیراز","Shiraz grape","بطری پت",None),
 260:("Royal","01-sparkling","نوشیدنی گازدار لیموناد","Sparkling lemonade","بطری",None),
 261:("Royal","01-sparkling","سودا گازدار","Sparkling soda","بطری شیاردار",None),
 262:("Royal","01-sparkling","نوشیدنی گازدار قهوه","Sparkling coffee","بطری شیاردار",None),
}
HYP={
 178:("انرژی‌زا ام‌اف‌پی","MFP","قوطی، نوار نارنجی"),
 179:("انرژی‌زا موهیتو","Mojito","قوطی"),
 180:("انرژی‌زا ای‌ای‌ای","EAA","قوطی"),
 181:("انرژی‌زا ام‌اف‌پی","MFP","قوطی، نوار آبی"),
 184:("انرژی‌زا ام‌اف‌پی","MFP","قوطی، نوار سبز"),
 185:("انرژی‌زا ام‌اف‌پی","MFP","بطری"),
}
CHAVIL_INGREDIENTS={"نخود درشت":"chickpea","لوبیا قرمز":"red kidney beans","لوبیا چیتی":"pinto beans"}
DELP_INGREDIENTS={141:["pinto beans"],142:["pinto beans","mushroom"],145:["sweet corn"],
                  146:["green peas"],149:["chickpea"],150:["mushroom"],140:["tomato"]}


def normalize(text):
    return " ".join(unicodedata.normalize("NFC",text).translate(DIGITS).replace("_"," ").split())


def classify(id,row):
    number=int(id.split("-")[1])
    supplier=row["supplier"].replace("_"," ")
    brand=supplier
    category="beverage"
    fa=normalize(Path(row["original_filename"]).stem)
    en=""
    pack=weight=volume=flavor=None
    ingredients=[]
    group=None
    if supplier=="Chavil":
        match=re.search(r"(\d+)\s*گرم(?:ی)?",fa)
        if match:
            weight=match[1]+" g"
            fa=fa[:match.start()].strip()+" "+fa[match.end():].strip()
        for word,label in (("سلفون","سلفون"),("ظرفی","ظرف"),("پت","ظرف پت"),("بسته","بسته")):
            if fa.strip().endswith(" "+word):
                fa,pack=fa.strip()[:-len(word)].strip(),label
                break
        fa=fa.strip()
        if number in {52,53,82,83,84,85,86,*range(96,106),108,109,112,113}:
            family,category="01-beans","legume"
            if i:=CHAVIL_INGREDIENTS.get(fa):
                ingredients=[i]
        elif number in {*range(22,26),32,33,34,39,40,41,42,54}:
            family,category="02-grains","paperboard"
        elif number in range(67,77):
            family,category="04-herbs","spice"
        elif number in {79,80,81}:
            family,category="07-soup","paperboard"
        elif number in {59,60,61}:
            family,category="08-saffron","spice"
        elif number in {26,37,38,46,47,48,87,95,110,111}:
            family,category="06-dried","legume"
        elif number in {35,36,43,44,45,49,50,93,94,114,115,120,121,124}:
            family,category="05-baking","paperboard"
        else:
            family,category="03-spices","spice"
        group=fa.replace("پودر ","") if number in {51,62,125,126,127,128} else fa
    elif supplier=="Delpazir":
        fa=re.sub(r"^\d+(?:\s*\w+)?\s*-\s*","",fa)
        match=re.search(r"(\d+)\s*گرمی?",fa)
        if match:
            weight=match[1]+" g"
            fa=(" ".join((fa[:match.start()]+fa[match.end():]).split()))
        if number==156:
            fa="سس ماست"
        ingredients=DELP_INGREDIENTS.get(number,[])
        if 141<=number<=150:
            family,category,pack="01-cans","canned","قوطی"
        else:
            category="sauce"
            pack=("ساشه" if number in {133,134,140} else "استیک" if number<=132 else "ظرف عمده" if number<=139
                  else "ظرف درپیچ‌دار" if number in {163,164,165,166,167,169,177} else "بطری")
            if "کچاپ" in fa:
                family,ingredients="02-ketchup",["tomato"]
                group="کچاپ موشکی" if number in {170,172,175} else "کچاپ کتابی" if number in {173,174} else fa
            elif "مایونز" in fa or number==169:
                family="03-mayo"
                group="سس مایونز شیشه‌ای" if 163<=number<=167 else fa
            elif "خردل" in fa:
                family="04-mustard"
            elif number in {153,155,160,161,162}:
                family="06-chili"
            elif number in {140,177}:
                family="07-pantry-sauces"
            else:
                family="05-dressings"
    elif supplier=="ISTAK":
        if number<=222-1:
            raw=Path(row["original_filename"]).stem
            flavor=FLAVORS[raw.split("_")[-1]]
            if number<=193: family,pack="01-fruit-glass","بطری شیشه‌ای"
            elif number<=201: family,pack="02-malt-can","قوطی"
            elif number<=213: family,pack="03-malt-glass","بطری شیشه‌ای"
            else: family,pack="04-malt-pet","بطری پت"
            fa=flavor
            en=raw.split("_")[-1].replace("-"," ")
        else:
            family,pack="05-juice","بطری"
            flavor={222:"سیب",223:"هلو",224:"آلبالو",225:"انبه",226:"پرتقال"}[number]
            fa="نوشیدنی "+flavor
        group=f"{family} {flavor}"
    elif supplier=="Antares":
        family,fa,en,pack,flavor=ANT[number]
        category="energy" if family=="01-energy" else "beverage"
        group=fa
    elif supplier=="Hype":
        family,category="01-energy","energy"
        fa,en,pack=HYP[number]
        group=fa
    else:
        if number in KAD:
            brand,family,fa,en,pack,volume=KAD[number]
            category=("energy" if family=="01-energy" else "coffee" if brand in {"Miscaf","Good Bye"} else "beverage")
            if brand=="Miscaf" and family in {"01-coffee","02-instant"}:
                ingredients=["coffee"]
            group=fa
        else:
            family,pack="01-still","بطری"
            fa=re.sub(r"^\d+\s*-\s*","",fa)
            flavor=fa.removeprefix("نوشیدنی میوه ای ").removeprefix("نوشیدنی ")
            group="آلوئه ورا" if number in {228,233,236} else fa
    return {"id":id,"supplier":supplier,"brand":brand,"family":family,"product_type":group or fa,
            "category":category,"name_fa":fa,"name_en":en or fa,"format_fa":pack,
            "weight":weight,"volume":volume,"flavor":flavor,"ingredients":ingredients,
            "ingredient_evidence":"Filename and visible product identity" if ingredients else None,
            "classification_evidence":"Aksha photograph and supplied filename, reviewed against supplier contact sheets",
            "identity_review":REVIEWS.get(id)}
