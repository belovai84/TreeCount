import importlib.util
import tempfile
import unittest
from pathlib import Path
from treecount_area import polygon, inside, pixel_area, measure, sample_grid, density_for
from treecount_engine import Candidate,TREE,UNCERTAIN

def rect(x,y,x2,y2):return ((x,y),(x2,y),(x2,y2),(x,y2))
class Geometry(unittest.TestCase):
    def test_area_and_boundary(self):
        p=polygon(rect(0,0,100,100),100,100)
        self.assertEqual(pixel_area(p),10000);self.assertTrue(inside(p,0,50));self.assertTrue(inside(p,5,5));self.assertFalse(inside(p,101,50))
    def test_concave(self):
        p=polygon([(0,0),(10,0),(10,4),(4,4),(4,10),(0,10)],10,10)
        self.assertEqual(pixel_area(p),64);self.assertFalse(inside(p,8,8));self.assertTrue(inside(p,2,8))
    def test_invalid(self):
        for p in ([(0,0),(10,10),(0,10),(10,0)],[(0,0),(10,0),(5,0),(10,5),(0,10)],[(0,0),(0,0),(10,10)],[(0,0),(11,0),(0,10)],[(0,0),(1,0),(2,0)]):
            with self.assertRaises(ValueError):polygon(p,10,10)
    def test_no_scope(self):
        self.assertEqual(measure('missing',None,(),[],100,100).reason,'no_area')
    def test_density_only_review_is_not_zero(self):
        p=rect(0,0,100,100)
        self.assertEqual(density_for([Candidate(5,5,UNCERTAIN)],p,10000),(None,'review_only'))
        self.assertEqual(density_for([Candidate(5,5,TREE),Candidate(7,7,UNCERTAIN)],p,10000),(1,''))
        self.assertEqual(density_for([Candidate(105,5,UNCERTAIN)],p,10000),(0,''))
    def test_points_scoped(self):
        p=rect(0,0,10,10);self.assertEqual(sum(inside(p,c.x,c.y) for c in [Candidate(5,5,TREE),Candidate(13,5,TREE)]),1)

@unittest.skipUnless(importlib.util.find_spec('rasterio'),'rasterio unavailable')
class AreaGeo(unittest.TestCase):
    def test_union_with_hole_and_outside_center(self):
        import numpy as np
        from affine import Affine
        pts=[Candidate(2,2,TREE,contours=(rect(0,0,6,6),rect(1,1,3,3))),Candidate(11,5,TREE,contours=(rect(4,4,12,8),)),Candidate(5,9,UNCERTAIN,contours=(rect(0,8,10,10),))]
        q,canopy=sample_grid(rect(0,0,10,10),(10,10),Affine.identity(),pts,np.ones((10,10),bool))
        self.assertEqual(q,100);self.assertEqual(canopy,52) # 36 - 4 + 24 - 4
    def test_metric_area_and_coverage(self):
        import numpy as np
        import rasterio
        from rasterio.transform import from_origin
        with tempfile.TemporaryDirectory() as d:
            img=Path(d)/'ortho.tif';chm=Path(d)/'chm.tif'
            profile=dict(driver='GTiff',width=100,height=100,crs='EPSG:32634',transform=from_origin(500000,6000000,1,1))
            rgb=np.ones((3,100,100),np.uint8)*100
            with rasterio.open(img,'w',count=3,dtype='uint8',**profile) as ds:ds.write(rgb)
            h=np.ones((100,100),np.float32)*10
            with rasterio.open(chm,'w',count=1,dtype='float32',nodata=-9999,**profile) as ds:ds.write(h,1)
            pts=[Candidate(10,10,TREE,contours=(rect(0,0,20,20),)),Candidate(60,60,TREE)]
            m=measure(img,chm,rect(0,0,100,100),pts,100,100)
            self.assertEqual(m.reason,'');self.assertEqual(m.area_m2,10000);self.assertEqual(m.density,2);self.assertAlmostEqual(m.canopy_pct,4)
            m=measure(img,None,rect(0,0,100,100),[Candidate(10,10,UNCERTAIN)],100,100)
            self.assertEqual(m.reason,'review_only');self.assertIsNone(m.density)
            h[:30]=-9999
            with rasterio.open(chm,'w',count=1,dtype='float32',nodata=-9999,**profile) as ds:ds.write(h,1)
            m=measure(img,chm,rect(0,0,100,100),pts,100,100)
            self.assertEqual(m.reason,'low_coverage');self.assertIsNone(m.density);self.assertIsNone(m.canopy_pct);self.assertAlmostEqual(m.valid_pct,70)
    def test_plain_image_has_no_area(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.png';Image.new('RGB',(100,100),'green').save(p)
            m=measure(p,None,rect(0,0,100,100),[],100,100)
            self.assertEqual(m.reason,'no_geo');self.assertIsNone(m.area_m2)

if __name__=='__main__':unittest.main()
