"""Model-free gap retrieval: bounded recovery, negatives, and old-policy parity."""
import math,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import numpy as np
from test_rgb_review import sample,SIZE,CX,CY,GSD
from treecount_rgb_gaps import proposals,recover_gaps
from treecount_rgb import rgb_analysis,REVIEW_POLICY,GAP_POLICY
from treecount_engine import TREE,UNCERTAIN
from treecount_session import save_session,load_session
from treecount_rgb_review import Review
from treecount_area import inside

def check(a,existing=(),poly=None,spacing=2.5):
    im=Image.fromarray(a)
    if poly is None:poly=((0,0),(im.width,0),(im.width,im.height),(0,im.height))
    from PIL import ImageDraw
    mask=Image.new('1',im.size);ImageDraw.Draw(mask).polygon(poly,fill=1)
    return recover_gaps(im,im,mask,GSD,GSD,(0,0),(1,1),existing,poly,spacing)

class GapTests(unittest.TestCase):
    def test_find_bright_and_shaded_gap(self):
        for dark in (False,True):
            a=sample(dark)
            out,proposed,checked,res=check(a)
            self.assertEqual(len(out),1,(dark,out))
            self.assertLess(math.dist(out[0][:2],(CX,CY))*GSD,.35)
            self.assertGreaterEqual(checked,1)
            self.assertGreaterEqual(res,GSD)
    def test_existing_core_not_recounted(self):
        a=sample()
        out,*_=check(a,[(CX,CY,1.4,True)])
        self.assertEqual(out,[])
    def test_outside_selection_excluded(self):
        a=sample(True)
        out,*_=check(a,poly=((0,0),(100,0),(100,319),(0,319)))
        self.assertEqual(out,[])
    def test_no_shadow_rows_or_blank(self):
        yy,xx=np.mgrid[:SIZE,:SIZE];rng=np.random.default_rng(42)
        z=70-40*np.exp(-((xx-CX)**2+(yy-CY)**2)/1500)+rng.normal(0,1,xx.shape)
        shadow=np.stack((z*.84,z*1.12,z*.7),2)
        z=70+18*np.sin(xx*.25)+rng.normal(0,3,xx.shape)
        row=np.stack((z*.84,z*1.12,z*.7),2)
        for a in (shadow,row,np.zeros((SIZE,SIZE,3)),np.full((SIZE,SIZE,3),100)):
            out,*_=check(np.clip(a,0,255).astype('uint8'))
            self.assertEqual(out,[])
    def test_nearby_competitors_and_metric_spacing(self):
        a=np.concatenate((sample(),sample(True)),axis=1)
        out,*_=check(a,[(CX,CY,1.4,True)],spacing=2.5)
        self.assertEqual(len(out),1,out)
        self.assertGreater(out[0][0],SIZE)
        self.assertGreaterEqual(math.dist(out[0][:2],(CX,CY))*GSD,2.5)
    def test_native_review_required(self):
        a=sample()
        with patch('treecount_rgb_gaps.review_candidates',return_value=({0:Review('uncertain','insufficient')},GSD)):
            out,proposed,checked,res=check(a)
        self.assertGreaterEqual(checked,1);self.assertEqual(out,[])
    def test_integration_only_adds_yellow_and_preserves_old_policy(self):
        im=Image.fromarray(sample())
        poly=((0,0),(319,0),(319,319),(0,319))
        settings=dict(mode='RGB',analysis_area=poly,rgb_spacing=2.5,rgb_policy=REVIEW_POLICY,params=[2,1.5,.25,25],target=.1,patch=600,threshold=.25,strength=70,prominence=.75,min_area=2,max_area=150)
        fake=[(5.,30,30,1.4,True)]
        with patch('treecount_rgb.detect',return_value=(fake,1,0)),patch('treecount_rgb_review.review_candidates',return_value=({},.05)):
            base=rgb_analysis(im,'unused',settings,native=GSD)
            settings['rgb_policy']=GAP_POLICY
            with patch('treecount_rgb_gaps.recover_gaps',return_value=([(160.,160.,1.4,'texture')],1,1,.05)):
                trial=rgb_analysis(im,'unused',settings,native=GSD)
        self.assertEqual(trial.points[:-1],base.points)
        p=trial.points[-1];self.assertEqual(p.kind,UNCERTAIN);self.assertEqual(p.source,'rgb_gap_texture')
        self.assertIsNone(p.height_m);self.assertIsNone(p.area_m2);self.assertIsNone(p.score)
        self.assertEqual(trial.stats['rgb_gap_added'],1)
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'a.png';dst=Path(d)/'a.treecount';im.save(src)
            save_session(dst,src,None,trial.points,settings,trial.stats,0,1.,{'area':poly})
            loaded=load_session(dst);self.assertEqual(loaded['settings']['rgb_policy'],GAP_POLICY);self.assertEqual(loaded['points'],trial.points)
