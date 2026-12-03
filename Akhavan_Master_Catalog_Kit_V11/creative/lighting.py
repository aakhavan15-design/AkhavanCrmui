"""Shared lighting plans for photography and renderer handoffs."""
# Azimuth is the direction the shadow travels in page space. Tint belongs to set
# lighting only; original product photos retain their source light and color.
PROFILES = {
    "beverage": ("Large daylight key; retain transmitted bottle color", "clear glass or PET", (0.32, 0.13)),
    "legume": ("Broad side key; read the grains through the pouch", "printed pouch/cellophane", (0.27, 0.12)),
    "spice": ("Warm softbox with controlled fill", "PET, glass or cellophane", (0.36, 0.14)),
    "coffee": ("Soft morning side light", "laminate or paperboard", (0.34, 0.12)),
    "sauce": ("Large neutral key; retain glass and label detail", "glass or plastic", (0.31, 0.12)),
    "canned": ("Strip reflection with diffuse fill", "printed metal", (0.29, 0.12)),
    "detergent": ("Clean softbox and subtle edge light", "molded plastic", (0.43, 0.15)),
    "energy": ("Directional key and narrow reflection strip", "lacquered aluminum or PET", (0.43, 0.16)),
    "dairy": ("High key, neutral and soft", "approved product finish", (0.28, 0.13)),
    "paperboard": ("Broad softbox, neutral fill", "uncoated or coated board", (0.30, 0.13)),
}


def design_request(products, brief=""):
    from editorial.direction import plan

    direction=plan(products)
    return {
        "brief":brief,
        "concept":direction.concept,
        "product_directions":[{
            "sku":p["id"], "name":p.get("name_fa") or p["name_en"],
            "category":p.get("semantic_category"), "verified_ingredients":list(p["ingredients"])
            if p.get("ingredient_evidence") else [],
            "approved_material":p.get("material"),
            "verified_dimensions_mm":{axis:p[f"{axis}_mm"] for axis in ("width","height","depth")
                                      if p.get("dimension_evidence") and p.get(f"{axis}_mm")},
            "dimension_evidence":p.get("dimension_evidence"),
            "studio_starting_points":PROFILES.get(p.get("semantic_category"),PROFILES["paperboard"]),
            "native_max_mm_at_300ppi":[round(n*25.4/300,2) for n in p["source_size"]],
            "source_sha256":p["source_sha256"],
        } for p in products],
        "asset_response":"Return separate transparent cuisine props, textured set pieces, a reviewed organic mask or an opaque background plate; exclude all packaging, labels, logos and text.",
        "visual_standard":"Photorealistic commercial product photography for each SKU and group. Compare material, light, ingredients and staging with the canonical reference board.",
        "background_direction":"White, colored, gradient or mixed is allowed when integrated and category-appropriate. Reject arbitrary blurred blobs, muddy patches and disconnected effects.",
        "reference_board":"references/AKHAVAN_REFERENCE_BOARD.webp",
    }
