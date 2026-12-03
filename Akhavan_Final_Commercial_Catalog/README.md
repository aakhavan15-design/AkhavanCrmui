# Akhavan commercial catalog production

The production checkout is based on V11 commit `cb3a8d1bbd8322ade515d4db18fb4f9d1d309714`. The catalog uses the approved Aksha.zip source assortment of 262 archive records. Product identities, alternates and unresolved source details are tracked separately from print approval.

Pages 2 and 3 form the RTL corporate introduction. The official company profile is stored in `source/official_corporate_profile.json`. Both printed Instagram QR placements were decoded after CMYK conversion.

## Production files

- [CMYK production PDF](proofs/AKHAVAN_FINAL_CATALOG_PRINT_CMYK.pdf) contains 52 individual 170 × 240 mm trim pages with 3 mm bleed. Use `git lfs pull` to fetch the binary when using a checkout.
- [Mobile RGB review](proofs/AKHAVAN_FINAL_CATALOG_RGB_REVIEW.pdf) and [RTL facing-page proof](proofs/AKHAVAN_FINAL_CATALOG_FACING_SPREADS.pdf) provide screen copies.
- [Individual pages](pages/) and [individual RGB spreads](proofs/spreads/) are available separately.
- [Product-to-page index](product_to_page_index.csv) and [archive reconciliation](validation/final_sku_reconciliation.json) record every source entry and its disposition.
- [Final preflight](validation/FINAL_PRINT_PREFLIGHT_REPORT.pdf), [asset manifest](validation/FINAL_PRODUCTION_ASSET_MANIFEST.json), and [production progress](PRODUCTION_PROGRESS.md) record validation and outstanding approvals.

Page order is front cover, corporate introduction on pages 2–3, assortment on pages 4–51, and back cover. Right-hand spread pages are even numbered. Submit the production file in that order for double-sided RTL spiral binding. The file is unimposed and subject to the printer’s profile approval, contract proof and independent PDF/X validation.

For the active graphic production workflow and newly reviewed capabilities see the [canonical V11 guide](../Akhavan_Master_Catalog_Kit_V11/CREATIVE_DESIGNER_GUIDE.md). This directory holds the previously published edition. Subsequent owner section allocations apply to new production.
