# Akhavan Master Catalog Kit V11

V11 turns reviewed product records into bilingual facing-page catalogs. It adds a product relationship graph, category-based scene plans, a 32-strategy composition library, editorial page budgets, raster-based candidate comparison, and print preflight.

The included **real-product proofs** use 29 visually reconciled archive records from Delpazir, Chavil, Black Royal, and Miscaf. Read the [validation report](VALIDATION_V11.md) and [capability matrix](CAPABILITIES_V11.md) before publishing a commercial edition.

## Setup and first build

Use 64-bit Python 3.12. Install Blender 4.x for the approved-GLB path and Ghostscript for independent ink verification.

```sh
python setup.py
.venv/bin/python v11.py build inventory.xlsx output/edition --mode final
```

On Windows use `py -3.12 setup.py` and `.venv\Scripts\python.exe`. The command-line architecture is portable; Windows execution has not been verified. Linux installation was checked with the pinned Python dependencies and Playwright's Chromium headless shell.

## Reproduce the real-product proofs

Get the original [Aksha.zip](https://drive.google.com/file/d/1k_Lu4kiZgeasFbRvCFUug0bzZ6psRinx/view?usp=drivesdk) through the authorized Drive account. Preserve the archive bytes. Run from the kit root after setup.

```sh
python v11.py archive Aksha.zip output/discovery.json --extract-to output/aksha
python -m benchmarks.prepare output/aksha/AKHAVAN_MASTER_ASSETS_PREMIUM output/bench-assets
python v11.py build output/bench-assets/benchmark.json output/real --cmyk
python -m benchmarks.atlas output/bench-assets/benchmark.json output/atlas
python -m scripts.rip_check output/real/AKHAVAN_V11_CMYK_Candidate.pdf output/real/rip_check.json
python -m benchmarks.evidence output/real
python -m unittest discover -s tests -v
```

The generated booklet, matched-source comparison, proofs, graph, test results and press evidence are under [benchmarks](benchmarks/). The full distribution includes the visual evidence. The portable package keeps the engine, templates, small fixture set, generated prop library, and reproduction workflow. Use a reviewed supplier workbook or the benchmark manifest for portable builds.

## Operators

- [Supplier onboarding](SUPPLIER_ONBOARDING.md)
- [Provider setup](PROVIDER_SETUP.md)
- [Print production](PRINT_PRODUCTION_GUIDE.md)
- [Handoff](HANDOFF.md)
- [Known limitations](KNOWN_LIMITATIONS.md)

## Active graphic production

Use the [canonical owner rules](CATALOG_RULES.md), [creative designer guide](CREATIVE_DESIGNER_GUIDE.md) and [technical art-direction proofs](creative/proofs/README.md) for new work. The freeform scene renderer is the active editorial workflow. The original automated benchmark commands retain their use for regression.
