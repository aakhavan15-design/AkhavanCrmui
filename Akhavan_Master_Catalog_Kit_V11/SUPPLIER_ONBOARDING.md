# Supplier onboarding

1. Use `v11.py archive SOURCE REPORT` to identify a folder's original images. Add `--extract-to NEW_FOLDER` for a ZIP. Archive filenames, declared records and optional OCR are review evidence.
2. Start from `templates/supplier_inventory_v11.xlsx`. Enter actual brand and supplier separately, source/approved image SHA-256, approver, verified group, product type, bilingual names, package weight or volume and optional dimensions. Store IDs as text.
3. Add `brand`, `ingredients` (comma-separated), `ingredient_evidence`, `classification_evidence`, optional `material`, `subtype`, `package_shape` and any verified priority. Review translated captions against the actual packaging.
4. Add a same-stem JSON sidecar matching `templates/editorial.example.json`. Set brand-level page preferences, bilingual family titles, layout direction and binding clearance. Use `--supplier NAME` for one supplier or brand.
5. Check every source against the approved candidate at native resolution. Record protected label regions using V10's source/candidate registration. Review silhouettes, cap color, foil highlights, transparency, label alignment and fact accuracy. Keep unresolved products in intake review and resolve the conflicts before release.
6. Stage only independently usable assets with usage rights. Ingredient imagery needs verified ingredient evidence for the associated SKU. Do not assign everything in a supplier folder to a brand without package evidence.

The Aksha benchmark is a documented representative selection. Archive IDs are stable for reproduction and do not certify commercial barcode or SKU identity.
