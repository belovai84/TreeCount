import unittest
from treecount_zoom import wheel_factor,bounded_zoom,pinch_factor

class ZoomTests(unittest.TestCase):
    def test_zero_and_horizontal_events_never_zoom_out(self):
        for pixel,angle in [((0,0),(0,0)),((50,0),(0,0)),((0,0),(120,0)),((60,1),(0,0)),((8,0),(0,120))]:
            self.assertEqual(wheel_factor(pixel,angle),1.)
    def test_mouse_positive_negative_round_trip(self):
        pos=wheel_factor((0,0),(0,120));neg=wheel_factor((0,0),(0,-120))
        self.assertAlmostEqual(pos,1.2);self.assertAlmostEqual(pos*neg,1.)
    def test_trackpad_pixel_delta_without_angle(self):
        self.assertGreater(wheel_factor((0,4),(0,0)),1)
        self.assertLess(wheel_factor((0,-4),(0,0)),1)
        self.assertLess(wheel_factor((0,4),(0,-120),reverse=True),1)
        self.assertGreater(wheel_factor((0,-4),(0,0),reverse=True),1)
    def test_trackpad_momentum(self):
        for y in (-10,10):self.assertEqual(wheel_factor((0,y),(0,y),momentum=True),1)
    def test_large_orthophoto_relative_minimum(self):
        fit=.0003
        self.assertAlmostEqual(bounded_zoom(fit,1.2,fit),fit*1.2)
        self.assertAlmostEqual(bounded_zoom(fit,.001,fit),fit*.95)
        self.assertAlmostEqual(bounded_zoom(fit,1000,fit),fit*64)
    def test_zoom_never_reverses_at_resize_or_limit(self):
        self.assertEqual(bounded_zoom(.001,.8,.01),.001)
        self.assertEqual(bounded_zoom(100,1.2,1),100)
        self.assertEqual(bounded_zoom(.001,1,.01),.001)
    def test_native_pinch(self):
        self.assertAlmostEqual(pinch_factor(.1),1.1);self.assertAlmostEqual(pinch_factor(-.1),.9);self.assertEqual(pinch_factor(0),1);self.assertEqual(pinch_factor(float('nan')),1)
