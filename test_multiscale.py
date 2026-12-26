import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
from treecount_engine import Candidate,TREE,UNCERTAIN,BUILDING
from treecount_ai import Box
from treecount_multiscale import (Appearance, Cluster, scale_plan, clean_boxes, merge_scales, appearance,
    classify_clusters, fuse_height, multiscale_analysis)

class MultiTests(unittest.TestCase):
    def test_scales_and_caps(self):
        plan=scale_plan(15000,10000,.05)
        self.assertEqual(len(plan),2) # 5 and 10 cm collapse to the same memory-capped resolution
        self.assertEqual(len(scale_plan(12000,10000,.02)),3)
        self.assertTrue(all(w*h<=20_010_000 and max(w,h)<=8192 for w,h,_ in plan))
        self.assertTrue(all(g>=.05 for _,_,g in plan))
        self.assertEqual(len(scale_plan(300,300,.20)),1)
        self.assertTrue(all(g is None for w,h,g in scale_plan(300,300,None)))
    def test_distinct_scales_counted_not_duplicate_pass(self):
        b=Box(10,10,30,30,.4)
        groups,d,bridges=merge_scales([[b,b],[b]])
        self.assertEqual(len(groups),1);self.assertEqual(groups[0].scales,{0,1});self.assertEqual(d,2)
    def test_broad_coarse_box_cannot_collapse_two_fine_crowns(self):
        a,b=Box(10,10,30,30,.4),Box(25,10,45,30,.4)
        groups,d,bridges=merge_scales([[a,b],[Box(7,7,48,33,.8)]])
        self.assertEqual(len(groups),2);self.assertEqual(bridges,1);self.assertEqual(d,0)
    def test_adjacent_overlapping_crowns_preserved(self):
        groups,_,_=merge_scales([[Box(0,0,20,20,.5)],[Box(10,0,30,20,.5)]])
        self.assertEqual(len(groups),2)
    def test_nested_same_center(self):
        a=Box(10,10,20,20,.4);b=Box(0,0,30,30,.8)
        groups,d,_=merge_scales([[a],[b]])
        self.assertEqual(len(groups),1);self.assertEqual(groups[0].box,a);self.assertEqual(d,1)
    def test_invalid_predictions(self):
        b=clean_boxes([Box(-3,0,10,10,.5),Box(0,0,4,4,float('nan')),Box(1,1,1,4,.9),Box(9,9,10,10,.01)],10,10,.25)
        self.assertEqual(len(b),1);self.assertEqual(b[0].x1,0)
    def test_appearance_color_texture_and_shape(self):
        rng=np.random.default_rng(42);rgb=np.zeros((80,80,3),np.uint8)
        rgb[:,:,0]=rng.integers(30,80,(80,80));rgb[:,:,1]=rng.integers(100,190,(80,80));rgb[:,:,2]=rng.integers(20,65,(80,80))
        img=Image.fromarray(rgb)
        ev=appearance(img,Box(0,0,80,80,.5))
        self.assertTrue(ev.strong)
        self.assertTrue(appearance(Image.new('RGB',(80,80),'gray'),Box(0,0,80,80,.9)).weak)
        self.assertEqual(appearance(Image.new('RGB',(80,80),'black'),Box(0,0,80,80,.9)).coverage,0)
        self.assertFalse(appearance(img,Box(0,0,8,80,.9)).strong)
    def test_evidence_support_and_conflict(self):
        img=Image.new('RGB',(100,100));b=Box(10,10,30,30,.22)
        with patch('treecount_multiscale.appearance',return_value=Appearance(1,.8,4,1,.6)):
            pts,_=classify_clusters(img,[Cluster(b,{0},.22),Cluster(b,{0,1},.22)],.25)
        self.assertEqual([p.kind for p in pts],[UNCERTAIN,TREE])
        self.assertEqual(pts[1].score,.22);self.assertIsNone(pts[1].height_m);self.assertIsNone(pts[1].area_m2)
        with patch('treecount_multiscale.appearance',return_value=Appearance(1,0,0,1,0)):
            pts,stats=classify_clusters(img,[Cluster(b,{0,1,2},.8)],.25)
        self.assertEqual(pts[0].kind,UNCERTAIN);self.assertEqual(stats['multi_appearance_review'],1)
    def test_no_fake_height_or_area_and_cache(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'ortho.png';img=Image.new('RGB',(300,300),'green');img.save(f)
            calls=[]
            def predictor(im,patch,progress):
                calls.append(im.size);w,h=im.size
                return [Box(.2*w,.2*h,.4*w,.4*h,.70)]
            cache={};settings={'threshold':.25}
            for _ in range(2):
                r=multiscale_analysis(img,str(f),None,settings,cache,lambda x:None,predictor)
                self.assertEqual(len(r.points),1);self.assertEqual(r.stats['multi_passes'],3)
                self.assertEqual(r.stats['multi_duplicates'],2);self.assertEqual(r.points[0].x,90)
                self.assertIsNone(r.points[0].height_m);self.assertIsNone(r.points[0].area_m2)
            self.assertEqual(len(calls),3)
    def test_no_resolution_repeated_when_capped(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'ortho.png';img=Image.new('RGB',(100,100),'green');img.save(f)
            calls=[]
            def predictor(im,patch,progress):calls.append(im.size);return []
            r=multiscale_analysis(img,str(f),None,{'threshold':.25},{},lambda _:None,predictor,native=.20)
            self.assertEqual(len(calls),1);self.assertEqual(r.stats['multi_passes'],1)
    def test_chm_fusion_preserves_two_height_crowns(self):
        h=np.full((100,100),15.,np.float32);rgb=np.full((3,100,100),100.,np.float32);rgb[1]=170
        photo=np.ones((100,100),bool)
        def crown(x,y,kind=TREE):
            return Candidate(x,y,kind,contours=(((x-8,y-8),(x+8,y-8),(x+8,y+8),(x-8,y+8),(x-8,y-8)),),area_m2=16,height_m=15)
        settings={'params':[10,1.5,.25,25],'min_area':2,'max_area':150,'filter':False,'strength':70}
        pts=[Candidate(35,25,TREE,.7,(15,15,55,35),'multi_ai')]
        r,stats=fuse_height(pts,[crown(25,25),crown(45,25)],h,rgb,photo,.25,settings)
        self.assertEqual(len(r),2);self.assertEqual(stats['multi_height_conflicts'],1)
    def test_chm_low_missing_and_supported(self):
        h=np.full((90,90),15.,np.float32);h[:30,:30]=0;h[30:60,30:60]=np.nan
        rgb=np.full((3,90,90),100.,np.float32);rgb[1]=170;photo=np.ones((90,90),bool)
        settings={'params':[10,1.5,.25,25],'min_area':2,'max_area':150,'filter':False,'strength':70}
        def candidate(x):return Candidate(x,x,TREE,.7,(x-5,x-5,x+5,x+5),'multi_ai')
        r,stats=fuse_height([candidate(15),candidate(45),candidate(75)],[],h,rgb,photo,.25,settings)
        self.assertEqual(stats['multi_low_height'],1)
        self.assertEqual([p.kind for p in r],[UNCERTAIN,TREE]);self.assertIsNone(r[0].height_m);self.assertEqual(r[1].height_m,15)
    def test_multiscale_session_without_chm(self):
        from treecount_session import save_session,load_session
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'ortho.png';Image.new('RGB',(100,100),'green').save(f)
            p=Path(d)/'test.treecount'
            settings=dict(mode='MULTI',params=[2,1.5,.25,25],target=.1,patch=600,threshold=.25,strength=70,prominence=.75,min_area=2,max_area=150)
            points=[Candidate(30,40,UNCERTAIN,.2,(20,20,40,60),'multi_ai')]
            save_session(p,f,None,points,settings,{'multi_passes':3},0,1.0,{})
            r=load_session(p);self.assertEqual(r['settings']['mode'],'MULTI');self.assertEqual(r['points'],points);self.assertIsNone(r['chm'])
    def test_roof_conflict_not_red(self):
        h=np.full((50,50),15.,np.float32);rgb=np.full((3,50,50),100.,np.float32);photo=np.ones((50,50),bool)
        settings={'params':[10,1.5,.25,25],'min_area':2,'max_area':150,'filter':True,'strength':70}
        c=Candidate(25,25,BUILDING,contours=(((20,20),(30,20),(30,30),(20,30),(20,20)),),area_m2=10,height_m=15)
        p=Candidate(25,25,TREE,.9,(20,20,30,30),'multi_ai')
        r,_=fuse_height([p],[c],h,rgb,photo,.25,settings)
        self.assertEqual(len(r),1);self.assertEqual(r[0].kind,UNCERTAIN)

if __name__=='__main__':unittest.main()
