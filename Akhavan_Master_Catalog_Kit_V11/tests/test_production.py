import tempfile, unittest
from pathlib import Path
from PIL import Image, ImageDraw
from advanced.production import segment

class Production(unittest.TestCase):
    def test_segment(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            im = Image.new("RGB", (120, 120), "white")
            ImageDraw.Draw(im).rectangle((35, 25, 85, 95), fill="red")
            im.save(p / "a.png")
            r = segment(p / "a.png", p / "b.png", (20, 10, 80, 100))
            self.assertIn(r["status"], ("REVIEW_REQUIRED", "LOW_CONFIDENCE_REVIEW"))
            self.assertIn("confidence", r)
            b = Image.open(p / "b.png")
            # center of cropped result should be opaque red
            cx, cy = b.size[0] // 2, b.size[1] // 2
            self.assertEqual(b.getpixel((cx, cy))[3], 255)
