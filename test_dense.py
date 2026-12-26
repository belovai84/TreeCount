import tempfile, unittest, math
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import numpy as np
from treecount_ai import Box
from treecount_dense import (crop_bounds, focused_plan, original_box, gap_windows,
    extra_candidates, dense_analysis, scope_matches, MAX_GAP_WINDOWS,
    crown_groups, classify_main, min_width, GAP_PATCH)
from treecount_multiscale import Appearance
from treecount_engine import Candidate, TREE, UNCERTAIN
from treecount_session import save_session, load_session

GOOD=Appearance(1,.8,4,1,.6)
class DenseTests(unittest.TestCase):
    def setUp(self):
        self.poly=((200.,150.),(450.,150.),(450.,400.),(200.,400.))
        self.img=Image.new('RGB',(800,600),'green')
    def test_padding_and_edges(self):
        self.assertEqual(crop_bounds(self.poly,800,600,.1),(100,50,550,500))
        self.assertEqual(crop_bounds(self.poly,800,600,.02),(0,0,800,600))
        self.assertEqual(original_box(Box(10,20,30,40,.5),(100,50,500,450),200,200).bounds,(120,90,160,130))
    def test_no_fake_resolution_and_caps(self):
        self.assertEqual(len(focused_plan(100,100,.2)),1)
        for w,h,g in focused_plan(20000,13000,.02):
            self.assertLessEqual(max(w,h),8192)
            self.assertLessEqual(w*h,20_010_000)
            self.assertGreaterEqual(g,.02)
        self.assertTrue(all(g is None for _,_,g in focused_plan(300,300,None)))
    def test_gap_windows_skip_nonvegetation_and_are_bounded(self):
        poly=((0,0),(800,0),(800,600),(0,600))
        self.assertEqual(gap_windows(Image.new('RGB',(800,600),'gray'),poly,(0,0,800,600),[]),[])
        rng=np.random.default_rng(83)
        colors=rng.integers(80,240,(75,100),dtype=np.uint8)
        rgb=np.stack([colors//3,colors,colors//4],axis=-1)
        img=Image.fromarray(rgb).resize((800,600),Image.Resampling.NEAREST)
        windows=gap_windows(img,poly,(0,0,800,600),[])
        self.assertTrue(0<len(windows)<=MAX_GAP_WINDOWS)
        self.assertTrue(all(0<=a<c<=800 and 0<=b<d<=600 for a,b,c,d in windows))
    def test_many_small_branch_detections_suppressed_without_count_cap(self):
        # 920 branch-size boxes and two whole-crown observations, separately
        # verify adjacent full crowns are retained even with edge overlap.
        a=Box(100,100,170,170,.8);b=Box(155,100,225,170,.8)
        fragments=[Box(100+i%30,100+i//30,110+i%30,110+i//30,.9) for i in range(920)]
        groups,stats=crown_groups([fragments,[a,b],[a,b]],25,.25,[1,2,0])
        self.assertEqual(len(groups),2);self.assertEqual(stats['small'],920)
        self.assertTrue(all(len(c.scales)==2 for c in groups))
    def test_many_real_sized_separate_crowns_not_capped(self):
        crowns=[Box(x*50,y*50,x*50+40,y*50+40,.8) for x in range(20) for y in range(10)]
        groups,stat=crown_groups([crowns,crowns],25,.25)
        self.assertEqual(len(groups),200)
        self.assertTrue(all(c.scales=={0,1} for c in groups))
    def test_inner_branch_cannot_corroborate_large_crown(self):
        a=Box(100,100,190,190,.7)
        fragments=[Box(102,102,137,137,.9),Box(150,145,185,180,.9)]
        groups,stat=crown_groups([fragments,[a],[]],25,.25,[1,2,0])
        self.assertEqual(len(groups),1);self.assertEqual(groups[0].scales,{1})
        self.assertEqual(stat['fragments'],2)
    def test_no_broad_bridge_between_two_crowns(self):
        a,b=Box(100,100,160,160,.8),Box(146,100,206,160,.7)
        groups,stats=crown_groups([[a,b],[Box(90,90,220,170,.9)]],25,.25)
        self.assertEqual(len(groups),2);self.assertEqual(stats['bridges'],1)
    def test_small_width_in_metric_and_nonmetric(self):
        a=Box(10,10,110,110,.8)
        self.assertEqual(min_width([[a],[a]],.05,2.5),50)
        self.assertEqual(min_width([[a],[a]],None,2.5),45)
    def test_main_single_weak_and_fine_only_review(self):
        a,b,c=Box(100,100,150,150,.29),Box(190,100,240,150,.95),Box(280,100,330,150,.8)
        groups,_=crown_groups([[a,b],[c]],25,.25,[1,0])
        with patch('treecount_dense.appearance',return_value=GOOD):
            points,weak=classify_main(self.img,groups,.25,1)
        self.assertEqual(weak,1)
        self.assertEqual(sorted((p.x,p.kind) for p in points),[(215,UNCERTAIN),(305,TREE)])
    def test_extra_keeps_corroborated_adjacent_crown_but_not_fragments(self):
        pts=[Candidate(250,220,TREE,.9,(220,190,280,250),'dense_consensus'),
             Candidate(310,220,TREE,.9,(280,190,340,250),'dense_consensus')]
        new=Box(260,250,300,290,.8)
        proposals=[Box(220,190,280,250,.9),Box(215,185,350,255,.85),
                   Box(225,195,255,225,.9),new,Box(30,30,50,50,.9),
                   Box(360,220,400,260,.95)]
        with patch('treecount_dense.appearance',return_value=GOOD):
            extra,n,stat=extra_candidates(self.img,[proposals,[new]],pts,self.poly,.25,25,2)
        self.assertEqual(len(extra),1)
        self.assertEqual(extra[0].kind,UNCERTAIN);self.assertEqual(extra[0].source,'dense_gap')
        self.assertIsNone(extra[0].height_m);self.assertIsNone(extra[0].area_m2);self.assertFalse(extra[0].contours)
    def test_same_scale_repetition_does_not_count_as_consensus(self):
        a=Box(220,190,270,240,.9)
        with patch('treecount_dense.appearance',return_value=GOOD):
            self.assertEqual(extra_candidates(self.img,[[a,a],[]],[],self.poly,.25,25,2)[0],[])
            self.assertEqual(len(extra_candidates(self.img,[[a,a]],[],self.poly,.25,25,1)[0]),1)
    def test_end_to_end_mock_model_and_scope(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'scene.png';self.img.save(path)
            native=.05;bounds=crop_bounds(self.poly,*self.img.size,native)
            w,h=bounds[2]-bounds[0],bounds[3]-bounds[1]
            plan=focused_plan(w,h,native);calls=[]
            def predictor(im,patch_size,progress):
                calls.append((im.size,patch_size))
                def mapped(b):
                    x,y,_,_=bounds
                    return Box((b.x1-x)*im.width/w,(b.y1-y)*im.height/h,(b.x2-x)*im.width/w,(b.y2-y)*im.height/h,b.score)
                if patch_size==GAP_PATCH: return [mapped(Box(210,160,270,220,.8)),mapped(Box(310,260,370,320,.8)),mapped(Box(320,270,330,280,.9))]
                return [mapped(Box(210,160,270,220,.8)),mapped(Box(40,40,100,100,.8))]
            settings={'mode':'DENSE','analysis_area':self.poly,'threshold':.25,'dense_min_width':2.5,'dense_policy':'crown_consensus'}
            with patch('treecount_dense.gap_windows',side_effect=lambda im,*args:[(0,0,*im.size)]),patch('treecount_dense.appearance',return_value=GOOD):
                res=dense_analysis(self.img,str(path),settings,{},lambda _:None,predictor,native=native)
            self.assertEqual([(round(p.x),round(p.y),p.kind) for p in res.points],[(240,190,TREE),(340,290,UNCERTAIN)])
            self.assertEqual(res.stats['dense_extra'],1)
            self.assertEqual(res.stats['dense_windows'],2)
            self.assertEqual(res.stats['dense_gap_scales'],2)
            self.assertEqual(calls[-1][1],GAP_PATCH)
            self.assertTrue(scope_matches(settings,list(map(list,self.poly))))
            self.assertFalse(scope_matches(settings,()))
            settings.update(params=[2,1.5,.25,25],target=.1,patch=800,strength=70,prominence=.75,min_area=2,max_area=150)
            out=Path(d)/'saved.treecount'
            save_session(out,path,None,res.points,settings,res.stats,0,1,{'area':self.poly})
            restored=load_session(out)
            self.assertTrue(scope_matches(restored['settings'],self.poly))
            self.assertEqual(restored['points'],res.points)
    def test_extra_rejects_flat_roof(self):
        a=Box(240,190,290,240,.9)
        extra,n,_=extra_candidates(Image.new('RGB',(800,600),'gray'),[[a],[a]],[],self.poly,.25,25,2)
        self.assertEqual(extra,[]);self.assertEqual(n,1)

if __name__=='__main__':unittest.main()
