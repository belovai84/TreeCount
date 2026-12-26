import unittest
from treecount_pointer import PointerGesture

class PointerTests(unittest.TestCase):
    def test_short_click_is_delivered_once_at_release(self):
        g=PointerGesture('left',(30,30),8)
        self.assertEqual(g.move((32,31)),(0,0))
        self.assertEqual(g.finish((31,31)),((0,0),'left'))
    def test_drag_pans_and_never_clicks(self):
        g=PointerGesture('left',(100,100),8)
        self.assertEqual(g.move((103,102)),(0,0))
        self.assertEqual(g.move((120,112)),(20,12))
        self.assertTrue(g.dragged)
        self.assertEqual(g.move((130,110)),(10,-2))
        self.assertEqual(g.finish((132,111)),((2,1),None))
    def test_drag_returning_to_origin_is_still_drag(self):
        g=PointerGesture('left',(20,20))
        self.assertEqual(g.move((40,40)),(20,20))
        self.assertEqual(g.move((20,20)),(-20,-20))
        self.assertEqual(g.finish((20,20)),((0,0),None))
    def test_release_without_intermediate_move_never_adds_tree(self):
        g=PointerGesture('left',(0,0))
        self.assertEqual(g.finish((30,-40)),((30,-40),None))
    def test_drag_at_exact_threshold(self):
        g=PointerGesture('left',(0,0),8)
        self.assertEqual(g.finish((4,4)),((4,4),None))
    def test_right_click_removes_but_right_drag_does_not(self):
        self.assertEqual(PointerGesture('right',(10,10)).finish((11,11)),((0,0),'right'))
        g=PointerGesture('right',(10,10))
        self.assertEqual(g.move((100,100)),(0,0))
        self.assertEqual(g.finish((100,100)),((0,0),None))
    def test_middle_drag_pans_but_middle_click_does_not_edit(self):
        self.assertEqual(PointerGesture('middle',(0,0)).finish((1,1)),((0,0),None))
        self.assertEqual(PointerGesture('middle',(0,0)).finish((20,10)),((20,10),None))
