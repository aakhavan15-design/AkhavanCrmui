import unittest,tempfile,os
from pathlib import Path
from PIL import Image
from prepare_assets import prepare
from visual_engine import tonal_field,shadow_asset
class Core(unittest.TestCase):
    def test_assets(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t); (p/'src').mkdir(); im=Image.new('RGBA',(100,200)); im.paste((20,30,40,255),(10,20,90,180)); im.save(p/'src/pdf_001.png')
            r=prepare(p/'src',out=p/'cut'); self.assertEqual(r[0]['pixels'],[80,160]); self.assertEqual(Image.open(p/'cut/p001.png').getpixel((0,0)),(20,30,40,255))
    def test_visual(self):
        old=os.getcwd()
        with tempfile.TemporaryDirectory() as t:
            try:
                os.chdir(t); im=Image.open(tonal_field('#bb6600',25.4,25.4)); self.assertEqual(im.size,(300,300)); self.assertNotEqual(im.getpixel((0,0)),im.getpixel((100,100))); a=Image.open(shadow_asset(20,5)).getchannel('A'); self.assertGreater(a.getextrema()[1],a.getextrema()[0])
            finally: os.chdir(old)
if __name__=='__main__': unittest.main()
