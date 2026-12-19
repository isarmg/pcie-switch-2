import unittest
from upper_signal_stiffener_gate import backs

class BacksideEnvelopes(unittest.TestCase):
    def test_without_adhesive_has_exactly_six_material_parts(self):
        tracks=dict(backs(.20,0))
        self.assertEqual(len(tracks),6)
        self.assertAlmostEqual(tracks["signal-1-upper-stiffener"].BoundingBox().xlen,.20)
        self.assertAlmostEqual(tracks["signal-3-lower-stiffener"].BoundingBox().zlen,.20)

    def test_adhesive_is_separate_on_each_end(self):
        tracks=dict(backs(.30,.02))
        self.assertEqual(len(tracks),12)
        a=tracks["signal-2-upper-adhesive"].BoundingBox()
        b=tracks["signal-2-upper-stiffener"].BoundingBox()
        self.assertAlmostEqual(a.xlen,.02)
        self.assertAlmostEqual(a.xmin,b.xmax)
        a=tracks["signal-2-lower-adhesive"].BoundingBox()
        b=tracks["signal-2-lower-stiffener"].BoundingBox()
        self.assertAlmostEqual(a.zlen,.02)
        self.assertAlmostEqual(a.zmax,b.zmin)

    def test_rejects_negative_allowance(self):
        with self.assertRaises(ValueError):
            list(backs(.20,-.03))

if __name__=="__main__": unittest.main()
