import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from treecount_learning import (packet_from_plot,save_packet,load_packet,fit,save_model,
    load_model,validate_model,training_image,learned_analysis,prepare,LEARNED_POLICY)
from treecount_validation import evaluate
from treecount_area import inside

def synthetic(seed,shift=0):
    """Known artificial crown centres, not survey imagery or field accuracy."""
    rng=np.random.default_rng(seed)
    n=400;yy,xx=np.mgrid[:n,:n]
    base=np.zeros((n,n,3),float)+[91,96,79]
    base+=rng.normal(0,1.5,(n,n,1))
    centres=[]
    for y in range(45,355,60):
        for x in range(45,355,60):
            X=x+int(rng.integers(-7,8));Y=y+int(rng.integers(-7,8))
            centres.append((X+.5,Y+.5))
            radius=rng.uniform(6,11)
            blob=np.exp(-((xx-X)**2+(yy-Y)**2)/(2*radius**2))
            base+=blob[...,None]*np.array([-26,55+shift,-15])
    return Image.fromarray(np.uint8(np.clip(base,0,255))),centres

class LearningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.dir=Path(cls.temp.name)
        cls.im,cls.centres=synthetic(31)
        cls.test,cls.test_centres=synthetic(77,-5)
        cls.path=cls.dir/'training.png';cls.im.save(cls.path)
        cls.testpath=cls.dir/'test.png';cls.test.save(cls.testpath)
        cls.area=((25,25),(375,25),(375,375),(25,375))
        cls.packet=packet_from_plot(cls.im,cls.path,cls.area,cls.centres,native=.15)
        cls.model=fit([cls.packet])
    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()
    def test_roundtrip(self):
        p=self.dir/'training.tcdata';m=self.dir/'model.tcmodel'
        save_packet(p,self.packet);d=load_packet(p)
        save_model(m,fit([d]))
        self.assertEqual(self.model,load_model(m))
        self.assertLess(m.stat().st_size,5000)
        self.assertNotIn(str(self.path),p.read_text()+m.read_text())
    def test_duplicate_plot(self):
        with self.assertRaises(ValueError):fit([self.packet,self.packet])
    def test_malformed_model(self):
        d=copy.deepcopy(self.model);d['weights'][0]+=1
        with self.assertRaises(ValueError):validate_model(d)
        d=copy.deepcopy(self.model);d['scale'][0]=0
        with self.assertRaises(ValueError):validate_model(d)
    def test_reject_unreviewed(self):
        with self.assertRaises(ValueError):
            packet_from_plot(self.im,self.path,self.area,self.centres,source='raw_ai',native=.15)
    def test_reject_insufficient_training(self):
        d=packet_from_plot(self.im,self.path,self.area,self.centres[:3],native=.15)
        with self.assertRaises(ValueError):fit([d])
    def test_outside_annotation(self):
        with self.assertRaises(ValueError):
            packet_from_plot(self.im,self.path,self.area,[(2,2)],native=.15)
    def test_training_image_copy(self):
        copy_path=self.dir/'renamed.png';shutil.copyfile(self.path,copy_path)
        self.assertTrue(training_image(self.model,copy_path))
        self.assertFalse(training_image(self.model,self.testpath))
    def test_independent_synthetic_detection(self):
        settings={'analysis_area':self.area,'rgb_spacing':2.,'rgb_policy':LEARNED_POLICY,'learned_model':self.model}
        result=learned_analysis(self.test,self.testpath,settings,native=.15)
        found=[(p.x*.15,p.y*.15) for p in result.points]
        ref=[(x*.15,y*.15) for x,y in self.test_centres]
        metrics=evaluate(ref,found)
        print('Held-out synthetic only:',metrics,len(found))
        self.assertGreater(metrics['recall'],.75)
        self.assertGreater(metrics['precision'],.75)
        self.assertFalse(result.stats['learned_seen_image'])
        self.assertTrue(all(inside(self.area,p.x,p.y) for p in result.points))
        self.assertTrue(all(p.height_m is None and p.area_m2 is None and p.score is None for p in result.points))
        self.assertTrue(all(np.hypot(x-u,y-v)>=2-1e-8 for i,(x,y) in enumerate(found) for u,v in found[:i]))
    def test_reference_boundary_and_session_roundtrip(self):
        from treecount_validation import save_reference,load_reference
        from treecount_engine import Candidate,TREE
        from treecount_session import save_session,load_session
        ref=self.dir/'manual.tcref'
        save_reference(ref,self.path,self.im.size,self.area,[Candidate(x,y,TREE,source='manual') for x,y in self.centres])
        xy,area=load_reference(ref,self.path,self.im.size)
        self.assertEqual(xy,self.centres)
        self.assertEqual(area,self.area)
        with self.assertRaises(ValueError):load_reference(ref,self.path,self.im.size,((0,0),(100,0),(100,100),(0,100)))
        settings={'mode':'RGB','analysis_area':self.area,'rgb_spacing':2.,'rgb_policy':LEARNED_POLICY,
                  'learned_model':self.model,'params':[2,1.5,.25,25],
                  'target':.1,'patch':600,'threshold':.25,'strength':70,
                  'prominence':.75,'min_area':2,'max_area':150}
        project=self.dir/'learned.treecount'
        save_session(project,self.path,None,[],settings,{},0,0,{'area':self.area})
        restored=load_session(project)
        self.assertEqual(restored['settings']['learned_model'],self.model)
        damaged=json.loads(project.read_text());damaged['settings']['learned_model']['bias']+=1
        project.write_text(json.dumps(damaged))
        with self.assertRaises(ValueError):load_session(project)
    def test_invalid_coarse_resolution(self):
        with self.assertRaises(ValueError):prepare(self.im,self.area,.5)

if __name__=='__main__':unittest.main()
