import unittest
from plan_catalog import plan
class PlanTest(unittest.TestCase):
    def items(self,n): return [dict(id=str(i),supplier='A',family='B',image='x',product_type=str(i//2)) for i in range(n)]
    def test_coverage(self):
        items=self.items(17); pages=plan(items,8); self.assertEqual(len(pages),3); self.assertEqual(sorted(x['id'] for p in pages for x in p['skus']),sorted(x['id'] for x in items))
        for t in {x['product_type'] for x in items}: self.assertEqual(sum(any(x['product_type']==t for x in p['skus']) for p in pages),1)
    def test_minimum(self): self.assertEqual(len(plan(self.items(2))),2)
    def test_maximum(self): self.assertRaises(ValueError,plan,self.items(40),8)
    def test_duplicate(self):
        x=self.items(1)[0]; self.assertRaises(ValueError,plan,[x,x])
