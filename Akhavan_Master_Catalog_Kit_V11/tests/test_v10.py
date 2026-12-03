import json
import sys
import tempfile
import unittest
from pathlib import Path


from openpyxl import Workbook
from PIL import Image

from advanced.candidates import enhance
from advanced.color_management import ASSET_DIR, convert_to_cmyk, estimate_tac
from advanced.providers import plate
from catalog import inventory, layout

ROOT = Path(__file__).resolve().parents[1]


class PrintRegression(unittest.TestCase):
    def test_v9_tac_excess_is_removed_by_profile(self):
        with Image.open(ROOT/"demos/production/page_01.png") as original:
            stale, _ = convert_to_cmyk(original,ASSET_DIR/"FOGRA39L_coated.icc")
            fixed, _ = convert_to_cmyk(original)
        self.assertEqual(estimate_tac(stale)["max_tac"],317.25)
        self.assertLessEqual(estimate_tac(fixed)["max_tac"],300)
        self.assertTrue(fixed.info["icc_profile"])

    def test_alpha_is_flattened_to_paper(self):
        i = Image.new("RGBA",(1,1),(255,0,0,0))
        c,_ = convert_to_cmyk(i)
        self.assertEqual(c.getpixel((0,0)),(0,0,0,0))

    def test_untagged_cmyk_is_rejected(self):
        with self.assertRaises(ValueError):
            convert_to_cmyk(Image.new("CMYK",(1,1)))


class ArtworkRegression(unittest.TestCase):
    def test_exact_native_label_protection(self):
        source = Image.new("RGBA",(400,600),"white")
        candidate = source.crop((20,30,380,580))
        candidate.putpixel((0,0),(255,255,255,0))
        self.assertTrue(inventory.protected_pixels(source,candidate,(70,90,120,130),(20,30,380,580)))
        candidate.putpixel((51,61),(1,1,1,255))
        self.assertFalse(inventory.protected_pixels(source,candidate,(70,90,120,130),(20,30,380,580)))

    def test_native_upscale_is_review_only(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            Image.new("RGB",(40,60),"gold").save(p/"source.png")
            result = enhance(p/"source.png",p/"candidate.png",scale=2)
            self.assertEqual(result["status"],"REVIEW_REQUIRED")
            self.assertEqual(result["native_size"],[40,60])
            with Image.open(p/"candidate.png") as im:
                self.assertEqual(im.size,(80,120))
                self.assertTrue(im.info["icc_profile"])

    def test_background_provider_never_receives_product_pixels(self):
        with tempfile.TemporaryDirectory() as t:
            parent = Path(t)
            script=parent/"provider.py"
            script.write_text(
                'import sys,json\nfrom PIL import Image\n'
                'd=json.load(open(sys.argv[1]))\n'
                'assert set(d)=={"category","prompt","resolution"}\n'
                'assert "Orange" in d["prompt"]\n'
                'Image.new("RGB",tuple(d["resolution"]),"white").save(sys.argv[2])\n')
            result = plate("beverage",parent/"out.png",command=[sys.executable,str(script)],ingredients=["Orange"])
            self.assertTrue(result["requires_review"])
            with self.assertRaises(ValueError):
                plate("beverage",parent/"other.png",approved=parent/"out.png",digest="wrong")


class EditorialRegression(unittest.TestCase):
    @staticmethod
    def item(id, key, height=180, size=(860,1700)):
        return {"id":id,"product_type":key,"supplier":"Supplier","family":"Legumes","category":"legume",
                "height_mm":height,"source_size":size}

    def test_family_and_variants_stay_together(self):
        group = [self.item("400","chickpea",165),self.item("900","chickpea",218),self.item("300","lentil")]
        other = self.item("200","coffee")
        other["family"] = "Coffee"
        pages = layout.plan(group+[other])
        self.assertEqual([p["family"] for p in pages],["Legumes","Legumes","Coffee","Coffee"])
        self.assertEqual(sorted(x["id"] for p in pages for x in p["items"]),["200","300","400","900"])
        pair = next(p["items"] for p in pages if any(i["id"]=="400" for i in p["items"]))
        self.assertEqual({i["id"] for i in pair},{"400","900"})
        best,scores = layout.photos(pair)
        self.assertGreater(len(scores),1)
        self.assertAlmostEqual(best[2][1][3]/best[2][0][3],218/165)

    def test_low_native_resolution_requires_review(self):
        with self.assertRaises(ValueError):
            layout.photos([self.item("900","chickpea",size=(80,100))])

    def test_excel_preserves_sku_and_reports_duplicate(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            Image.new("RGB",(350,600),"white").save(p/"image.png")
            wb=Workbook()
            ws=wb.active
            ws.title="Inventory"
            ws.append(list(inventory.REQUIRED))
            row=["0012","Supplier","Legumes","chickpea","legume","image.png","Chickpea"]
            ws.append(row)
            path=p/"inputs.xlsx"
            wb.save(path)
            accepted,report=inventory.validate(inventory.read(path),p)
            self.assertFalse(report["errors"])
            self.assertEqual(accepted[0]["id"],"0012")
            self.assertFalse(accepted[0]["verified"])
            ws.append(row)
            wb.save(path)
            _,report=inventory.validate(inventory.read(path),p)
            self.assertEqual(len(report["errors"]),2)


if __name__=="__main__":
    unittest.main()
