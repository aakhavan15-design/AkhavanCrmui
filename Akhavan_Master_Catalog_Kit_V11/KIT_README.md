# AKHAVAN Graphics Kit

One canonical kit on `akhavan-final-commercial-catalog`. Use the image reference board for light, materials and grouping. Use only approved SKUs, labels, logos, ingredients and dimensions. Compose bright integrated heroes on white, within the approved page allocations and RTL opening order. Keep variants together. Keep critical art clear of the spiral. Never redraw, recolor, stretch or silently upscale stock. Use decorative outlines and glints sparingly.

### Claude Graphics Toolkit · offline

Extract the release ZIP. Open `library.json` for approved, full-resolution cutouts, food, a softbox-lit set, masks, receiving shadows, optional reflection and accents. Edit a copy of `peach.json`. Layers draw from back to front. Specify `[x,y,height]` in millimeters, with width derived from the artwork. Keep editable Persian captions and one displayed SKU per product. Set `target` on ingredient layers. Render locally with Python 3.12 and the Pillow/PyMuPDF runtime in `portable/requirements.txt`:

```sh
python -m portable.compose peach.json --output output
```

Every run writes a group PDF, individual page PDFs, transparent art and previews. Install the two light dependencies beforehand or use local wheels for an air-gapped machine. The included export is an RGB review.

### Full graphics engine · Codex or capable PC

Run `python -m pip install -r requirements.txt` and `python -m playwright install chromium`. Install Blender 4.x for physical set work. Existing pinned optional ONNX models use `requirements-neural.txt` and `python -m scripts.install_models matte depth super-res`. Use original approved photos in editorial, and Cycles for approved GLBs or physically lit set pieces. Model results remain candidates until reviewed.

```sh
python -m creative render creative/proofs/01-peach.json --inventory creative/proofs/inventory.json --library creative/props/library.json --output output/peach --cmyk
```

Use `python -m creative edition --help` for SKU reconciliation and assembly. Use `python -m creative request --help` for a source-bound art brief. Schemas are in `creative/schemas/`. Rebuild the softbox source with `blender -b --python advanced/cycles.py -- creative/props/softbox.cycles.json output/softbox.png`. Create `output` first. The kit includes 1K lighting/material maps and source notices.

### Production gates

Owner allocations remain fixed, including each section’s hero. The full edition gate applies the section limits and mandatory group order in `creative/policy.py`. Keep Chavil 400 g/900 g pairs together, separate named pepper families, keep paired single-page sections facing, show ISTAK malt before fruit, and exclude Delpazir catering and unapproved dressings. Trim 170 × 240 mm, bleed 3 mm, 10 mm safe margin plus spiral allowance, ≥300 native PPI; approved Vazirmatn UI for Persian; FOGRA39, K100 small text and ≤300% TAC for press. Obtain printer and independent PDF/X clearance. Keep generated PDFs under output or in a release package. [Licenses](LICENSES.md)
