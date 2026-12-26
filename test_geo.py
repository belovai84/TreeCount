"""Optional georeferenced integration test, using a synthetic AI detection."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
import numpy as np
from treecount_ai import Box, ai_hybrid_analysis
from treecount_engine import TREE, counts

@unittest.skipUnless(importlib.util.find_spec('rasterio') and importlib.util.find_spec('skimage'), 'rasterio/scikit-image unavailable')
class GeoTest(unittest.TestCase):
    def test_pixel_mapping_and_fusion(self):
        import rasterio
        from rasterio.transform import from_origin
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'ortho.tif';chm=Path(d)/'chm.tif'
            height=np.zeros((80,80),dtype='float32');height[20:40,20:40]=5;height[28,30]=8
            rgb=np.zeros((3,160,160),dtype='uint8'); rgb[0]=80;rgb[1]=170;rgb[2]=80
            with rasterio.open(path,'w',driver='GTiff',width=160,height=160,count=3,dtype='uint8',crs='EPSG:32634',transform=from_origin(500000,6000000,.125,.125)) as ds:ds.write(rgb)
            with rasterio.open(chm,'w',driver='GTiff',width=80,height=80,count=1,dtype='float32',crs='EPSG:32634',transform=from_origin(500000,6000000,.25,.25)) as ds:ds.write(height,1)
            def fake(image,patch,progress):
                # 20 metre scene warped to 160px at native 12.5cm resolution.
                self.assertEqual(image.size,(160,160));self.assertEqual(image.getpixel((40,40)),(80,170,80))
                return [Box(40,40,80,80,.9)]
            result=ai_hybrid_analysis(str(path),str(chm),[1.5,1.25,.25,25],.10,600,.5,False,50,{},lambda _:None,predictor=fake)
            self.assertEqual(counts(result.points),(1,0,0));p=result.points[0]
            self.assertEqual(p.kind,TREE);self.assertTrue(40<=p.x<80 and 40<=p.y<80)
            np.testing.assert_allclose(p.bbox,(40,40,80,80),atol=.01)

if __name__=='__main__':unittest.main()
