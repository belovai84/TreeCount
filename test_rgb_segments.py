import unittest
import math
import numpy as np
from PIL import Image,ImageDraw
from treecount_rgb import detect,rgb_analysis,SEGMENT_POLICY,RECOVERY_POLICY
from treecount_rgb_segments import reconcile,connected_high
from test_rgb import scene
from test_rgb_recovery import dark_scene

class SegmentTests(unittest.TestCase):
    def test_isolated_and_shaded_crowns_have_cores(self):
        for im in (scene(),dark_scene()):
            mask=np.ones(im.shape[:2],bool);data={}
            old=detect(im,mask,.1,recovery=True)[0]
            new,raw,filtered=detect(im,mask,.1,recovery=True,segmentation=True,details=data)
            self.assertEqual(len(old),len(new))
            self.assertEqual({p[1:3] for p in old},{p[1:3] for p in new})
            self.assertEqual(raw-filtered,len(new))
            self.assertEqual(len(data['segment_outlines']),len(new))

    def test_separated_recovery_and_nonoverlapping_cores(self):
        y,x=np.mgrid[:120,:160]
        a=30+20*np.exp(-((x-55)**2+(y-60)**2)/110)+19*np.exp(-((x-89)**2+(y-60)**2)/110)
        t=10+.5*(a-30)
        p=(8.,55,60,2.1,True);candidate=(3.,89,60,1.3,'contrast')
        points,outlines,removed,added=reconcile([p],[candidate],{'appearance':a,'texture':t},np.ones(a.shape,bool),.1,2.5,{})
        self.assertEqual((removed,added),(0,1))
        self.assertEqual(len(points),2)
        self.assertEqual(len(outlines),2)
        masks=[]
        for rings in outlines.values():
            im=Image.new('1',(160,120));draw=ImageDraw.Draw(im)
            # Check interiors (pixel-edge boundaries may touch).
            for ring in rings:draw.polygon(ring,fill=1)
            from scipy.ndimage import binary_erosion
            masks.append(binary_erosion(np.asarray(im,dtype=bool)))
        self.assertFalse((masks[0]&masks[1]).any())

    def test_shared_core_merges_duplicate(self):
        y,x=np.mgrid[:160,:180]
        a=30+24*np.exp(-((x-90)**2+(y-80)**2)/600)
        t=10+.5*(a-30)
        p=(9.,77,80,2.4,True);q=(3.,103,80,2.4,False)
        points,_,removed,added=reconcile([p,q],[],{'appearance':a,'texture':t},np.ones(a.shape,bool),.1,2.5,{})
        self.assertEqual((removed,added),(1,0))
        self.assertEqual(points,[p])

    def test_2d_bridge_not_single_dark_pixel(self):
        f=np.full((50,80),20.,dtype=float);f[25,40]=0
        a=(1.,20,25,1.5,True);b=(1.,60,25,1.5,False);valid=np.ones(f.shape,bool)
        self.assertTrue(connected_high(f,valid,a,b,.1,1.))
        f[:,39:42]=0
        self.assertFalse(connected_high(f,valid,a,b,.1,1.))

    def test_rgb_project_points_core_not_measured_area(self):
        im=Image.fromarray(scene());poly=((0,0),(120,0),(120,179),(0,179))
        s={'mode':'RGB','analysis_area':poly,'rgb_spacing':2.5,'rgb_policy':SEGMENT_POLICY}
        r=rgb_analysis(im,'unused',s,native=.1)
        self.assertEqual(len(r.points),1);self.assertTrue(r.points[0].contours)
        self.assertIsNone(r.points[0].area_m2);self.assertIsNone(r.points[0].height_m)
        self.assertTrue(all(ring[0]==ring[-1] for ring in r.points[0].contours))

    def test_smooth_and_invalid_regions_have_no_new_crowns(self):
        for color in [(20,60,30),(0,0,0),(100,100,100)]:
            im=np.broadcast_to(np.array(color,dtype=np.uint8),(100,100,3))
            self.assertEqual(detect(im,np.ones(im.shape[:2],bool),.1,recovery=True,segmentation=True)[0],[])
