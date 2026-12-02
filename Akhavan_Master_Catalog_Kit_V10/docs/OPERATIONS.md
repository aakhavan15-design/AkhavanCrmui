# V10 setup and production

## Runtime

Use Python 3.12. `python setup.py` creates a local virtual environment, installs the pinned Python dependencies, and installs the pinned Playwright Chromium headless shell. Add `--neural` to install ONNX Runtime. `--skip-browser` is useful if an existing Chromium executable is supplied to `akhavan.py build --chromium PATH`. On Linux distributions missing browser system libraries, use the Playwright system dependency installer or the distribution's Chromium. Blender and Ghostscript are independent system programs. Test the environment with `python akhavan.py verify` from the virtual environment.

```sh
python -m scripts.install_models matte depth super-res
python akhavan.py matte original.png candidate.png models/birefnet.onnx --label 120 400 680 860
python akhavan.py compare original.png candidate.png comparison.png
python akhavan.py depth scene.png estimated_depth.png models/depth.onnx
python akhavan.py enhance editorial-prop.png prop-proof.png --scale 2 --super-model models/subpixel.onnx
```

Model files are fetched by the installer and checked using locked SHA-256 digests. The matte model is BiRefNet Lite (MIT ONNX export). Depth Anything V2 Small uses the Apache-2.0 quantized export. The optional sub-pixel CNN uses the ONNX Model Zoo weight file. Check upstream model terms for your jurisdiction and redistribution use. The relative depth map is a composition aid with no absolute scale. Compare more than one view before trusting transparent or low-contrast boundaries.

`enhance --quad` accepts four source points in TL/TR/BR/BL order. The derivative uses an sRGB ICC profile. `--scale` is capped at 2× and never supplies native print detail. Perspective correction, grading and neural enlargement can alter label pixels. The automatic commercial gate accepts exact registered label pixels, so retain the original photograph for any derivative that fails that check. Refraction through a commercial package cannot be recovered reliably from a single background-flattened photo. For `--transparent`, provide an approved alpha or use the intact original.

## Supplier sheet and approvals

- Use the `Inventory` worksheet. SKU cells must be text. The group is supplier plus family. The same product type must identify related flavors and pack sizes.
- Enter actual measurements in millimeters. The planner uses product heights to establish scale within each assortment page when all placed products have measurements. Source perspective and physical width/depth still need manual review.
- Keep source images read-only. For an original, record the same SHA-256 in `source_sha256` and `approved_sha256`. For a derivative, set `source`, both hashes and `reviewer`. Enter `label_box` and `candidate_crop` as four comma-separated coordinates in EXIF-corrected source pixels. The candidate must retain native pixel resolution in that registered crop and match the original label RGBA values and ICC.
- Inspect cap, geometry, logos, type, flavor, weight/volume, dimensions and materials in the side-by-side proof. A hash binds the reviewed file. It cannot verify identity by itself. Use templates/qc.csv for the review record.
- Explicit booklet product facts belong in the spreadsheet or reviewed per-family notes in the sidecar. SKU omissions, unreadable caption overflow and impossible family groupings block generation. If more than four pages are needed, review the logical subgroup and amend the family assignment.
- The shipped official Vazirmatn UI static TTF files cover weights 500, 700 and 900. A sidecar may specify an approved `fonts` map for all three weights using TTF/OTF paths. The generation gate checks glyph coverage before printing and preflight checks embedded font streams.
- `basic preflight` means structural preflight on the generated PDF. Visually check the page order, safe zones, binding side, color, imagery, font shaping and SKU reconciliation independently.

## Rendering and staging

`python akhavan.py cycles approved.scene.json approved.png --blender PATH`

Start from [scene example](../advanced/scene.example.json). GLBs must use reviewed materials, textures, scale and orientation, and match the specified hashes. Scene units are Blender units, with the ground at Z=0 and the camera facing the staging origin. Optional platforms specify center, dimensions and linear RGB. Lights take center position, target, watt-equivalent Blender energy, width, optional height and RGB. Preserve GLB texture pixels. Use lighting to convey surface traits. Validate labels, transparent depth and exposure against supplier photos.

Cycles requests a supported GPU when available and retries on CPU if the GPU render fails. Some distributions omit Open Image Denoise. V10 can complete the raw render in that case, record the denoise state, and invoke external OIDN on separate image files.

```sh
python akhavan.py denoise source.png candidate.png --oidn /path/to/oidnDenoise
python -m scripts.demo_scenes --draft --no-denoise
python -m scripts.demo_scenes --no-denoise
python -m scripts.demo_edition --oidn /path/to/oidnDenoise --output output/recreated
```

The two demo scripts checkpoint at completed render files. To experiment with different settings, use a copy or a new output directory. Finished renders and approved assets are content-hashed in the inventory.

### Background provider

`akhavan.py plate beverage proposed.png --ingredient Orange --command "python local_provider.py"` calls a configured executable with a JSON request path and a destination PNG path. The request contains category, prompt and resolution. A local ComfyUI wrapper, a hosted service wrapper, or a render script can implement that contract. Configure its credentials outside the kit and use a reviewed workflow. V10 sends no product files and does not start paid requests automatically. The provider may also be omitted for a white staging plate.

After visual review, record the plate hash. `python -m advanced.hybrid scene.json hero.png` accepts a same-size approved plate with `plate_sha256` and approved alpha layers with explicit positions. It creates projected and contact shadows as 2D approximations. The white original-photo path can take opaque photographs with `use_original_photo: true`, with projected shadows disabled for those photos. 2D placement rejects collisions. A deliberately overlapped physical group is possible in Cycles. Inspect that labels remain readable, and approve the composite independently before adding it as a hero.

## Print

- Media and BleedBox are 176 × 246 mm. TrimBox is inset 3 mm to 170 × 240 mm. All generated content uses a 10 mm safe margin plus 6 mm alternating inside binding clearance, measured from trim. Confirm the printer's binding edge and imposition before handoff.
- Native image placement targets above 300 PPI, allowing for Chromium rounding. Preflight independently measures the finished PDF. Use source photographs at sufficient resolution.
- The conversion uses LittleCMS and the ISO Coated v2 300% output profile, preserving CMYK black policy and embedding the ICC output intent. Solid black is K100. The legacy print conversion accepts an explicit rich-black swatch represented as RGB (1,1,1) and outputs C60 M40 Y40 K100. Do not select the rich swatch for small text.
- The controlled edition flattens approved photos onto the white page before PDF export. The converter rejects unsupported transparency groups and color operations from arbitrary source PDFs.
- Run `python -m scripts.rip_check output/candidate_CMYK.pdf output/rip_check.json` with Ghostscript. This tests ink coverage on the resulting CMYK raster independently. Review the rendered pages at actual size. Image-level soft proofing uses `advanced.print_engine.soft_proof_file`, including a round-trip Delta E proxy.
- Obtain the printer's PDF/X format requirements and run their selected validator. This kit exports a CMYK candidate with structural preflight and supplies no PDF/X conformance declaration.

## Recovery

Intake and review reports survive a failed build. The RGB proof is published before CMYK conversion, and the CMYK file is published only after both conversion and structural preflight succeed. A fresh output directory preserves an earlier edition. The Blender wrapper verifies a staged image before publishing it. Re-run a failed single scene after correcting its input. Reconcile all SKU IDs with the supplier workbook before approval.
