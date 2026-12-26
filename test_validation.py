import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from treecount_engine import Candidate,TREE,UNCERTAIN
from treecount_validation import evaluate,save_reference,load_reference

class ValidationTests(unittest.TestCase):
    def test_duplicates_match_once(self):
        r=evaluate([(0,0),(5,0)],[(0,0),(.5,0),(12,0)])
        self.assertEqual((r['matched'],r['unmatched'],r['missed']),(1,2,1))
        self.assertAlmostEqual(r['precision'],1/3);self.assertEqual(r['recall'],.5)
    def test_maximum_matching_not_greedy(self):
        r=evaluate([(0,0),(2,0)],[(.8,0),(0,0)],1.5)
        self.assertEqual(r['matched'],2)
    def test_empty_denominators(self):
        self.assertIsNone(evaluate([],[])['f1'])
        self.assertIsNone(evaluate([],[(0,0)])['recall'])
        self.assertEqual(evaluate([(0,0)],[])['recall'],0)
    def test_ref_roundtrip_and_scope(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'im.tif';Image.new('RGB',(100,100)).save(src)
            out=Path(d)/'ref.tcref';poly=((0,0),(100,0),(100,100),(0,100))
            manual=[Candidate(34,12,TREE,source='manual')]
            save_reference(out,src,(100,100),poly,manual)
            self.assertEqual(load_reference(out,src,(100,100),poly)[0],[(34,12)])
            with self.assertRaises(ValueError):load_reference(out,src,(100,100),((1,1),(100,0),(100,100),(0,100)))
            with self.assertRaises(ValueError):save_reference(out,src,(100,100),poly,[Candidate(20,30,TREE)])
            with self.assertRaises(ValueError):save_reference(out,src,(100,100),poly,manual*2)
            with self.assertRaises(ValueError):save_reference(src,src,(100,100),poly,manual)
            src.write_bytes(b'changed')
            with self.assertRaises(ValueError):load_reference(out,src,(100,100),poly)
