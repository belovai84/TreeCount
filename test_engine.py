"""Synthetic regression tests: python -m unittest -v test_engine."""
import unittest
import numpy as np
from treecount_engine import (Candidate, TREE, UNCERTAIN, BUILDING, counts, visible,
                              nearest, confirm, roof_like, classify_height)


class RoofTests(unittest.TestCase):
    def setUp(self):
        self.res=.25
        self.y,self.x=np.mgrid[-5:5.25:.25,-5:5.25:.25]
        self.center=20
        self.valid=np.ones(self.x.shape,dtype=bool)
        self.gray=np.full((3,*self.x.shape),120,dtype='float32')
        self.green=self.gray.copy(); self.green[1]=170
        self.params=[1.5,1.25,.25,25]
        self.lowgreen=np.zeros_like(self.x)
        self.highgreen=np.ones_like(self.x)

    def roof(self,z,rgb=None,strength=50,valid=None, r=None,c=None):
        return roof_like(z,self.gray if rgb is None else rgb,self.valid if valid is None else valid,
                         self.center if r is None else r,self.center if c is None else c,
                         self.res,1.5,strength)

    def classify(self,z,filter_on=True,mode='Hybrid',rgb=None,veg=None):
        return classify_height(z,self.gray if rgb is None else rgb,self.valid,self.center,self.center,
                               self.lowgreen if veg is None else veg,self.params,mode,filter_on,50,self.res)

    def test_flat_roof(self):
        z=np.full_like(self.x,5.)
        self.assertTrue(self.roof(z))
        self.assertEqual(self.classify(z),BUILDING)
        self.assertEqual(self.classify(z,filter_on=False),UNCERTAIN)
        self.assertEqual(self.classify(z,mode='3D'),TREE)

    def test_sloped_roof(self):
        self.assertTrue(self.roof(6+.4*self.x+.2*self.y))

    def test_gabled_roof(self):
        axis=.92388*self.x+.38268*self.y
        self.assertTrue(self.roof(7-.65*np.abs(axis)))

    def test_greenhouse_barrel_roof(self):
        self.assertTrue(self.roof(4.5-.55*self.x**2))

    def test_dark_round_crown(self):
        z=8-.8*(self.x**2+self.y**2)
        self.assertFalse(self.roof(z))
        self.assertEqual(self.classify(z),UNCERTAIN)

    def test_green_crown_never_reclassified(self):
        # Even a smooth crown with strong vegetation stays red.
        z=8-.2*(self.x**2+self.y**2)
        self.assertFalse(self.roof(z,self.green))
        self.assertEqual(self.classify(z,rgb=self.green,veg=self.highgreen),TREE)

    def test_rough_non_green_crown(self):
        rng=np.random.default_rng(42)
        z=7-.6*(self.x**2+self.y**2)+rng.normal(0,.6,self.x.shape)
        self.assertFalse(self.roof(z))

    def test_missing_data_or_border(self):
        z=np.full_like(self.x,5.)
        valid=self.valid.copy(); valid[:20]=False
        self.assertFalse(self.roof(z,valid=valid))
        self.assertFalse(self.roof(z,r=1,c=1))

    def test_low_or_invalid_height(self):
        z=np.full_like(self.x,.2)
        self.assertIsNone(self.classify(z))
        z[self.center,self.center]=np.nan
        self.assertIsNone(self.classify(z))

    def test_strength_is_monotonic(self):
        rng=np.random.default_rng(4)
        z=5+.23*rng.standard_normal(self.x.shape)
        outcomes=[self.roof(z,strength=s) for s in (0,25,50,75,100)]
        self.assertEqual(outcomes,sorted(outcomes))
        self.assertFalse(outcomes[0]); self.assertTrue(outcomes[-1])

    def test_counts_visibility_and_manual_confirmation(self):
        a,b,c=Candidate(1,1,TREE),Candidate(5,5,UNCERTAIN),Candidate(10,10,BUILDING)
        points=[a,b,c]
        self.assertEqual(counts(points),(1,1,1))
        self.assertEqual(visible(points),[a,b])
        self.assertEqual(visible(points,False,True),[a,c])
        self.assertIsNone(nearest(visible(points),10,10,1))
        self.assertEqual(nearest(visible(points,True,True),10,10,1),c)
        points[2]=confirm(c)
        self.assertEqual(counts(points),(2,1,0))


if __name__=='__main__': unittest.main()
