import tempfile
import unittest
from pathlib import Path

from PIL import Image,ImageDraw

from catalog.inventory import protected_pixels,exif_image
from editorial.assets import cache_id,white_matte
from editorial import direction,intelligence,solver,critic
from editorial.strategies import STRATEGIES
from editorial.book import safe_number,facing_pdf

import fitz


def item(i, brand="A", type_=None, ingredients=()):
    return {"id":str(i),"supplier":"Sup","brand":brand,"family":"Legumes","product_type":type_ or str(i),
            "semantic_category":"legume","name_en":"Beans", "name_fa":"لوبیا",
            "source_size":(360,712),"ingredients":ingredients,"material":"paper",
            "verified":True,"ingredient_evidence":"verified list"}


class IntelligenceTest(unittest.TestCase):
    def test_graph_brand_separation_and_variant_identity(self):
        items=[item(1,type_="bean"),item(2,type_="bean"),item(3,"B","bean")]
        family,report=intelligence.graph(items)
        self.assertEqual(len(family),2)
        self.assertIn(["1","2"],report["variant_groups"])
        self.assertIn(["3"],report["variant_groups"])

    def test_unknown_and_unicode_lookup(self):
        self.assertIsNone(intelligence.verified("unknown"))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"كافه").mkdir()
            (root/"كافه"/"café.txt").write_text("a")
            self.assertTrue(intelligence.resolve_archive_asset(root,"كافه/cafe\u0301.txt").exists())
            with self.assertRaises(ValueError):
                intelligence.resolve_archive_asset(root,"../bad")

    def test_ingredients_require_evidence_and_exclude_detergents(self):
        p=item(1,ingredients=("tomato",))
        p["ingredient_evidence"]=None
        self.assertFalse(direction.plan([p]).ingredients)
        p["ingredient_evidence"]="label"
        self.assertEqual(direction.plan([p]).ingredients,("tomato",))
        p["semantic_category"]="detergent"
        self.assertFalse(direction.plan([p]).ingredients)


class CreativeTest(unittest.TestCase):
    def test_strategy_library_varies_across_counts(self):
        self.assertEqual(len(STRATEGIES),32)
        signatures=[]
        for s in STRATEGIES:
            signatures.append((s.field,tuple(tuple((round(x,3),round(y,3)) for x,y in s.centers(n))
                                             for n in range(s.minimum,s.maximum+1))))
        self.assertEqual(len(set(signatures)),32)

    def test_solver_hard_constraints_and_seed(self):
        items=[item(i) for i in range(4)]
        self.assertEqual(solver.candidates(items,direction.plan(items),seed=22),
                         solver.candidates(items,direction.plan(items),seed=22))
        options=solver.candidates(items,direction.plan(items),seed=22)
        self.assertGreaterEqual(len(set(c.strategy for c in options)),7)
        for c in options:
            self.assertTrue(solver.geometry(c.slots,c.width))
            self.assertEqual(len({s.id for s in c.slots}),len(items))
            self.assertGreaterEqual(min(712*25.4/s.h for s in c.slots),300)

    def test_preserve_verified_relative_dimensions(self):
        items=[item(1),item(2)]
        items[0]["height_mm"]=120
        items[1]["height_mm"]=160
        for c in solver.candidates(items,direction.plan(items)):
            h={s.id:s.h for s in c.slots}
            self.assertAlmostEqual(h["2"]/h["1"],160/120)

    def test_intact_variants_and_budget_conflict(self):
        items=[item(1,type_="bean"),item(2,type_="bean"),item(3)]
        sections=solver.paginate(items,{"A":{"exact":2,"capacity":2}})
        self.assertEqual(len(sections[0]["pages"]),2)
        self.assertTrue(any({p["id"] for p in page}=={"1","2"} for page in sections[0]["pages"]))
        with self.assertRaises(ValueError):
            solver.paginate(items,{"A":{"exact":3,"capacity":1}})

    def test_visual_critic_uses_raster_pixels(self):
        white=Image.new("RGB",(200,300),"white")
        sig=white.copy()
        ImageDraw.Draw(sig).rectangle((27,50,96,226),fill="navy")
        self.assertNotEqual(critic.image_metrics(white),critic.image_metrics(sig))

    def test_white_matte_keeps_registered_label_and_silhouette(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            raw=Image.new("RGB",(200,300),"white")
            d=ImageDraw.Draw(raw)
            d.rectangle((45,25,156,275),fill="#34251c")
            d.rectangle((60,86,123,136),fill="white")
            raw.save(p/"source.png")
            data=white_matte(p/"source.png",p/"candidate.png")
            cut=exif_image(p/"candidate.png")
            self.assertTrue(protected_pixels(raw,cut,data["label_box"],data["candidate_crop"]))
            self.assertEqual(cut.getpixel((0,0))[3],0)
            self.assertEqual(cut.getpixel((77,100))[3],255)

    def test_cache_identity_and_spread_dimensions(self):
        self.assertEqual(cache_id({"a":1,"b":2}),cache_id({"b":2,"a":1}))
        self.assertNotEqual(cache_id({"a":1}),cache_id({"a":2}))
        self.assertEqual(safe_number("12",True),"۱۲")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            doc=fitz.open()
            for word in ("First","Second"):
                page=doc.new_page(width=176*72/25.4,height=246*72/25.4)
                page.insert_text((100,100),word)
            doc.save(root/"pages.pdf")
            doc.close()
            facing_pdf(root/"pages.pdf",root/"facing.pdf",True,root/"thumbs")
            with fitz.open(root/"facing.pdf") as spread:
                self.assertEqual(len(spread),1)
                self.assertAlmostEqual(spread[0].rect.width*25.4/72,340,places=3)
                words={w[4]:w[0] for w in spread[0].get_text("words")}
                self.assertGreater(words["First"],words["Second"])


if __name__=="__main__":
    unittest.main()
