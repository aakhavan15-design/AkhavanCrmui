# Print production

Use a white 170 × 240 mm trim page with 3 mm bleed on each edge. Default safe inset is 10 mm from trim. The inside edge adds a configurable 6 mm vertical spiral clearance. The facing review uses a 340 × 240 mm visible canvas. It is separate from portrait production pages and excludes bleed.

- The solver records native PPI for each package. Chromium places the finished localized stages at 312 PPI and the PDF preflight measures effective image PPI separately.
- The scoped pipeline uses the ISO Coated v2 300% ECI ICC output intent for FOGRA39, with LittleCMS separation, K100 text and embedded Vazirmatn UI. The enabled proof palette renders color imagery through the profile. An inherited optional rich-black swatch uses C60 M40 Y40 K100.
- `v11.py build MANIFEST OUTPUT --cmyk` creates a review candidate for approved sources. Commercial editions need a documented printer-profile approval. The included benchmark uses explicit proof-only mode.
- Test the candidate with Ghostscript using `python -m scripts.rip_check`. Review the press colors with an approved contract proof. Obtain independent PDF/X preflight in the variant specified by the printer. The kit makes no PDF/X declaration.
- Keep the approved RGB proof and checkpoint. `--resume --cmyk` checks the stored proof hash and re-separates it without re-rendering when all source and configuration hashes match.

For the active editable scene and edition pipeline, see the [Creative Designer Guide](CREATIVE_DESIGNER_GUIDE.md). Independently recheck a CMYK candidate on a machine with Ghostscript:

```sh
python -m scripts.rip_check creative/proofs/outputs/AKHAVAN_CREATIVE_PROOFS_CMYK_CANDIDATE.pdf output/rip-check.json
```
