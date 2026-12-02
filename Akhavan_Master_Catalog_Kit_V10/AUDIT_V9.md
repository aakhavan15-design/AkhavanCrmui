# V9 audited integration — not final commercial release
Compared incoming Grok ZIP against V8 with references: no removed files; 8 modified existing files plus 5 new files. Kept original assets and references. All original 8 tests passed before changes; 13 tests passed after changes. Re-rendered two synthetic pages; inspected page 1: flat synthetic bottles, not a photographic quality demonstration. No supplier photos or approved GLB models supplied for this run.

## Fixed
- ICC conversion now uses embedded input profile, applies requested black-point compensation, embeds destination profile and composites RGBA onto white. Untagged CMYK rejected.
- TAC now scans every pixel, rather than sampling. Actual fixture conversion exceeds 300% (317.25%); do not release for print. Obtain printer-approved 300% profile or validated separation workflow, not arbitrary channel clipping.
- Alpha edge refinement no longer replaces all soft interior alpha with a binary distance field.
- Both segmentation entry points reject overwriting source.
- Missing approved font fails instead of silently falling back. Empty editorial plan fails before rendering. Low effective PPI flagged. Page PNG tagged sRGB.
- Authenticity comparisons always require review; label helper no longer changes alpha. It does not enforce a generative mask.

## Remaining / not certified
- Neural matting and depth model stubs remain external; classical heuristics are not neural inference. Transparent products need reviewed masks or approved 3D assets.
- Blender not installed; Cycles script not run. No physical relighting, real AO, or verified 3D reconstruction.
- Adaptive layout remains row-based, not intelligent editorial art direction. Single-block groups require editorial content; no automated hero generation. Relative physical scale and Persian/English production typography need real assets and review.
- pikepdf absent; PDF/X, font embedding and full PDF preflight not certified. Existing preflight is screening only. No commercial PDF delivered.
- Reference PDF must be read before creative work. Whitex is grouping guidance only. Synthetic demo does not meet visual reference quality.
