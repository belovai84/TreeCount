import unittest
import numpy as np
from treecount_crowns import (segment_crowns,boundary_rings,watershed_masked,
                              ai_matches,merge_shallow_saddles,find_seeds)
from treecount_engine import TREE,UNCERTAIN,BUILDING,counts
from treecount_ai import Box

class CrownTests(unittest.TestCase):
    def setUp(self):
        self.y,self.x=np.mgrid[:120,:120];self.rgb=np.full((3,120,120),90.,dtype='float32');self.rgb[1]=170
        self.mask=np.ones((120,120),bool);self.params=[1.5,1.25,.25,25];self.res=.25
    def dome(self,cx,cy,s=120,h=8):return h*np.exp(-((self.x-cx)**2+(self.y-cy)**2)/s)
    def segment(self,z,**kw):return segment_crowns(z,self.rgb,self.mask,self.res,self.params,**kw)
    def test_tall_tree_not_clipped(self):
        r=self.segment(self.dome(60,60,h=45));self.assertEqual(counts(r.points),(1,0,0));self.assertAlmostEqual(r.points[0].height_m,45.)
    def test_minimum_mature_height_and_outlier(self):
        self.params=[10,1.25,.25,25]
        z=np.maximum(self.dome(35,40,h=7),self.dome(80,80,h=28));r=self.segment(z)
        self.assertEqual(counts(r.points),(1,0,0));self.assertGreater(r.points[0].height_m,10)
        r=self.segment(self.dome(60,60,h=110));self.assertEqual(counts(r.points),(0,1,0));self.assertAlmostEqual(r.points[0].height_m,110.)
    def test_one_round_crown(self):
        r=self.segment(self.dome(50,50));self.assertEqual(counts(r.points),(1,0,0));p=r.points[0]
        self.assertTrue(p.contours);self.assertEqual(p.contours[0][0],p.contours[0][-1]);self.assertGreater(p.area_m2,1.5)
    def test_two_touching_crowns(self):
        r=self.segment(np.maximum(self.dome(42,60),self.dome(68,60,h=7)))
        self.assertEqual(counts(r.points),(2,0,0));self.assertNotEqual(r.points[0].x,r.points[1].x)
    def test_shallow_peaks_merge(self):
        z=np.maximum(self.dome(50,60,s=100),self.dome(57,60,s=100,h=7.8))
        a=self.segment(z,prominence=.25);b=self.segment(z,prominence=.65)
        self.assertEqual(len(a.points),2);self.assertEqual(len(b.points),1);self.assertEqual(b.stats['crown_merged'],1)
        self.assertAlmostEqual(sum(p.area_m2 for p in a.points),b.points[0].area_m2)
    def test_no_low_crop(self):
        r=self.segment(np.ones_like(self.x)*.5);self.assertEqual(len(r.points),0)
    def test_small_segment_reported(self):
        z=np.zeros_like(self.x,dtype=float);z[10:12,10:12]=8
        r=self.segment(z,min_area=3.0);self.assertEqual(len(r.points),0);self.assertEqual(r.stats['crown_removed_small'],1)
    def test_large_crown_review(self):
        r=self.segment(self.dome(60,60,s=450),max_area=20);self.assertEqual(counts(r.points),(0,1,0))
    def test_gray_flat_roof(self):
        self.rgb[:]=120;z=np.zeros_like(self.x,dtype=float);z[20:40,20:50]=5
        r=self.segment(z);self.assertEqual(counts(r.points),(0,0,1))
        self.assertEqual(counts(self.segment(z,building_filter=False).points),(0,1,0))
    def test_dark_round_tree_eligible_for_ai_support(self):
        self.rgb[:]=100;z=self.dome(60,60)
        baseline=self.segment(z);self.assertEqual(counts(baseline.points),(0,1,0))
        with_ai=self.segment(z,boxes=[Box(45,45,75,75,.9)]);self.assertEqual(counts(with_ai.points),(1,0,0));self.assertEqual(with_ai.stats['crown_ai_supported'],1)
    def test_no_ai_does_not_veto_green_crown(self):
        self.assertEqual(counts(self.segment(self.dome(60,60),boxes=[]).points),(1,0,0))
    def test_ai_cannot_override_clear_roof_to_red(self):
        self.rgb[:]=120;z=np.zeros_like(self.x,dtype=float);z[20:40,20:50]=5
        r=self.segment(z,boxes=[Box(20,20,50,40,.95)]);self.assertEqual(counts(r.points),(0,1,0))
    def test_mask_gap_blocks_flood(self):
        z=np.ones((12,12))*5;mask=np.ones_like(z,dtype=bool);mask[:,6]=False
        labels=watershed_masked(z,mask,[(5,3),(5,9)],np.zeros_like(z));self.assertTrue(np.all(labels[:,6]==0));self.assertTrue(np.all(labels[:,:6]==1));self.assertTrue(np.all(labels[:,7:]==2))
    def test_flat_maximum_single_seed(self):
        z=np.zeros((20,20));z[2:18,2:18]=4;mask=z>0
        seeds,active=find_seeds(z,mask,.25,1.5,1.25);self.assertEqual(len(seeds),1);self.assertEqual(active.sum(),mask.sum())
    def test_disconnected_adjacent_component_keeps_seed(self):
        z=np.zeros((10,20));z[2:8,3:7]=4;z[2:8,8:12]=6;mask=z>0
        seeds,_=find_seeds(z,mask,.25,1.5,3);self.assertEqual(len(seeds),2)
    def test_masked_pixels_never_segmented(self):
        z=self.dome(60,60);self.mask[:,60]=False;r=self.segment(z)
        self.assertTrue(all(int(p.x)!=60 for p in r.points));self.assertEqual(len(r.points),2)
    def test_boundary_hole_preserved_and_area(self):
        m=np.ones((5,5),bool);m[1:4,1:4]=False;rings,perimeter=boundary_rings(m,3,7)
        self.assertEqual(len(rings),2);self.assertEqual(perimeter,32)
        def signed(r):return sum(x*y2-y*x2 for (x,y),(x2,y2) in zip(r,r[1:]))/2
        self.assertEqual(sum(signed(r) for r in rings),16)
    def test_one_ai_box_supports_at_most_one_segment(self):
        labels=np.zeros((20,20),int);labels[2:18,2:10]=1;labels[2:18,10:18]=2
        self.assertEqual(len(ai_matches(labels,[Box(2,2,18,18,.9)],.25)),1)
    def test_merge_limit_respected(self):
        z=np.maximum(self.dome(50,60,s=500),self.dome(59,60,s=500,h=7.8))
        a=self.segment(z,max_area=150,prominence=1);b=self.segment(z,max_area=400,prominence=1)
        self.assertEqual(len(a.points),2);self.assertEqual(len(b.points),1)

if __name__=='__main__':unittest.main()
