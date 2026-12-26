import unittest
import numpy as np
from PIL import Image
from treecount_ai import (Box, nms, fuse_boxes, check_box, analysis_dimensions,
                          grid_dimensions, cached_boxes, score_floor)
from treecount_engine import TREE, UNCERTAIN, BUILDING, counts

class FusionTests(unittest.TestCase):
    def setUp(self):
        self.h=np.zeros((80,80),dtype='float32');self.rgb=np.full((3,80,80),100,dtype='float32')
        self.rgb[1]=160;self.photo=np.ones((80,80),dtype=bool)
        self.params=[1.5,1.25,.25,25];self.res=.25
    def fuse(self,boxes,peaks,threshold=.5,filter_on=True):
        return fuse_boxes(boxes,self.h,self.rgb,self.photo,peaks,self.res,self.params,threshold,filter_on)
    def elevated(self):self.h[8:24,8:24]=5
    def test_multiple_height_peaks_one_ai_tree(self):
        self.elevated();r=self.fuse([Box(8,8,24,24,.9)],[(12,12),(18,18),(20,12)])
        self.assertEqual(counts(r.points),(1,0,0));self.assertEqual(r.stats['ai_confirmed'],1)
    def test_low_crop_ai_rejected(self):
        r=self.fuse([Box(8,8,24,24,.95)],[])
        self.assertEqual(len(r.points),0);self.assertEqual(r.stats['ai_low_height'],1)
    def test_height_only_yellow_not_red(self):
        self.elevated();r=self.fuse([],[(12,12)])
        self.assertEqual(counts(r.points),(0,1,0));self.assertEqual(r.stats['height_only'],1)
    def test_uncertain_ai_kept(self):
        self.elevated();r=self.fuse([Box(8,8,24,24,.4)],[(12,12)])
        self.assertEqual(counts(r.points),(0,1,0));self.assertIsNotNone(r.points[0].bbox)
    def test_missing_height_kept_for_review(self):
        self.h[:]=np.nan;r=self.fuse([Box(8,8,24,24,.9)],[])
        self.assertEqual(counts(r.points),(0,1,0));self.assertEqual(r.stats['ai_low_height'],0)
    def test_missing_photo_rejected(self):
        self.photo[8:24,8:24]=False;r=self.fuse([Box(8,8,24,24,.9)],[])
        self.assertEqual(r.stats['ai_outside'],1);self.assertEqual(len(r.points),0)
    def test_nearby_distinct_boxes_remain_two(self):
        self.h[8:24,8:24]=5;self.h[8:24,24:40]=5
        r=self.fuse([Box(8,8,24,24,.9),Box(24,8,40,24,.85)],[(13,13),(13,30)])
        self.assertEqual(counts(r.points),(2,0,0))
    def test_shared_single_peak_not_two_red(self):
        self.h[8:24,8:32]=5
        r=self.fuse([Box(8,8,24,24,.9),Box(18,8,34,24,.8)],[(13,20)])
        self.assertEqual(counts(r.points),(1,1,0))
    def test_roof_filter_height_only(self):
        self.h[:]=5;self.rgb[:]=120
        r=self.fuse([],[(30,30)])
        self.assertEqual(counts(r.points),(0,0,1))
    def test_conflicting_strong_ai_roof_yellow(self):
        self.h[:]=5;self.rgb[:]=120
        r=self.fuse([Box(20,20,40,40,.9)],[(30,30)])
        self.assertEqual(counts(r.points),(0,1,0))
    def test_weak_ai_roof_blue(self):
        self.h[:]=5;self.rgb[:]=120
        r=self.fuse([Box(20,20,40,40,.4)],[(30,30)])
        self.assertEqual(counts(r.points),(0,0,1))
    def test_filter_off_does_not_mark_blue(self):
        self.h[:]=5;self.rgb[:]=120
        r=self.fuse([Box(20,20,40,40,.4)],[(30,30)],filter_on=False)
        self.assertEqual(counts(r.points),(0,1,0))
    def test_duplicate_boxes_suppressed(self):
        r=nms([Box(5,5,20,20,.8),Box(6,6,20,20,.9),Box(30,30,40,40,.7)],80,80)
        self.assertEqual([b.score for b in r],[.9,.7])
    def test_bbox_clipping_and_rescaling(self):
        b=Box(-5,2,20,21,.8).clipped(16,16).scaled(2,3)
        self.assertEqual(b.bounds,(0,6,32,48))
    def test_physical_scale_and_cap(self):
        self.assertEqual(analysis_dimensions(15000,10000,.02,.1),(3000,2000))
        self.assertEqual(grid_dimensions(1200,1000,.25,.1),(3000,2500))
        w,h=grid_dimensions(100000,100000,.25,.05)
        self.assertLessEqual(w*h,20_010_000)
    def test_raw_detection_cache(self):
        called=[];cache={};progress=[]
        def make():called.append('image');return Image.new('RGB',(16,16))
        def predict(image,patch,progress):called.append('AI');return [Box(1,1,4,4,.4)]
        a=cached_boxes(cache,('test',),make,400,progress.append,predict)
        b=cached_boxes(cache,('test',),make,400,progress.append,predict)
        self.assertEqual(a,b);self.assertEqual(called,['image','AI']);self.assertIn('cached',progress)

if __name__=='__main__':unittest.main()
