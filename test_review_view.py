import unittest
from PIL import Image
from treecount_engine import Candidate,TREE,UNCERTAIN
from treecount_review_view import preview
class PreviewTests(unittest.TestCase):
    def test_bounded_crop_and_no_mutation(self):
        im=Image.new('RGB',(1000,1000),(20,60,30))
        p=Candidate(500,500,UNCERTAIN);q=Candidate(525,510,TREE)
        plain=preview(im,p,[p,q],.02,False)
        marked=preview(im,p,[p,q],.02,True)
        self.assertEqual(plain.size,(520,520));self.assertNotEqual(marked.tobytes(),plain.tobytes())
        self.assertEqual(im.getpixel((500,500)),(20,60,30));self.assertEqual(p.kind,UNCERTAIN)
    def test_edge_clipped_and_nonmetric(self):
        im=Image.new('RGB',(100,200))
        p=Candidate(0,0,UNCERTAIN)
        for gsd in (None,.03,2.0):
            patch=preview(im,p,[p],gsd)
            self.assertTrue(0<patch.width<=520 and 0<patch.height<=520)
