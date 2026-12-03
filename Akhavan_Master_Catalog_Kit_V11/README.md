# Akhavan Master Catalog Kit V10

V10 builds bilingual product-family catalogs from reviewed photographs. The kit includes a Cycles studio renderer, optional neural asset tools, Excel intake, editorial layout candidate scoring, and a color-managed CMYK workflow. See [final capability matrix](docs/CAPABILITIES_V10.md) and [validation](docs/VALIDATION_V10.md) for what was exercised and what still needs supplier or printer input.

## Open the sample

- [Print candidate](demos/v10/edition/candidate_CMYK.pdf) and [RGB screen proof](demos/v10/edition/proof_RGB.pdf)
- [Studio scenes and comparison images](demos/v10/validation/) and [SKU review](demos/v10/edition/review.json)
- [Automated press checks](demos/v10/edition/preflight.json) and [Ghostscript separation check](demos/v10/edition/rip_check.json)

The sample depicts **synthetic fixtures** in five categories. The packaging and SKU records are test assets. The Akhavan identity assets are the supplied originals. Review both PDFs in [references](references/) before drawing up a live edition. Use Whitex for variant grouping.

## Setup and sample build

Install 64-bit Python 3.12. Run from the extracted kit root.

```sh
python setup.py
.venv/bin/python akhavan.py build demos/v10/fixture_inventory.json output/sample --cmyk
```

On Windows use PowerShell and `py -3.12 setup.py`, followed by ` .\.venv\Scripts\python.exe akhavan.py build demos/v10/fixture_inventory.json output/sample --cmyk`. Install Ghostscript for independent ink coverage checks and Blender 4.x to render supplied scenes. Optional neural runtime and model steps are in [setup and production](docs/OPERATIONS.md).

## Supplier production

1. Fill [supplier_inventory.xlsx](templates/supplier_inventory.xlsx). Place photos, supplier logos and optional GLBs beside the input or use paths relative to it.
2. Copy [edition.example.json](templates/edition.example.json) to the same stem as the workbook. Set bilingual group names and optional editorial notes. A hero requires reviewed artwork, a reviewer and SHA-256. It is optional.
3. Run `akhavan.py validate source.xlsx output/intake.json` with the environment Python. Verify image resolution, confirm product specifications, and compare derivatives to originals. Record reviewer and hashes. Use original photos when a cutout or reconstruction loses information.
4. Run `akhavan.py build source.xlsx output/proof`. Examine every page and resolve layout or intake defects. Build into a fresh output directory to keep the previous edition.
5. For a CMYK candidate, record printer profile approval and add `--cmyk`. Review the generated preflight and run the independent 300 PPI Ghostscript check. The printer must approve the proof and run its requested PDF/X validation.

The compatibility modules for V9 asset prep, planning and proofing remain available. Historical status reports describe their respective releases. Start V10 work with the commands above.
