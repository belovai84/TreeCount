import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from treecount_engine import Candidate, TREE, UNCERTAIN, BUILDING
from treecount_export import write_inventory, geographic_positions


class ExportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root/'image.png'
        self.points = [Candidate(10.5, 20.25, TREE, height_m=22.3, area_m2=12),
                       Candidate(30, 40, UNCERTAIN, score=.31, source='=2+2'),
                       Candidate(50, 60, BUILDING)]

    def test_csv_without_geo(self):
        target = self.root/'points.csv'
        write_inventory(target, self.source, (100,100), self.points, 'RGB', 'csv')
        with target.open(encoding='utf-8-sig',newline='') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([r['classification'] for r in rows], [TREE, UNCERTAIN, BUILDING])
        self.assertEqual(rows[0]['pixel_x'], '10.5')
        self.assertEqual(rows[0]['height_m'], '22.3')
        self.assertEqual(rows[1]['height_m'], '')
        self.assertEqual(rows[1]['longitude'], '')
        self.assertEqual(rows[1]['source'], "'=2+2")
        self.assertEqual(rows[1]['model_score'], '0.31')

    def test_geojson_without_georeference_does_not_replace(self):
        target = self.root/'points.geojson'
        target.write_text('existing')
        with self.assertRaisesRegex(ValueError, 'georeferenced'):
            write_inventory(target, self.source, (100,100), self.points, 'RGB', 'geojson')
        self.assertEqual(target.read_text(), 'existing')

    def test_geojson_and_csv_geographic_coordinates(self):
        coords = [(15., 56.), (15.01, 56.01), (15.02, 56.02)]
        with patch('treecount_export.geographic_positions', return_value=coords):
            target = self.root/'points.geojson'
            write_inventory(target, self.source, (100,100), self.points, 'CROWN', 'geojson')
            data = json.loads(target.read_text())
            self.assertEqual(data['type'], 'FeatureCollection')
            self.assertEqual(data['features'][0]['geometry']['coordinates'], [15.,56.])
            self.assertIsNone(data['features'][1]['properties']['height_m'])
            self.assertNotIn('crs', data)
            write_inventory(self.root/'points.csv', self.source, (100,100), self.points, 'CROWN', 'csv')
            with (self.root/'points.csv').open(encoding='utf-8-sig',newline='') as f:
                self.assertEqual(next(csv.DictReader(f))['longitude'], '15.0')

    def test_atomic_failure(self):
        target = self.root/'points.csv'
        target.write_text('existing')
        with self.assertRaises(ValueError):
            write_inventory(target, self.source, (100,100), [Candidate(float('nan'),1,TREE)], 'RGB','csv')
        self.assertEqual(target.read_text(),'existing')

    def test_no_overwrite_source(self):
        with self.assertRaisesRegex(ValueError,'source'):
            write_inventory(self.source,self.source,(100,100),self.points,'RGB','csv')

    def test_real_geotiff_wgs84(self):
        try:
            import rasterio
            from rasterio.transform import from_origin
            import numpy as np
        except ImportError:
            self.skipTest('rasterio not installed')
        p=self.root/'georef.tif'
        with rasterio.open(p,'w',driver='GTiff',width=100,height=100,count=1,dtype='uint8',
                           crs='EPSG:4326',transform=from_origin(15,56,.001,.001)) as ds:
            ds.write(np.ones((100,100),dtype='uint8'),1)
        pos=geographic_positions(p,(100,100),self.points)
        self.assertAlmostEqual(pos[0][0],15.0105)
        self.assertAlmostEqual(pos[0][1],55.97975)
        self.assertIsNone(geographic_positions(p,(101,100),self.points))

    def test_empty_export(self):
        with patch('treecount_export.geographic_positions',return_value=[]):
            p=self.root/'empty.geojson'
            write_inventory(p,self.source,(100,100),[],'RGB','geojson')
            self.assertEqual(json.loads(p.read_text())['features'],[])


if __name__ == '__main__':
    unittest.main()
