"""Generate a GLB of the synthetic detergent model for import validation."""
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"advanced"))
from fixture_scene import bottles, label

bpy.ops.wm.read_factory_settings(use_empty=True)
art = label(ROOT/"demos/fixtures/scenes/detergent_0.png")
bottles("detergent",(0,0,0),2.12,.4,art,0)
target = Path(sys.argv[sys.argv.index("--")+1])
bpy.ops.export_scene.gltf(filepath=str(target),export_format="GLB")
