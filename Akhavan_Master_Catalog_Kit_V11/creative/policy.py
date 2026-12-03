"""Machine-readable counterpart of the owner-approved section plan."""
from collections import Counter, defaultdict

SECTION_PAGES = {
    "zamzam": {2, 4}, "chavil-legumes": {2}, "chavil-vegetables": {2},
    "jelly": {1}, "cake": {1}, "saffron": {1}, "soup": {1}, "powders-coffee": {2},
    "container-packed": {2}, "spices": {1, 2, 3, 4}, "seeds": {1}, "grains": {1, 2},
    "whitex": {2}, "hype": {2}, "black-royal": {4}, "miscaf-good-bye": {2},
    "antares": {2}, "istak": {2}, "delpazir": {4},
}
FACING = (("jelly", "cake"), ("saffron", "soup"))
GROUP_SEQUENCE = {
    "black-royal": ("aloe", "original", "energy-vitamin-c", "sparkling-fruit"),
    "delpazir": ("canned", "canned", "sauces", "sauces"),
}
REQUIRED_GROUPS = {
    "delpazir": {"canned", "mayonnaise", "ketchup", "mustard", "thousand-island", "french"},
    "black-royal": set(GROUP_SEQUENCE["black-royal"]),
    "antares": {"basil-seed", "cube", "glass", "energy"},
    "istak": {"malt-glass", "malt-family", "malt-can", "juice", "fruit-glass"},
}


def validate_edition(edition, pages):
    """Check the reconciled SKU/section map against actual editable scenes.

    The caller obtains page SKU, group and hero claims from checked placements,
    and verifies inventory authenticity independently.
    """
    approved=edition["approved"]
    rejected=edition.get("excluded", {})
    if set(approved)&set(rejected) or any(not reason.strip() for reason in rejected.values()):
        raise ValueError("Approved and excluded SKU lists must be disjoint; name exclusion reasons")
    order=[page["number"] for page in pages]
    if order!=list(range(4,4+len(order))):
        raise ValueError("Product page order must be consecutive from page 4")
    reported=Counter(sku for page in pages for sku in page["skus"])
    if reported!=Counter(approved.keys()):
        raise ValueError(f"SKU reconciliation failed: missing {set(approved)-reported.keys()}, "
                         f"extra {reported.keys()-approved.keys()}, duplicates {[k for k,v in reported.items() if v>1]}")
    sections=defaultdict(list)
    variant_pages=defaultdict(set)
    for page in pages:
        section=page["section"]
        sections[section].append(page)
        if not page["heroes"]:
            raise ValueError(f"Page {page['number']}: integrated hero required")
        for sku in page["skus"]:
            row=approved[sku]
            if row["section"]!=section:
                raise ValueError(f"{sku}: incorrect section")
            if section=="delpazir" and row["group"] not in REQUIRED_GROUPS["delpazir"]:
                raise ValueError(f"{sku}: Delpazir catering and unapproved groups are excluded")
            if section in {"chavil-legumes","spices"} and row.get("variant_group"):
                variant_pages[section,row["variant_group"]].add(page["number"])
    for section, group in sections.items():
        numbers=[page["number"] for page in group]
        if section not in SECTION_PAGES or len(group) not in SECTION_PAGES[section]:
            raise ValueError(f"{section}: allocation conflict ({len(group)} pages)")
        if numbers!=list(range(numbers[0],numbers[0]+len(numbers))):
            raise ValueError(f"{section}: section must be consecutive")
        if len(numbers) in (2,4) and numbers[0]%2:
            raise ValueError(f"{section}: section starts on the wrong side of an RTL facing pair")
        groups={approved[sku]["group"] for page in group for sku in page["skus"]}
        heroes={approved[sku]["group"] for page in group for sku in page["heroes"]}
        if groups-heroes:
            raise ValueError(f"{section}: groups without a hero: {sorted(groups-heroes)}")
        expected=REQUIRED_GROUPS.get(section,set())
        if expected and groups!=expected:
            raise ValueError(f"{section}: group coverage differs: missing {sorted(expected-groups)}, extra {sorted(groups-expected)}")
        if section in GROUP_SEQUENCE:
            for page,wanted in zip(group,GROUP_SEQUENCE[section]):
                found={approved[s]["group"] for s in page["skus"]}
                wanted_groups=REQUIRED_GROUPS["delpazir"]-{"canned"} if wanted=="sauces" else {wanted}
                if not found or found-wanted_groups:
                    raise ValueError(f"Page {page['number']}: expected {wanted}")
        if section=="istak":
            # Use explicit designer reading order, independent of z-order.
            ordered=[approved[s]["group"] for page in group for s in page["skus"]]
            malt={"malt-glass","malt-family","malt-can"}
            if any(a not in malt and b in malt for a,b in zip(ordered,ordered[1:])):
                raise ValueError("ISTAK fruit juices must follow the grouped malt beverages")
    for first,second in FACING:
        if first in sections or second in sections:
            if first not in sections or second not in sections:
                raise ValueError(f"{first} and {second} must face each other")
            right,left=sections[first][0]["number"],sections[second][0]["number"]
            if right%2 or left!=right+1:
                raise ValueError(f"{first} and {second} must face each other in RTL order")
    for (section,variant), found in variant_pages.items():
        if section=="chavil-legumes" and len(found)!=1:
            raise ValueError(f"{variant}: same-weight-family variants need side-by-side placement")
        if section=="spices" and max(found)-min(found)>=2:
            raise ValueError(f"{variant}: spice packaging variants must be grouped")
    return {"pages":len(pages),"approved_skus":len(reported),"exclusions":rejected}
