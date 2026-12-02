# Advanced extension V8

Core V5 pipeline intact. Advanced modules now integrated for production use.

## Modules
- **asset_engine.py**: professional GrabCut segmentation + confidence, edge refine (large images), resolution/ICC/phash, duplicates, batch.
- **authenticity.py**: SSIM + color + mask IoU comparison panels; protect_label_region; never hash-only approval.
- **shadows.py**: multi-scale projected silhouette + soft contact + multi-product max composite.
- **hybrid.py**: approved-photo + plate compositor with unified shadows and strict overlap/clip/hash gates.
- **production.py**: end-to-end family allocation → adaptive geometry → hybrid → page PNGs + review JSON.
- **materials.py**: category-aware tonal grade and edge protect (beverage/glass/spice/legume/detergent).
- **layout.py**: 2–4 page family allocation, adaptive row geometry (unchanged core).
- **cycles.py**: Blender 4.x Cycles launcher for approved GLB only (Blender not bundled).
- **external.py / asset_review.py**: retained helpers.

## Usage
```bash
# Segment (review required)
python -c "from advanced.asset_engine import grabcut_segment; print(grabcut_segment('src.jpg','cut.png',(x,y,w,h)))"

# Authenticity panel
python -c "from advanced.authenticity import compare; print(compare('src.png','cand.png','panel.png'))"

# Full production proof
python -m advanced.production demos/production.json output_dir

# Hybrid only
python -m advanced.hybrid demos/hybrid.json out.png
```

## Limitations
See PROGRESS.md and docs/STATUS_V8.md. Neural matting, physical path-tracing, generative plates, and real commercial assets require external resources and human approval gates.
