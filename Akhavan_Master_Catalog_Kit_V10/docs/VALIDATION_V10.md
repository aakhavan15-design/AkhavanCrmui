# Visual and technical validation

## Edition

The [CMYK candidate](../demos/v10/edition/candidate_CMYK.pdf) and [RGB screen proof](../demos/v10/edition/proof_RGB.pdf) contain ten synthetic SKUs on ten pages. All five product groups occupy consecutive page pairs. The 400 g and 900 g sizes remain paired in the coffee and legumes studies. A separate two-page run passed with hero artwork omitted. Original logo and reference assets were matched to the input by hash.

Both supplied reference PDFs and all individual reference images were inspected before implementation. The tests applied their cues for beverage translucency, tactile surfaces, scale and directional lighting. The Whitex sheet informed SKU organization. The five studio environments stay within localized panels on the white page. The high-resolution assortment exports superseded the first trial, which had portraits that looked too small at actual page size.

| Category | Observed in the final proof | Remaining visual gap |
|---|---|---|
| Citrus beverages | Modeled glass and colored fill, shaped strip highlights, metallic knurling and contact shadows. Retains a clear contrast between the two flavor fixtures. | The citrus flesh is sculpted and visibly simplified. Darker solo-image glass differs from the hero lighting. |
| Coffee | Warm directional light, distinct pouch sizes, a ceramic bowl and individual beans. The original size pair stays on one page. | Pouch creases, seams and the roast ingredients lack photographic irregularity. |
| Legumes | Muted green lighting and a grouping that keeps both weights together. Grain proportions and props read clearly at page size. | Grain meshes are repetitive and the arrangement is simpler than the reference overhead photography. |
| Spices | Glass walls, fill line, lid texture, labels and warm reflections are visible. The two jar heights share a baseline in the assortment. | Whole-spice details and the ground texture are stylized. Approved ingredient photography would improve realism. |
| Detergents | Cool-blue colored reflections, a physical platform, pale molded bodies and consistent contact shadows. | Sprayer geometry is intentionally simplified. The reference's molded trigger geometry requires supplier assets. |

The category scenes demonstrate real path tracing and original texture placement. They have simpler props and packaging than the commercial references. They are labeled synthetic throughout and have no supplier approval.

## Print checks

- Reproduced the V9 value of **317.25%** maximum TAC. Reconverted that same V9 page with the official [ISO Coated v2 300% (ECI)](https://www.eci.org/doku.php?id=en:downloads) profile and measured **298.04%**, with zero pixels above 300%. The legacy profile remains in assets for regression comparison.
- V10 maximum TAC was **298.04%** in the PDF resources and **298.04%** in a separate Ghostscript 10.05.1 scan of **60,415,740** output pixels at 300 PPI. No pixels exceeded 300%. Full page values are in [RIP report](../demos/v10/edition/rip_check.json).
- Minimum measured placement was **303.47 PPI**. Ten pages passed TrimBox, MediaBox, BleedBox, binding/safe-area, CMYK source, output-intent and embedded-font checks. All text show operations use explicit DeviceCMYK (0,0,0,1).
- Poppler identified embedded Vazirmatn UI Medium, Bold and Black subsets with Unicode maps. Persian joining, bilingual alignment, absence of typographic clipping and basic readability were visually inspected in the actual PDF.
- The beverage soft proof estimates a median ΔE76 of **0.76** and a p95 of **10.95**. The bright parts of the heat map identify material that changes more in the ICC round trip. A calibrated screen and contract proof are required to judge appearance on a specific press.

## Neural checks

The [validation images](../demos/v10/validation/) show before/after passes, a real alpha-matting inference output, a 16-bit relative depth map, a neural enlargement candidate, and the synthetic GLB re-import render. BiRefNet isolated both coffee packs and excluded the foreground bowl. The relative map ordered the stage and packs plausibly in this scene. The upscaler sharpened some strokes and altered the original glyph edges, demonstrating why upscaled packaging is excluded from automatic approval.

## Boundaries for release

The press pipeline outputs a CMYK candidate. Independent PDF/X validation and printer approval were unavailable. There were no approved supplier photos or commercial models in the inputs. A supported GPU, live generation provider and Windows runtime were unavailable for execution tests. See [final capability matrix](CAPABILITIES_V10.md) for per-capability distinctions.
