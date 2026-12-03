# V11 validation

## Original-photo benchmark

Aksha.zip SHA-256 `b29bf85e59c515bca967c40044ee801c8b340079e6997dfb62d51b43d593a7c3`, 126,832,552 bytes. The archive was read in full and tested for ZIP integrity. The photograph subset was chosen by visible packaging identity and the filename where meaningful; every selected record has a source hash in [source reconciliation](benchmarks/proofs/source_reconciliation.json). Twenty-nine records appear once each across eight pages. Archive IDs serve as stable proof identifiers.

| Section | Verified proof outcome | Visual approval still needed |
|---|---|---|
| Delpazir | Five canned foods, four ketchup records, two pages. Peas, tomato and pinto props are tied to the supported families. | Canned stage remains an approximate photographic composite. Original printed metallic response needs a studio source. |
| Chavil | Four legume varieties at two package weights each, two pages. Visually corrected pouches retain pale label faces. Ingredient cutouts cross the soft field on both pages. | Sizes are label facts. Physical package dimensions are absent. Review the apparent relative size and stage materials. |
| Black Royal | Four energy products and three vitamin C products. Family and brand evidence were checked against photos and named files. | Low native resolution limits photo scale and label readability. Flavor detail is withheld where uncertain. |
| Miscaf | Five actual coffee records, two product families. Ingredient imagery uses coffee only. | Low-resolution source restricts native scale and realistic highlights. |

Compared both passes visually at spread scale and checked portrait PDF details. Native image and PDF placement checks use physical dimensions. The orthographic product photos retain their source lighting and contain no generated packaging. Soft fields and light shadows integrate them as 2D composites. The real proofs are materially more varied than the matched V10 comparison while retaining a consistent page identity. The source images are insufficient for a premium commercial hero or an independent 90-point rating in every section.

## Render and regression checks

- The final design search rendered **90 raster candidates** across four spreads. Delpazir's canned page had six safe candidate options, with twelve on its facing page. The other pages had twelve each. The 32-entry strategy atlas uses real Delpazir and Chavil photos with candidate configurations. See [strategy evidence](benchmarks/proofs/strategy_evidence.json).
- V10 regression baseline passed 22 checks. The expanded suite exercises review evidence, input constraints, variant and brand isolation, seeded layouts, native sizing, white matting, raster inspection, RTL spread order and proof recovery.
- Tesseract English plus Persian ran on a Chavil sample. The OCR had substantial noise and did not populate product facts.
- Candidate ranking metrics are separate from creative approval. The included artwork is proof-only. No commercial score was fabricated.

## Independent press checks

- Eight pages passed structural preflight. Trim 170 × 240 mm, 3 mm bleed, independent trim/bleed boxes and 6 mm binding clearance in addition to the 10 mm safe margin.
- Native package placement was at least **310.00 PPI**. Independent rendered-PDF image placement check measured at least **311.92 PPI**.
- Embedded ECI ISO Coated v2 300% output intent for FOGRA39, K100 small text, embedded Vazirmatn UI Black/Bold/Medium.
- Encoded and independent Ghostscript RIP maxima were **298.04%** TAC. The RIP scanned **48,332,592** pixels and found zero over 300%.
- Independent PDF/X validation and printer approval remain pending. See [preflight PDF](benchmarks/proofs/Print_Preflight_Report.pdf).
