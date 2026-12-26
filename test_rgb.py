import math, unittest, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
from treecount_rgb import detect,rgb_analysis,dimensions
from treecount_dense import scope_matches
from treecount_area import inside
from treecount_session import save_session,load_session

def scene():
    y,x=np.mgrid[:180,:240]
    rng=np.random.default_rng(42)
    z=45+65*np.exp(-((x-65)**2+(y-90)**2)/220)+75*np.exp(-((x-170)**2+(y-85)**2)/350)
    z+=rng.normal(0,8,z.shape)
    return np.clip(np.stack([z*.84,z*1.12,z*.7],axis=2),0,255).astype('uint8')

class RGBTest(unittest.TestCase):
    def test_two_crowns(self):
        a=scene();p,raw,suppressed=detect(a,np.ones(a.shape[:2],bool),.1)
        self.assertEqual(len(p),2)
        for cx,cy in [(65,90),(170,85)]:self.assertTrue(any(math.hypot(x-cx,y-cy)<8 for _,x,y,_,_ in p))
        self.assertEqual(raw-suppressed,len(p))
    def test_flat_and_invalid(self):
        for c in [(0,0,0),(30,100,30),(120,120,120)]:
            a=np.full((90,90,3),c,dtype='uint8')
            self.assertEqual(detect(a,np.ones(a.shape[:2],bool),.1)[0],[])
    def test_non_vegetation(self):
        a=scene();a[:,:,:]=a[:,:,0:1]
        self.assertEqual(detect(a,np.ones(a.shape[:2],bool),.1)[0],[])
    def test_polygon_scope_and_native_coordinates(self):
        im=Image.fromarray(scene());poly=((0,0),(120,0),(120,179),(0,179))
        s={'mode':'RGB','analysis_area':poly,'rgb_spacing':2.5}
        r=rgb_analysis(im,'unused',s,native=.1)
        self.assertEqual(len(r.points),1);self.assertTrue(inside(poly,r.points[0].x,r.points[0].y));self.assertLess(abs(r.points[0].x-65),8)
        self.assertIsNone(r.points[0].score);self.assertIsNone(r.points[0].height_m);self.assertIsNone(r.points[0].area_m2)
        self.assertEqual(r.points[0].source,'rgb_crown')
        self.assertTrue(scope_matches(s,poly));self.assertFalse(scope_matches(s,()))
    def test_spacing_and_limits(self):
        a=scene();mask=np.ones(a.shape[:2],bool)
        with self.assertRaises(ValueError):detect(a,mask,.1,spacing=0)
        with self.assertRaises(ValueError):dimensions(100,100,.5)
        w,h=dimensions(6000,6000,.05);self.assertLessEqual(w*h,3_000_000)
        with self.assertRaises(ValueError):rgb_analysis(Image.fromarray(a),'a.png',{'analysis_area':[]},native=None)
    def test_rgb_project_roundtrip(self):
        im=Image.fromarray(scene());poly=((0,0),(120,0),(120,179),(0,179))
        s=dict(mode='RGB',analysis_area=poly,rgb_spacing=2.5,params=[2,1.5,.25,25],target=.1,patch=600,threshold=.25,strength=70,prominence=.75,min_area=2,max_area=150)
        r=rgb_analysis(im,'unused',s,native=.1)
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'a.png';dst=Path(d)/'a.treecount';im.save(src)
            save_session(dst,src,None,r.points,s,r.stats,0,1.0,{'area':poly})
            loaded=load_session(dst);self.assertEqual(loaded['points'],r.points);self.assertEqual(loaded['settings']['rgb_spacing'],2.5);self.assertTrue(scope_matches(loaded['settings'],poly))
