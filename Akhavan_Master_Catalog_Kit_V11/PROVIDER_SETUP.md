# Provider setup

The engine builds locally with the archived photos, approved asset library and deterministic page solver. Use `benchmarks/props/library.json` as a working library format. Each prop carries a hash, rights, source, applicable categories and reviewed status. Generated sample props are editorial ingredients only.

- **OCR.** Install Tesseract and the English and Persian model data. Run `python v11.py ocr photo.png --lang fas+eng`. Text may be incomplete on curves, reflections or small labels. Treat it as evidence.
- **Matting, depth and controlled enlargement.** Use `python setup.py --neural` and `python -m scripts.install_models matte depth super-res`. Use the V10 compatibility commands in `akhavan.py`. Never use model enlargement as native press resolution.
- **Multimodal description.** `editorial.intelligence.vision_evidence(path, command)` calls a configured executable and reads a JSON evidence object. Provide permissions and endpoint credentials outside the repository. Treat its labels and classifications as suggestions.
- **Ingredient/background authoring.** `editorial.direction.scene_request` builds constrained requests for a reviewed group. The inherited `akhavan.py plate` executable adapter handles background-only request files. Copy inspected approved alpha props into an asset library. A live generation service is optional. No credentials are required by the benchmark.
- **Physical product rendering.** Use `akhavan.py cycles` with the supplied scene schema and an approved textured GLB. Verify the rendering against the original photos. Only promote an accepted RGB/alpha render as a hash-registered image. Check supplier asset rights and preserve labels, physical proportions and materials.
