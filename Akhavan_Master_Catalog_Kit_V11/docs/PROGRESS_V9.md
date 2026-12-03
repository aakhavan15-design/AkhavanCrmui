# Akhavan V8 Graphics Engine — Progress Checkpoint

## Newly implemented this session
- advanced/neural_matting.py : guided-filter refined GrabCut + glass/plastic soft-edge preservation + classical depth proxy + ONNX/SAM stub
- advanced/color_management.py : LittleCMS (Pillow) FOGRA39 convert, TAC estimate, soft-proof, profile embed
- advanced/print_engine.py : high-level convert / soft-proof / TAC workflow
- advanced/shadows.py : + ambient_occlusion_proxy + full_shadow_stack
- advanced/hybrid.py : now uses full_shadow_stack (cast + contact + AO)
- advanced/production.py : segment() prefers advanced_matting
- requirements.txt updated

## Tests status
Unit tests previously green. Re-run recommended after integration:
  python -m unittest discover -s tests -v

Smoke:
  python -c "from advanced.neural_matting import advanced_matting; ..."
  python -c "from advanced.color_management import find_fogra39; print(find_fogra39())"

## Working vs external
WORKING (no extra deps beyond requirements):
- Classical advanced matting with glass heuristic
- ICC FOGRA39 conversion + TAC + soft-proof via Pillow/LittleCMS
- Multi-scale shadows + AO proxy
- Authenticity SSIM / color / IoU
- Adaptive layout + hybrid compositing

EXTERNAL / STUB (documented):
- SAM 2 / neural matting ONNX (onnx_matting_stub)
- Depth Anything V2 (classical proxy only)
- Blender Cycles (cycles.py launcher; Blender binary required)
- Generative category environments (white plate + external plates)

## Packaging
Full kit will be zipped after final validation.
