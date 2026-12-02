# V10 progress

- Input archive CRC verified. Both PDF contact sheets and all individual reference thumbnails reviewed. The PDFs have distinct file hashes and both are retained.
- Read V9 instructions, code, tests, recipes and historical reports. No approved product imagery, inventory, GLB, or UI font files in the input. Preserve logos and references. All new product photography demonstrations use explicitly synthetic fixtures.
- Initial code audit identified unexecuted neural adapter, raster-only proof typography, conflicting planners, silent segmentation fallback, ICC mishandling in the legacy compositor and channel scaling in the old PDF conversion path.

- Baseline 13 tests passed with installed dependencies. Preserved fixture-based tests and compatibility commands.
- Cycles scene building, multi-light stages and five category drafts rendered. System Blender lacks built-in OIDN; standalone OIDN 2.3.3 installed separately and used for render validation.
- Signed-off asset hashes, native label pixel registration, adaptive editorial layout, and scoped PDF conversion implemented. Reproduced 317.25% on V9 page 1 and measured 298.04% on the same page using the official ECI 300% output profile.
- Retrieved upstream Vazirmatn UI static weights under OFL. Retrieved BiRefNet Lite and Depth Anything V2 ONNX exports and verified the tensor interfaces. Model outputs and full catalog validation in progress.
- Five localized studio hero scenes generated through Cycles with CPU path tracing. Standalone OIDN produced clean comparison images. A textured synthetic GLB was exported and re-imported for verification, including CPU fallback for a Blender build without built-in OIDN.
- Neural segmentation, relative depth and controlled neural enlargement ran on synthetic assets. Evidence and comparisons are under demos/v10/validation.
- A ten-page RGB and CMYK trial edition passed structural preflight. Visual inspection identified that native SKU photos constrained assortment sizes, so new higher-resolution solo images and a revised edition are in progress.
- Final five-category catalog rebuilt from higher-resolution solo images. Visually inspected the ten actual CMYK pages and enlarged assortment pages; checked draft/final and model-derived outputs.
- Final PDF structural preflight passed. Minimum effective PPI 303.47, 300 PPI Ghostscript RIP maximum TAC 298.04%, zero pixels over 300% across 60,415,740 output pixels. All text operators K100. All three UI font weights embedded. Hero-free two-page build passed.
- Final dependency checks and all 22 regression tests passed in the clean Python 3.12 environment. The final archive contains source, visual assets, proofs, test results, dependency locks and capability limits. The commercial release and independent PDF/X checks remain external.
