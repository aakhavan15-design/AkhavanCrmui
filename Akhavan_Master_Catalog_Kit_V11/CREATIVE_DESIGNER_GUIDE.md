# AKHAVAN creative production handoff

The active kit is V11 on `akhavan-final-commercial-catalog`. Read [CATALOG_RULES.md](CATALOG_RULES.md) before assigning sections or doing layout. The illustrated proofs are scoped capability tests. The approved section schedule takes precedence over historic benchmark and assortment PDFs.

## Set up

From `Akhavan_Master_Catalog_Kit_V11` with Python 3.12 active:

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m creative --help
python -m unittest discover -s tests -v
```

These commands also run in PowerShell with a Python virtual environment. The kit includes Vazirmatn UI and its licenses. Blender 4.x is optional for Cycles set pieces and approved GLB scenes. Check the printer’s ICC condition before using the bundled FOGRA39 output intent.

## Start with a brief

Claude, Gemini, ChatGPT or a human designer can edit the scene JSON with any editor. Start from a proof below or ask the kit for a source-bound product brief:

```sh
python -m creative request --inventory creative/proofs/inventory.json --skus IST-0223 --brief "White editorial spread, warm side light, foreground peach" --output direction.json
```

The brief records dimensions only when evidence exists and gives the maximum native print placement. Review perspective, edge lighting, highlights, small label legibility, category and approved ingredients before composing. If the photo already contains ingredients or shadows, decide which are part of the asset and which should be handled separately. Use the existing intake checks and register a reviewed derivative when cleaning an original matte. Never change stock files or approve an ingredient by inferring it from a similar product.

## Build a scene

[Scene schema](creative/schemas/scene.schema.json) · [Artwork library schema](creative/schemas/library.schema.json) · [Edition schema](creative/schemas/edition.schema.json)

- The coordinate system uses millimeters from top left of trim. One page is 170 × 240 mm. A spread is 340 × 240 mm, left to right in coordinate space. List its even-numbered (right) page first and its odd-numbered (left) page second. Each page’s `reading_order` explicitly lists photo IDs from the approved section plan.
- Set layers to `product`, `ingredient`, `surface`, `set`, or `brand`. Give each layer an editable ID, asset ID, bottom-center `anchor`, physical display height, and depth. The renderer derives width from the approved pixel aspect ratio. Positive authored z/depth renders later. A product can overlap another only where the protected label stays visible. Intentional overlap or in-plane rotation requires review evidence. To register a label use the native intake rectangle or provide a normalized `label` relative to the trimmed matte. With neither, a conservative central region is screened and the named reviewer inspects the full pack.
- Use `support` to attach subjects to a valid physical `surface` layer. Set the surface `ground_mm` and choose a normalized `contact` point when an object’s footing differs from its trimmed bottom center. Match the shared `light.cast` vector and `softness` to the product photos or physical set lighting. Compositing preserves the photographed reflections and transparency. Physically correct new view-dependent reflection and refraction require approved authored geometry and Cycles.
- Ingredients must target a nearby pictured, verified product. The asset’s ingredient and category must match the product record with evidence. Crop and grade sets or ingredients where appropriate. `mask_asset` is a registered grayscale image with white to reveal. `decontaminate_white` is for white spill on semi-transparent props. Package cleanup goes through registered intake approval and exact label validation. This keeps JSON edits from creating unauthorized packaging changes.
- Declare each named hero with its format, member IDs and staging intent. Full-page and half-page refer to photographic extent within an allocated page. Use mini heroes for smaller source images, a group hero for multiple products, a spread hero across a single 340 mm composition, and the asymmetric or ingredient-integrated formats for optional spatial treatments. A hero must have real context. Finish the assortment using the same editable scene.
- Give typography an editable bounding box, direction, approved weight and point size. Use one explicit SKU caption per pictured product. Chromium validates shaping, text fit and fonts before creating the PDF. Text styling in an SVG editor can vary with its Persian shaping support. Use the rendered PDF as the typography reference.
- Compare verified relative dimensions with `scale.basis: "measured"` and supply measured `height_mm` and `dimension_evidence` in the SKU inventory. Supply widths when verified. To work with unmeasured packs, document a conservative `reviewed-estimate` or `unverified` comparison. Displayed weight and volume stay separate from physical scale.

## Use photography and independent providers

`request` is a file-based exchange that works with an external designer, local storage, studio photography or a provider of the designer’s choice. A designer can send the brief to a configured provider, approve the result, and register it in the local library with its matching SHA-256, source, rights and category. Supply transparent ingredients or set pieces (or a registered organic mask). Provider output must never include a supplied stock pack, brand, or printed text. The kit validates and renders the returned files locally. The proofs use newly generated peach and cinnamon ingredient-only artwork and prior generated props. The pictured packs are approved supplier assets.

[Provider setup](PROVIDER_SETUP.md) documents the existing model integrations. For a physical set piece with no product geometry:

```sh
blender -b --python advanced/cycles.py -- creative/props/limestone.cycles.json output/limestone.png
```

Create `output` before invoking Blender. Crop transparent padding, preserve an explicit ICC interpretation and register the rendered file with its own digest. The included platforms were built from those physical set specifications. `advanced/cycles.py` also supports approved GLB scenes with authored materials, positions, lenses, placement, softboxes and CPU fallback. A supplier GLB render enters editorial use through separate packaging/geometry approval and registered intake. A 2D asset falls back to original supplier photography with a conservative receiving-plane composite.

## Render, review, export

```sh
python -m creative render creative/proofs/01-peach.json --inventory creative/proofs/inventory.json --library creative/props/library.json --output output/peach --cmyk
```

The output contains the portable SVG with independent product, ingredient, surface, shadow and type layers, the source scene JSON, per-hero 312 PPI transparent PNGs, a full uncut transparent scene, production-sized RGB and facing PDFs, a preview, and layer metadata. The `sources/` folder stores unchanged registered product originals, approved mattes, and applied masks where present. Keep the SVG, layers and fonts together. Moving an object directly in SVG requires moving its shadow separately. Regenerate from JSON to recompute contact, clipping, embedded fonts and print validation.

For every spread, use `qa.json` and the rendered proof to review materials, perspective, cohesion, hierarchy, identity and continuity. Use the proof hash for either human or external multimodal review. For the review JSON, supply a named `reviewer`, `proof_sha256`, and `criteria` containing each key under `art_review.criteria`. Each criterion has `status` of `approved` or `changes-required` and a specific `note`. `python -m creative review output/peach/qa.json review.json` verifies the decision record. It cannot grant supplier, artistic or printer approval by itself.

An edition JSON uses the approved inventory, section/group assignments for each SKU, the documented excluded records, and the ordered scene paths. Use `python -m creative edition edition.json --inventory approved.json --library artwork.json` to reconcile it. Add `--output output/edition --cmyk` to render and assemble independent production pages. Pass the approved, four-page corporate source packet with `--opening-rgb` and `--opening-cmyk` to retain the front, RTL introduction and back. The two packets must use the same order. Combined export requires the same approved ink condition and binding clearance throughout. If a grouped section fails allocation, report the conflict, preserve SKU coverage, and review it with the owner. The technical proofs are deliberately incomplete sections and use the single-scene command.

The CMYK PDF opts into the established trim, bleed, font, K100, native PPI, binding and ink checks. It is an unimposed candidate. Obtain contract proof, physical binding clearance confirmation and independent PDF/X preflight before sending a new edition to press.
