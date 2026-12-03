# AKHAVAN Graphics Kit

One canonical kit on `akhavan-final-commercial-catalog`.

### Permanent art direction

**Photorealistic commercial product photography is the primary standard for every SKU, hero, mini-hero and product group.** Judge the finished work against the [mandatory reference board](references/AKHAVAN_REFERENCE_BOARD.webp) (`reference-board.webp` in the Claude ZIP). Give each product dedicated photographic direction for angle, lighting, materials, reflections, depth and staging. Background removal, drop shadows and basic 3D effects alone are insufficient.

| Category | Photographic benchmark |
|---|---|
| Beverages | Believable glass or plastic, liquid transparency, vivid color, real fruit slices and controlled studio reflections |
| Spices | Natural powder texture, translucent packaging where applicable, cinnamon, herbs and verified ingredients |
| Legumes | Recognizable grain texture, authentic ingredients, accurate pack proportions and professional staging |
| Coffee | Photoreal coffee beans, rich textures, believable cups, premium lighting and natural shadows |
| Detergents | Realistic plastic, clear liquid where applicable, clean reflections and vivid category-appropriate blues |

Use white, colored, gradient or mixed backgrounds when they serve the category and composition. Give external designers freedom to use vivid palettes, seamless full-page scenes, integrated full-page and mini-heroes, asymmetric layouts and premium family compositions. Arrange products, ingredients, shadows, reflections, graphics and premium editorial typography as one coherent image. **Reject** cartoonish ingredients, artificial-looking illustrations, arbitrary blurred color blobs, muddy patches, flat lifeless product presentations, detached decorations and repetitive mechanical placement.

Preserve each original pack’s exact geometry, label, logo, typography, color and proportions. Use approved SKUs, ingredients and dimensions. Never redraw, recolor, stretch or silently upscale stock. Preserve grouping, page allocation, RTL reading order, readability and binding safety.

### Claude Graphics Toolkit · offline

Extract the release ZIP. Open `library.json` for approved, full-resolution cutouts, food, a softbox-lit set, masks, receiving shadows, optional reflection and accents. Edit a copy of `peach.json`. Layers draw from back to front. Specify `[x,y,height]` in millimeters, with width derived from the artwork. Keep editable Persian captions and one displayed SKU per product. Set `target` on ingredient layers. Render locally with Python 3.12 and the Pillow/PyMuPDF runtime in `portable/requirements.txt`:

```sh
python -m portable.compose peach.json --output output
```

For either renderer, set `background` to a hex color, a linear gradient such as `{"colors":["#fff4e8","#ffad62"],"angle_deg":90}`, or `{"asset":"studio-backdrop"}` referencing a reviewed opaque `background` library asset (`reviewed: true`, with SHA-256). Use authored assets for mixed compositions. White is the fallback. Keep a legible area for editorial text. Every run writes a group PDF, individual page PDFs, transparent foreground art and previews. Install the two light dependencies beforehand or use local wheels for an air-gapped machine. The included export is an RGB review.

### Full graphics engine · Codex or capable PC

Run `python -m pip install -r requirements.txt` and `python -m playwright install chromium`. Install Blender 4.x for physical set work. Existing pinned optional ONNX models use `requirements-neural.txt` and `python -m scripts.install_models matte depth super-res`. Use original approved photos in editorial, and Cycles for approved GLBs or physically lit set pieces. Model results remain candidates until reviewed.

```sh
python -m creative render creative/proofs/01-peach.json --inventory creative/proofs/inventory.json --library creative/props/library.json --output output/peach --cmyk
```

Use `python -m creative edition --help` for SKU reconciliation and assembly. Use `python -m creative request --help` for a source-bound art brief. Schemas are in `creative/schemas/`. Rebuild the softbox source with `blender -b --python advanced/cycles.py -- creative/props/softbox.cycles.json output/softbox.png`. Create `output` first. The kit includes 1K lighting/material maps and source notices.

### Production gates

Owner allocations remain fixed, including each section’s hero. The full edition gate applies the section limits and mandatory group order in `creative/policy.py`. Keep Chavil 400 g/900 g pairs together, separate named pepper families, keep paired single-page sections facing, show ISTAK malt before fruit, and exclude Delpazir catering and unapproved dressings. Trim 170 × 240 mm, bleed 3 mm, 10 mm safe margin plus spiral allowance, ≥300 native PPI; approved Vazirmatn UI for Persian; FOGRA39, K100 small text and ≤300% TAC for press. Obtain printer and independent PDF/X clearance. Keep generated PDFs under output or in a release package. [Licenses](LICENSES.md)
