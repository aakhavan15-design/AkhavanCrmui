# Graphics engines

See [V10 production commands](../docs/OPERATIONS.md) and [the capability matrix](../docs/CAPABILITIES_V10.md).

- `cycles.py` runs inside Blender. It supports color-managed studio renders of hash-approved GLBs, cameras, stages, area lights and synthetic scene fixtures. `external.py` stages and verifies renders.
- `neural.py` runs the supported BiRefNet and Depth Anything ONNX exports. `candidates.py` emits reviewed perspective, sharpening and bounded enlargement candidates.
- `providers.py` obtains background-only proposals; `hybrid.py` layers approved product photographs with approximate shadows. The order and geometry come from explicit placement.
- `color_management.py` applies LittleCMS transforms. `print_engine.py` produces TIFF and RGB soft-proof outputs and ink/round-trip reports.
- Compatibility asset segmentation, 2D effects and proof-layout tools remain available. Historical status descriptions apply to their earlier releases.
