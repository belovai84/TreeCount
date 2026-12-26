import importlib.util
import tempfile
import unittest
from pathlib import Path
import numpy as np
from treecount_project import discover, make_grid, fill_near, accumulate, subtract_height, generate_chm, estimate_ground, chm_from_grids
from treecount_crowns import auto_settings

class ProjectTests(unittest.TestCase):
    def test_unclassified_sloping_ground_rejects_high_objects(self):
        r,c=np.mgrid[:150,:160];base=100+.025*r+.035*c;low=base.copy();low[50:85,55:90]+=12;low[20:40,95:120]+=6;low[:2,:]=np.nan
        height,source=chm_from_grids(low,np.full_like(low,np.nan),low,.5)
        self.assertIn('Estimated ground',source);self.assertAlmostEqual(float(np.nanmedian(height[55:80,60:85])),12,delta=.6);self.assertAlmostEqual(float(np.nanmedian(height[24:37,100:115])),6,delta=.6)
        model,_=estimate_ground(low,.5);self.assertLess(float(np.nanmedian(abs(model-base))),.3)
    def test_too_few_terrain_samples_fails(self):
        low=np.full((100,100),np.nan);low[10:12,10:12]=2
        with self.assertRaises(ValueError):estimate_ground(low,.5)
    def test_profile_height_preserved(self):
        x,y=np.mgrid[:100,:100];rgb=np.ones((3,100,100))*70;rgb[1]=150;z=np.zeros((100,100));mask=np.ones_like(z,dtype=bool)
        for h in (2,5,10):self.assertEqual(auto_settings(z,rgb,mask,.25,h)['params'][0],h)
    def test_exact_discovery_ignores_ndvi_and_ept(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'all';(root/'odm_orthophoto').mkdir(parents=True);(root/'odm_georeferencing').mkdir()
            ortho=root/'odm_orthophoto/odm_orthophoto.tif';ortho.touch();(root/'ndvi.tif').touch();cloud=root/'odm_georeferencing/odm_georeferenced_model.laz';cloud.touch()
            p=discover(d);self.assertEqual(p.ortho,ortho);self.assertEqual(p.cloud,cloud);self.assertTrue(p.can_generate);self.assertIsNone(p.chm)
            chm=ortho.parent/'treecount_chm.tif';chm.touch();self.assertEqual(discover(root).chm,chm)
    def test_missing_ortho(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'ndvi.tif').touch()
            with self.assertRaises(ValueError):discover(d)
    def test_grid_size_cap(self):
        x,y,r,w,h=make_grid((0,0,5000,5000));self.assertLessEqual(w*h,6_000_000);self.assertGreater(r,.25)
    def test_classified_points_and_noise(self):
        s=np.full((4,4),-np.inf);g=np.full((4,4),np.inf)
        accumulate(s,g,[.5,.5,.5,1.5],[3.5,3.5,3.5,2.5],[10,15,99,20],[2,1,7,1],0,4,1)
        self.assertEqual(s[0,0],15);self.assertEqual(g[0,0],10);self.assertEqual(s[1,1],20);self.assertTrue(np.isinf(g[1,1]))
    def test_ground_support_is_bounded(self):
        a=np.full((12,12),np.nan);a[2,2]=5;f=fill_near(a,1,2)
        self.assertEqual(f[2,4],5);self.assertTrue(np.isnan(f[2,5]))
    def test_nodata_and_negative_heights(self):
        v=subtract_height(np.array([[7.,3.,5.]]),np.array([[2.,4.,np.nan]]));np.testing.assert_equal(v,[[5.,0.,np.nan]])
    def test_auto_settings_fallback_and_bounds(self):
        rgb=np.full((3,200,200),80.,dtype='float32');rgb[1]=170;mask=np.ones((200,200),bool);z=np.zeros_like(mask,dtype='float32')
        fallback=auto_settings(z,rgb,mask,.25);self.assertEqual(fallback['params'],[2.,1.5,.25,25.])
        y,x=np.mgrid[:200,:200]
        for a in range(20,190,40):
            for b in range(20,190,40):z=np.maximum(z,6*np.exp(-((x-a)**2+(y-b)**2)/50))
        s=auto_settings(z,rgb,mask,.25);self.assertEqual(s['params'][0],2);self.assertTrue(1.25<=s['params'][1]<=2.25);self.assertNotEqual(s['params'][1],fallback['params'][1]);self.assertEqual(s['strength'],70)

@unittest.skipUnless(importlib.util.find_spec('rasterio'),'rasterio unavailable')
class GeoProjectTest(unittest.TestCase):
    def test_dsm_dtm_generation_and_no_overwrite(self):
        import rasterio
        from rasterio.transform import from_origin
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'odm_orthophoto').mkdir();(root/'odm_orthophoto/odm_orthophoto.tif').touch();(root/'odm_dem').mkdir()
            for name,value in [('dsm',15),('dtm',10)]:
                with rasterio.open(root/f'odm_dem/{name}.tif','w',driver='GTiff',width=20,height=20,count=1,dtype='float32',crs='EPSG:32634',transform=from_origin(500000,6000000,.25,.25)) as ds:ds.write(np.full((20,20),value,dtype='float32'),1)
            p=discover(root);target=root/'chm.tif';generate_chm(p,target)
            with rasterio.open(target) as ds:np.testing.assert_allclose(ds.read(1),5.)
            with self.assertRaises(FileExistsError):generate_chm(p,target)

if __name__=='__main__':unittest.main()
