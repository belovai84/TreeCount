"""Controlled tests of the second look, not claims about real-world accuracy."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
from treecount_rgb_review import inspect_patch,review_candidates,Review,MAX_PATCH_PIXELS
from treecount_rgb import rgb_analysis,REVIEW_POLICY,SEGMENT_POLICY
from treecount_engine import TREE,UNCERTAIN
from treecount_session import save_session,load_session

GSD=.05
SIZE=320
CX=CY=160

def sample(dark=False,seed=42):
    y,x=np.mgrid[:SIZE,:SIZE]
    e=np.exp(-(((x-CX)*GSD)**2+((y-CY)*GSD)**2)/2.0)
    rng=np.random.default_rng(seed)
    noise=rng.normal(0,1.8+22*e,e.shape)
    if dark:
        a=np.array([68,77,67])*(1-e[...,None])+np.array([18,37,42])*e[...,None]+noise[...,None]
    else:
        z=50+38*e+noise
        a=np.stack([z*.84,z*1.12,z*.7],axis=2)
    return np.clip(a,0,255).astype('uint8')

class ReviewTests(unittest.TestCase):
    def test_supported_bright_and_dark_crowns(self):
        for dark in (False,True):
            for seed in (42,231):
                r=inspect_patch(sample(dark,seed),GSD,(CX,CY),1.4)
                self.assertEqual(r.verdict,'promote',r)
                self.assertGreaterEqual(r.sectors,6)

    def test_shared_core_not_promoted(self):
        # A nearby existing centre within this same visible core blocks promotion.
        a=sample()
        r=inspect_patch(a,GSD,(CX,CY),1.4,[(CX+20,CY,1.4)])
        self.assertEqual(r.verdict,'uncertain')

    def test_smooth_shadow_and_linear_row_not_promoted(self):
        y,x=np.mgrid[:SIZE,:SIZE];rng=np.random.default_rng(42)
        for z in [55-30*np.exp(-((x-CX)**2+(y-CY)**2)/650)+rng.normal(0,1,x.shape),
                  50+70*np.exp(-(x-CX)**2/650)+rng.normal(0,14,x.shape)]:
            if z.ndim!=2:raise AssertionError
            a=np.clip(np.stack([z*.84,z*1.12,z*.7],axis=2),0,255).astype('uint8')
            self.assertNotEqual(inspect_patch(a,GSD,(CX,CY),1.4).verdict,'promote')
    def test_nonvegetation_and_nodata_distinguished(self):
        a=np.full((SIZE,SIZE,3),120,np.uint8)
        self.assertEqual(inspect_patch(a,GSD,(CX,CY),1.4).verdict,'reject')
        a[:]=0
        self.assertEqual(inspect_patch(a,GSD,(CX,CY),1.4).verdict,'uncertain')
        a=sample();a[:,:CX]=0
        self.assertEqual(inspect_patch(a,GSD,(CX,CY),1.4).verdict,'uncertain')
    def test_no_upsampling_or_review_of_red(self):
        im=Image.fromarray(sample())
        with patch('treecount_rgb_review.inspect_patch',return_value=Review('uncertain','test')) as inspect:
            d,s=review_candidates(im,[(160,160,1.4,False),(250,250,1.4,True)],.10)
            self.assertEqual(list(d),[0]);self.assertEqual(inspect.call_count,1)
            w,h=inspect.call_args.args[0].size
            self.assertLessEqual(w*h,MAX_PATCH_PIXELS)
            self.assertGreaterEqual(s,.10)
    def test_coarse_and_boundary_context(self):
        a=sample()
        self.assertEqual(inspect_patch(a,.20,(CX,CY),1.4).verdict,'uncertain')
        self.assertEqual(inspect_patch(a,GSD,(5,5),1.4).verdict,'uncertain')
    def test_review_integration_no_count_target_or_new_centres(self):
        im=Image.fromarray(sample())
        poly=((0,0),(319,0),(319,319),(0,319))
        settings=dict(mode='RGB',analysis_area=poly,rgb_spacing=2.5,rgb_policy=SEGMENT_POLICY,params=[2,1.5,.25,25],target=.1,patch=600,threshold=.25,strength=70,prominence=.75,min_area=2,max_area=150)
        fake=[(5.,30,30,1.4,True),(2.,80,80,1.4,False),(2.,120,120,1.4,False)]
        with patch('treecount_rgb.detect',return_value=(fake,3,0)):
            base=rgb_analysis(im,'unused',settings,native=GSD)
            settings['rgb_policy']=REVIEW_POLICY
            with patch('treecount_rgb_review.review_candidates',return_value=({1:Review('promote','test','appearance'),2:Review('reject','test')},.05)):
                trial=rgb_analysis(im,'unused',settings,native=GSD)
        self.assertEqual(len(base.points),3)
        self.assertEqual(trial.points[0],base.points[0])
        self.assertEqual((trial.points[1].x,trial.points[1].y),(base.points[1].x,base.points[1].y))
        self.assertEqual(trial.points[1].kind,TREE);self.assertEqual(trial.points[1].source,'rgb_review_appearance')
        self.assertEqual(trial.stats['rgb_review_promoted'],1);self.assertEqual(trial.stats['rgb_review_rejected'],1)
        self.assertIsNone(trial.points[1].score);self.assertIsNone(trial.points[1].height_m);self.assertIsNone(trial.points[1].area_m2)
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'a.png';dst=Path(d)/'a.treecount';im.save(src)
            save_session(dst,src,None,trial.points,settings,trial.stats,0,1.,{'area':poly})
            loaded=load_session(dst);self.assertEqual(loaded['settings']['rgb_policy'],REVIEW_POLICY);self.assertEqual(loaded['points'],trial.points)
