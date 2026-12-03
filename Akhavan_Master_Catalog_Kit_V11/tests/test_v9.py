import unittest, tempfile
from pathlib import Path
from PIL import Image
import numpy as np
from advanced.color_management import convert_to_cmyk, estimate_tac
from advanced.asset_engine import refine_alpha_edges, grabcut_segment
from advanced.neural_matting import advanced_matting
from advanced.authenticity import protect_label_region
class Regression(unittest.TestCase):
 def test_tac_single_pixel(self):
  im=Image.new('CMYK',(20,20)); im.putpixel((1,1),(255,255,255,255)); self.assertEqual(estimate_tac(im)['status'],'TAC_EXCEEDED')
 def test_icc(self):
  im,meta=convert_to_cmyk(Image.new('RGB',(8,8),'red')); self.assertEqual(im.mode,'CMYK'); self.assertTrue(im.info['icc_profile'])
 def test_alpha(self):
  a=np.zeros((30,30),np.uint8); a[8:22,8:22]=255; b=refine_alpha_edges(a,2); self.assertEqual(b[15,15],255); self.assertEqual(b[0,0],0)
 def test_no_overwrite(self):
  for f in (grabcut_segment,advanced_matting):
   with self.assertRaises(ValueError): f(Path('x.png'),Path('x.png'))
 def test_label(self):
  im=Image.new('RGBA',(10,10),(10,20,30,255)); self.assertEqual(im.tobytes(),protect_label_region(im,(1,1,5,5)).tobytes())
