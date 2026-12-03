# AKHAVAN real-product capability proofs

- [RGB visual proofs](outputs/AKHAVAN_CREATIVE_PROOFS_RGB.pdf)
- [Individual-page CMYK candidate](outputs/AKHAVAN_CREATIVE_PROOFS_CMYK_CANDIDATE.pdf)
- [Editable designer handoff ZIP](outputs/AKHAVAN_DESIGNER_HANDOFF.zip) with four layered SVGs, scene JSON, fonts, original-resolution image layers, and previews
- [Print validation](outputs/print-validation.json) and [SHA-256 manifest](outputs/SHA256SUMS.txt)

| Scene | Capability shown | Real stock | Rendered evidence |
|---|---|---|---|
| Peach | Individual, half-page, transparent ingredient integration | ISTAK peach bottle | [Preview](outputs/01-peach-preview.png) · [QA](outputs/01-peach-qa.json) |
| Cinnamon | Full-page, asymmetric and product-group hero | Chavil jar and pouch | [Preview](outputs/02-cinnamon-preview.png) · [QA](outputs/02-cinnamon-qa.json) |
| Legumes | Shared facing-page scene, split with an RTL spiral allowance | Chavil chickpea and red kidney bean, both 400 g and 900 g | [Preview](outputs/03-legumes-preview.png) · [Continuous alpha scene](outputs/continuous-legumes-alpha.png) · [QA](outputs/03-legumes-qa.json) |
| Coffee | Mini hero with warm limestone and coffee foreground | Miscaf Gold and instant espresso | [Preview](outputs/04-coffee-preview.png) · [QA](outputs/04-coffee-qa.json) |

All product imagery is approved supplier artwork. Ingredient-only art was generated, visually screened, and separately tracked. The technical proofs stage the original pack renderings and Cycles set pieces. The Chavil pairs preserve their original aspect ratios and use an explicit reviewed 0.80 display-height ratio for comparison. No measured heights were supplied. Shadows are recomputed from approved silhouettes. The photo path retains source reflections and transmissive color. The physically simulated lighting is on the Cycles set pieces.

The renderer made four compositions and five print pages. The CMYK candidate passed V11 structural preflight. An independent Ghostscript RIP at 300 PPI evaluated 30,207,870 pixels over all five pages with peak TAC of 298.04%. Minimum native product placement was 315.55 PPI. A separate local smoke build reconciled the two-page, four-SKU Chavil proof section, preserved the existing corporate packet and passed combined CMYK preflight.

The proofs were visually inspected after rendering. Initial Chavil placements showed parts of the old source contact shadows. Six stock mattes received a registered, alpha-only proof derivative. The original source and approved matte bytes are retained. The final compositions were reviewed again for the visible seam, stock silhouettes, prop contact, caption hierarchy and binding clearance. Artistic approval by the owner, supplier pack measurements, printer contract proof, and independent PDF/X are pending.

## Repeat the renders

Run the following command from the V11 kit directory. Replace the scene and output directory for each of the four JSON files above.

```sh
python -m creative render creative/proofs/01-peach.json --inventory creative/proofs/inventory.json --library creative/props/library.json --output output/01-peach --cmyk
```

Use the provided source JSON and image files for each scene. The handoff ZIP opens in an editor by itself. Use the complete branch checkout to rerender. To repack after rendering all four scenes:

```sh
python -m creative.package_handoff output/AKHAVAN_DESIGNER_HANDOFF.zip output/01-peach output/02-cinnamon output/03-legumes output/04-coffee
```

See the [creative designer guide](../../CREATIVE_DESIGNER_GUIDE.md) for a new scene or print edition.
