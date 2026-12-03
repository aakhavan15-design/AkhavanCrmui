"""Regression checks for the canonical creative workflow."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from creative import export, inputs, lighting, policy, rendering, scene
from editorial import critic, staging
from editorial.solver import Candidate

ROOT=Path(__file__).resolve().parents[1]/"creative"


class CreativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.products=inputs.product_inventory(ROOT/"proofs"/"inventory.json")
        cls.library=inputs.library(ROOT/"props"/"library.json")
        cls.peach=inputs.read(ROOT/"proofs"/"01-peach.json","scene")
        cls.legumes=inputs.read(ROOT/"proofs"/"03-legumes.json","scene")

    def test_white_legacy_and_alpha_creative(self):
        canvas,info=staging.stage(Candidate("example","oval",(),0,1,20,20),[],type("Brief",(),{"ingredients":()})(),{},"left")
        self.assertEqual(canvas.getextrema(),((255,255),)*3)
        self.assertEqual(info["substrate"],"white")
        layers,_,_=scene.validate(self.peach,self.products,self.library)
        art,_=rendering.compose(self.peach,layers,90)
        self.assertEqual(art.getchannel("A").getextrema(),(0,255))
        self.assertEqual(rendering.flatten(art).getpixel((0,0)),(255,255,255))

    def test_seven_hero_formats_and_registered_product_pixels(self):
        types=set()
        for path in sorted((ROOT/"proofs").glob("0*.json")):
            design=inputs.read(path,"scene")
            layers,pages,_=scene.validate(design,self.products,self.library)
            for layer in layers:
                if layer.label:
                    restored=scene.rgba(layer.asset["asset"]).crop(layer.source_box)
                    self.assertEqual(layer.image.tobytes(),restored.tobytes())
            types.update(h["format"] for h in design["heroes"])
            self.assertTrue(all(p["heroes"] for p in pages))
        self.assertEqual(types,{"full-page","half-page","mini","group","spread","asymmetric","ingredient-integrated"})

    def test_protect_product_from_grade_and_unverified_ingredient(self):
        design=deepcopy(self.peach)
        next(l for l in design["layers"] if l["kind"]=="product")["grade"]=1.2
        with self.assertRaisesRegex(ValueError,"product pixels"):
            scene.validate(design,self.products,self.library)
        design=deepcopy(self.peach)
        next(l for l in design["layers"] if l["kind"]=="ingredient")["asset"]="cinnamon"
        with self.assertRaisesRegex(ValueError,"verified relationship"):
            scene.validate(design,self.products,self.library)

    def test_protect_product_and_typography_during_rtl_splitting(self):
        design=deepcopy(self.legumes)
        next(l for l in design["layers"] if l["kind"]=="product")["anchor"][0]=174
        with self.assertRaisesRegex(ValueError,"spiral region"):
            scene.validate(design,self.products,self.library)
        design=deepcopy(self.legumes)
        design["pages"].reverse()
        with self.assertRaisesRegex(ValueError,"even right"):
            scene.validate(design,self.products,self.library)

    def test_matte_and_blur_gate(self):
        x,y=np.meshgrid(np.linspace(-1,1,260),np.linspace(-1,1,200))
        alpha=np.uint8(np.exp(-5*(x*x+y*y))*255)
        blob=Image.new("RGBA",(260,200),(160,94,58))
        blob.putalpha(Image.fromarray(alpha))
        self.assertTrue(scene.diffuse_field(blob))
        layers,_,_=scene.validate(self.peach,self.products,self.library)
        stone=next(p for p in layers if p.spec["kind"]=="surface")
        self.assertFalse(scene.diffuse_field(stone.image))

    def test_native_resolution_and_hero_gate(self):
        design=deepcopy(self.peach)
        next(l for l in design["layers"] if l["kind"]=="product")["height_mm"]=110
        with self.assertRaisesRegex(ValueError,"native 300 PPI"):
            scene.validate(design,self.products,self.library)
        design=deepcopy(self.peach)
        design["heroes"].clear()
        with self.assertRaisesRegex(ValueError,"integrated hero"):
            scene.validate(design,self.products,self.library)

    def test_section_budget_and_edition_sku_gate(self):
        _,rows,_=scene.validate(self.legumes,self.products,self.library)
        for i,row in enumerate(rows,4):
            row["number"]=i
        known={sku:{"section":"chavil-legumes","group":group,"variant_group":group}
               for group,row in zip(("chickpea","kidney"),rows) for sku in row["skus"]}
        self.assertEqual(policy.validate_edition({"approved":known},rows)["approved_skus"],4)
        one_page=deepcopy(rows)
        one_page[0]["skus"]+=one_page.pop()["skus"]
        with self.assertRaisesRegex(ValueError,"allocation"):
            policy.validate_edition({"approved":known},one_page)
        rows[0]["skus"].append(rows[0]["skus"][0])
        with self.assertRaisesRegex(ValueError,"duplicates"):
            policy.validate_edition({"approved":known},rows)

    def test_measurement_honesty_and_provider_request(self):
        layers,_,notes=scene.validate(self.legumes,self.products,self.library)
        self.assertTrue(any("supplier package measurements" in text for text in notes))
        pair=self.legumes["scale"][0]
        with self.assertRaisesRegex(ValueError,"approved dimension evidence"):
            scene.validate_scale({**pair,"basis":"measured"},{l.spec["id"]:l for l in layers},[])
        result=lighting.design_request([self.products["IST-0223"]])
        self.assertEqual(result["product_directions"][0]["verified_ingredients"],["peach"])
        self.assertIn("exclude all packaging",result["asset_response"])

    def test_layer_svg_handoff_and_hash_bound_review(self):
        layers,_,_=scene.validate(self.peach,self.products,self.library)
        with tempfile.TemporaryDirectory() as work:
            folder=Path(work)
            _,art=rendering.compose(self.peach,layers,70,folder)
            rendering.write_svg(folder/"editable.svg",self.peach,art)
            data=(folder/"editable.svg").read_text()
            self.assertIn("IST-0223.png",data)
            self.assertIn("fresh-peach-shadow.png",data)
            self.assertIn("direction=\"rtl\"",data)
        meta={"proof_sha256":"a","technical_checks":{"authenticity":True}}
        findings={k:{"status":"approved","note":"Reviewed preview"} for k in critic.QA_CRITERIA}
        review={"proof_sha256":"a","reviewer":"Technical test","criteria":findings}
        self.assertTrue(export.verify_review(meta,review))
        with self.assertRaisesRegex(ValueError,"SHA-256"):
            export.verify_review(meta,{**review,"proof_sha256":"stale"})
