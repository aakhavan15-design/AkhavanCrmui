# Handoff

For the active branch workflow, follow the [creative designer guide](CREATIVE_DESIGNER_GUIDE.md) and [owner rules](CATALOG_RULES.md). The original handoff below covers historical benchmark reproducibility.

1. Start from `README.md`. The original V10 branch and zip remain intact. V11 lives in its sibling directory on the production work branch.
2. Use `benchmarks/selection.json` and the checked source reconciliation manifest to reproduce only the documented benchmark records. Keep Aksha.zip and the original images outside Git.
3. `v11.py build ... --mode preview|standard|final` changes the candidate budget. Use `--spread 2` for an isolated pair. Use a fresh output directory for a full revision or `--resume` for an unchanged checkpoint.
4. Replace an asset by updating its source/approved hashes and completing the crop and label review. Rebuild the affected spread and then rebuild the full edition to reevaluate the catalog-wide memory and cadence.
5. Give a qualified reviewer the actual facing proof, the source/matte comparison, and the print report. Record the human scores and proof SHA-256. Run `python v11.py review proof.pdf review.json`. PASS requires all three critical checks and a score of at least 90.
