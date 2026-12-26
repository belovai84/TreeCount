"""Model-free recovery tests using fictional crowns and negative controls."""
import math
import unittest
import numpy as np
from PIL import Image
from treecount_rgb import detect,rgb_analysis,LEGACY_POLICY,RECOVERY_POLICY
from treecount_engine import TREE,UNCERTAIN


def dark_scene(centres=((135,65),(175,112)),width=280,seed=2026):
    y,x=np.mgrid[:180,:240]
    rng=np.random.default_rng(seed)
    z=65+55*np.exp(-((x-55)**2+(y-90)**2)/300)
    a=np.stack([z*.84,z*1.12,z*.7],axis=-1)
    for cx,cy in centres:
        env=np.exp(-((x-cx)**2+(y-cy)**2)/width)
        a=a*(1-env[...,None])+np.array([27,47,56])*env[...,None]
        a+=rng.normal(0,11,size=z.shape)[...,None]*env[...,None]
    a+=rng.normal(0,4,z.shape)[...,None]
    return np.clip(a,0,255).astype('uint8')


def find(im,recovery,mask=None):
    if mask is None:mask=np.ones(im.shape[:2],bool)
    d={}
    pts,raw,suppressed=detect(im,mask,.1,recovery=recovery,details=d)
    return pts,raw,suppressed,d


class RecoveryTests(unittest.TestCase):
    def test_dark_crown_recovery(self):
        im=dark_scene()
        old,*_=find(im,False)
        new,raw,suppressed,d=find(im,True)
        for cx,cy in ((135,65),(175,112)):
            self.assertFalse(any(math.hypot(x-cx,y-cy)<10 for _,x,y,_,_ in old))
            self.assertTrue(any(math.hypot(x-cx,y-cy)<10 for _,x,y,_,_ in new))
        self.assertEqual(len(new),len(old)+2)
        self.assertEqual(raw-suppressed,len(new))
        self.assertEqual(d['recovery_added'],2)
        self.assertTrue(all(not p[-1] for p in new[len(old):]))

    def test_dense_dark_centres_and_minimum_separation(self):
        y,x=np.mgrid[:180,:240];rng=np.random.default_rng(42)
        z=np.full(x.shape,65.)
        a=np.stack([z*.84,z*1.12,z*.7],axis=-1)
        for cx in (97,133):
            env=np.exp(-((x-cx)**2+(y-90)**2)/140)
            a=a*(1-env[...,None])+np.array([27,47,56])*env[...,None]
            a+=rng.normal(0,14,size=z.shape)[...,None]*env[...,None]
        a+=rng.normal(0,3,z.shape)[...,None]
        im=np.clip(a,0,255).astype('uint8')
        new,*_=find(im,True)
        self.assertEqual(len(new),2)
        for cx in (97,133):self.assertTrue(any(math.hypot(px-cx,py-90)<10 for _,px,py,_,_ in new))
        self.assertGreaterEqual(math.dist(new[0][1:3],new[1][1:3])*.1,2.5)

    def test_no_smooth_shadow_or_stripes(self):
        y,x=np.mgrid[:180,:240];rng=np.random.default_rng(11)
        z=65*(1-.65*np.exp(-((x-150)**2+(y-90)**2)/280))+rng.normal(0,1,x.shape)
        shadow=np.clip(np.stack([z*.84,z*1.12,z*.7],axis=-1),0,255).astype('uint8')
        z=55+25*np.sin(x*.28)+rng.normal(0,3,x.shape)
        stripes=np.clip(np.stack([z*.84,z*1.12,z*.7],axis=-1),0,255).astype('uint8')
        for im in (shadow,stripes,np.zeros((100,100,3),dtype='uint8')):
            self.assertEqual(find(im,True)[0],[])

    def test_single_crown_not_split_and_base_preserved(self):
        y,x=np.mgrid[:180,:240];rng=np.random.default_rng(2)
        z=45+85*np.exp(-((x-115)**2+(y-90)**2)/550)+rng.normal(0,8,x.shape)
        a=np.clip(np.stack([z*.84,z*1.12,z*.7],axis=-1),0,255).astype('uint8')
        old,*_=find(a,False);new,*_=find(a,True)
        self.assertEqual(len(old),1)
        self.assertEqual(new,old)

    def test_scope_and_source_missing_measures(self):
        im=Image.fromarray(dark_scene());poly=((90,0),(155,0),(155,179),(90,179))
        s={'mode':'RGB','analysis_area':poly,'rgb_spacing':2.5,'rgb_policy':RECOVERY_POLICY}
        r=rgb_analysis(im,'unused',s,native=.1)
        self.assertEqual(len(r.points),1)
        p=r.points[0]
        self.assertEqual(p.kind,UNCERTAIN);self.assertTrue(p.source.startswith('rgb_recovery_'))
        self.assertIsNone(p.height_m);self.assertIsNone(p.area_m2);self.assertIsNone(p.score)
        self.assertEqual(r.stats['rgb_recovery'],1)
        s['rgb_policy']=LEGACY_POLICY
        self.assertEqual(rgb_analysis(im,'unused',s,native=.1).points,[])


if __name__=='__main__':unittest.main()
