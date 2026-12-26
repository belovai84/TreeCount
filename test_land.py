"""Offline context classifier tests. Synthetic accuracy is not survey accuracy."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from treecount_land import (feature_maps,packet_from_plot,fit,predict,save_model,
    load_model,validate_model,filter_candidates,contextual_analysis,POLICY,N)
from treecount_ai import Result
from treecount_engine import Candidate,TREE,UNCERTAIN

def landscape(seed,shift=0):
    rng=np.random.default_rng(seed)
    n=240; yy,xx=np.mgrid[:n,:n]
    # Broad, irregular texture vs repetitive fine crop rows, with matched RGB means.
    rough=ndi.gaussian_filter(rng.normal(size=(n,n)),5)
    rough=rough/max(1e-6,rough.std())
    fine=rng.normal(size=(n,n))*3
    trees=np.stack([66+rough*17+fine,100+rough*22+fine,62+rough*12+fine],-1)
    rows=12*np.cos((xx*.91+yy*.41)*2.1+shift)+fine
    crop=np.stack([66+rows,100+rows,62+rows],-1)
    a=np.where((xx<120)[...,None],trees,crop)
    return Image.fromarray(np.uint8(np.clip(a,0,255)))

class Terrain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.dir=Path(cls.tmp.name)
        cls.im=landscape(123);cls.file=cls.dir/'training.png';cls.im.save(cls.file)
        cls.second=landscape(431,1);cls.testfile=cls.dir/'heldout.png';cls.second.save(cls.testfile)
        cls.packets=[]
        for label,x0,x1 in [('canopy',15,95),('crop',145,225)]:
            for y0,y1 in [(15,95),(145,225)]:
                cls.packets.append(packet_from_plot(cls.im,cls.file,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)],label,native=.20))
        cls.model=fit(cls.packets)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_roundtrip(self):
        path=self.dir/'terrain.tclmodel';save_model(path,self.model)
        self.assertEqual(self.model,load_model(path))
        self.assertLess(path.stat().st_size,30000)
        self.assertNotIn(str(self.file),path.read_text())
    def test_corruption(self):
        m=copy.deepcopy(self.model);m['hidden_weights'][0][0]+=1
        with self.assertRaises(ValueError):validate_model(m)
    def test_duplicate_and_missing_classes(self):
        with self.assertRaises(ValueError):fit(self.packets+[self.packets[0]])
        with self.assertRaises(ValueError):fit(self.packets[:2])
    def test_new_synthetic_image(self):
        F,valid=feature_maps(np.asarray(self.second),.20)
        self.assertEqual(F.shape[-1],N)
        prob=predict(F,self.model)
        c=prob[:,:,self.model['classes'].index('canopy')]
        self.assertGreater((c[35:205,35:85]>.5).mean(),.75)
        self.assertGreater((c[35:205,155:205]<.5).mean(),.75)
        self.assertTrue(valid[120,80])
    def test_conservative_filter(self):
        prob=np.zeros((100,100,2),np.float32)
        prob[:,:,:]=[.02,.98]
        prob[30:70,15:45,:]=[.97,.03]
        # Preserve positive canopy centre and conflict near a class boundary.
        prob[50,75,:]=[.98,.02]
        support=np.ones((100,100),bool);support[20,20]=False
        pts=[Candidate(30.5,50.5,TREE),Candidate(75.5,50.5,TREE),
             Candidate(80.5,16.5,TREE),Candidate(80.5,80.5,UNCERTAIN),
             Candidate(20.5,20.5,TREE)]
        out,n,down,by=filter_candidates(pts,prob,support,.20,(0,0,1,1),self.model)
        self.assertEqual(n,2);self.assertEqual(out,[pts[0],pts[1],pts[4]])
        self.assertEqual(by,{'crop':2})
    def test_context_pipeline_and_session(self):
        area=((5,5),(235,5),(235,235),(5,235))
        pts=[Candidate(60,60,TREE),Candidate(180,100,TREE),Candidate(200,150,UNCERTAIN)]
        s=dict(mode='RGB',analysis_area=area,rgb_policy=POLICY,terrain_model=self.model,
               rgb_spacing=2.5,params=[2,1.5,.25,25],target=.1,patch=600,threshold=.25,strength=70,prominence=.75,min_area=2,max_area=150)
        with patch('treecount_rgb.rgb_analysis',return_value=Result(pts,{'original':True})):
            result=contextual_analysis(self.second,self.testfile,s,native=.20)
        self.assertEqual(s['rgb_policy'],POLICY)
        self.assertEqual(result.stats['terrain_input'],3)
        self.assertEqual(len(result.points)+result.stats['terrain_removed'],3)
        self.assertFalse(result.stats['terrain_seen_image'])
        self.assertTrue(all(p.height_m is None and p.area_m2 is None for p in result.points))
        from treecount_session import save_session,load_session
        project=self.dir/'context.treecount'
        save_session(project,self.testfile,None,result.points,s,result.stats,0,0,{'area':area})
        self.assertEqual(load_session(project)['settings']['terrain_model'],self.model)

if __name__=='__main__':unittest.main()
