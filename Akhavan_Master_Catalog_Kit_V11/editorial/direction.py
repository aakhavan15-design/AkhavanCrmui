"""Category profiles and asset requirements derived from reviewed ingredients."""
from dataclasses import dataclass, asdict

from editorial.intelligence import key

# RGB accents are visual direction, not claimed brand colors.
PROFILES = {
    "beverage": ("Freshness in clear light", (168,64,43),(250,239,222),"diffuse directional","contrast"),
    "energy": ("Graphite and warm brass",(134,98,41),(241,235,222),"hard-sided softbox","step"),
    "coffee": ("Coffee and toasted umber",(107,67,48),(240,226,210),"soft amber side light","hero"),
    "legume": ("Dry grains and warm stone",(101,101,68),(237,238,218),"low-angle diffuse","cluster"),
    "spice": ("Warm focused detail",(145,67,43),(246,227,205),"warm key","triangular"),
    "sauce": ("Orchard reds and clear ivory",(150,55,49),(252,229,220),"soft side light","split"),
    "canned": ("Pantry color and warm paper",(112,96,55),(241,230,206),"soft side light","panorama"),
    "dairy": ("Cool porcelain",(81,113,139),(226,238,246),"large neutral key","luxury"),
    "detergent": ("Clean architectural light",(57,99,130),(224,239,246),"cool softbox","platform"),
    "paperboard": ("Uncoated ivory",(99,78,59),(242,235,226),"large neutral key","mosaic"),
}


@dataclass(frozen=True)
class Direction:
    concept: str
    accent: tuple
    field: tuple
    lighting: str
    strategy_hint: str
    ingredients: tuple
    heroes: tuple
    materials: tuple
    typography: str = "Persian-led hierarchy, bilingual captions, K100 text"
    depth: str = "Shared contact surfaces and layered photographic set pieces"
    shadow: str = "Restrained directional contact"
    continuity: str = "Shared surface, light direction and binding-safe subjects"
    substrate: str = "Art-directed; white, colored, gradient or mixed"

    def record(self):
        return asdict(self)


def plan(items, overrides=None):
    if not items:
        raise ValueError("Direction requires a product group")
    category=items[0].get("semantic_category")
    profile=(overrides or {}).get(category) or PROFILES.get(category,PROFILES["paperboard"])
    labels=()
    if category!="detergent":
        labels=tuple(dict.fromkeys(key(ingredient) for p in items for ingredient in p.get("ingredients",())
                                  if p.get("ingredient_evidence")))
    count={}
    for p in items:
        count[p["product_type"]]=count.get(p["product_type"],0)+1
    def suitability(product):
        h=product["source_size"][1]
        contrast=product.get("intelligence",{}).get("contrast",0)
        return (float(product.get("priority") or 0),int(product.get("verified",False)),
                min(h,1800)+contrast*2+30*count[product["product_type"]],product["id"])
    heroes=tuple(p["id"] for p in sorted(items,key=suitability,reverse=True)[:3])
    return Direction(*profile,labels,heroes,tuple(dict.fromkeys(p["material"] for p in items if p.get("material"))))


def scene_request(direction):
    return {"concept":direction.concept,"palette":direction.field,"lighting":direction.lighting,
            "ingredients":list(direction.ingredients),"format":"separate transparent foreground props",
            "constraints":"Empty studio and verified ingredient props only. Exclude all product packaging, logos and text."}
