import unittest

from upper_daughterboard_space import box
from upper_top_install import sample_witness, sweep_pieces, vertical_prisms


class SweepTests(unittest.TestCase):
    def test_midstroke_detected_even_if_endpoints_clear(self):
        moving={'piece':box(0,1,0,1,0,1)}
        fixed={'bar':box(.5,1.5,.5,1.5,3,4)}
        r=vertical_prisms(moving,fixed,10.)
        self.assertGreater(r['piece']['witness_prism_overlap_mm3']['bar'],.2)
        self.assertGreater(sample_witness(moving,fixed,r,10.)['piece / bar']['actual_overlap_mm3'],.2)

    def test_aabb_overlap_is_not_positive_geometry(self):
        wall=box(0,8,0,8,0,8).cut(box(2,6,2,6,1,9))
        moving={'piece':box(2.5,3,2.5,3,2,3)}
        r=vertical_prisms(moving,{'shell':wall},10.)
        self.assertEqual(r['piece']['witness_prism_overlap_mm3'],{})
        self.assertIsNone(r['piece']['within_reserve_distance_mm'])

    def test_contact_is_not_volume(self):
        p=box(0,1,0,1,0,1)
        self.assertEqual(len(tuple(sweep_pieces(p,(0,0,5)))),3)
        r=vertical_prisms({'piece':p},{'face':box(0,1,0,1,-1,0)},5.)
        self.assertEqual(r['piece']['witness_prism_overlap_mm3'],{})
        self.assertEqual(r['piece']['within_reserve_distance_mm'],0.)


if __name__=='__main__':
    unittest.main()
