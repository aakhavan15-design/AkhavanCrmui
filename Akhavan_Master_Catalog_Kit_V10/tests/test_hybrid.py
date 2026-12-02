import unittest,json
from pathlib import Path
from advanced.hybrid import run
class HybridTest(unittest.TestCase):
 def test_render_and_reject(self):
  p=Path(__file__).resolve().parents[1]/'demos'; s=json.loads((p/'hybrid.json').read_text()); im,r=run(s,p); self.assertEqual(im.size,(1200,850)); self.assertEqual(len(r),3); s['products'][0]['approved_sha256']='bad'; self.assertRaises(ValueError,run,s,p)
