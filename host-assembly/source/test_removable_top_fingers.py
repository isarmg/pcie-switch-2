import unittest
from removable_top_fingers import *


class TrajectoryTests(unittest.TestCase):
    def test_swept_box_is_continuous_not_endpoints(self):
        a=box(0,1,0,1,0,1)
        q=box(1.5,1.9,0,1,0,1)
        self.assertFalse(positive(a,q))
        self.assertFalse(positive(a.translate((3,0,0)),q))
        self.assertAlmostEqual(positive(swept_box(a,(3,0,0)),q),.4,places=6)

    def test_reject_non_axial_sweep(self):
        with self.assertRaises(AssertionError):
            swept_box(box(0,1,0,1,0,1),(1,1,0))

    def test_touch_is_not_penetration(self):
        a=box(0,1,0,1,0,1)
        o=indexed({'board':box(0,1,0,1,1,2)})
        self.assertEqual(measure(a,o)['positive_overlap_mm3'],{})
        self.assertEqual(measure(a,o)['gap_mm'],0)
        self.assertTrue(measure(a.translate((0,0,.001)),o)['positive_overlap_mm3'])

    def test_bk35_trial_does_not_inflate_book_adhesive(self):
        a=stiffeners(.32); b=stiffeners(.22)
        self.assertEqual(len(a),6)
        for k in a.keys():
            self.assertGreater(a[k].Volume(),b[k].Volume())


if __name__=='__main__':
    unittest.main()
