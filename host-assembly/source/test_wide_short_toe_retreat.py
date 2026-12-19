import unittest

from removable_top_fingers import limits, positive, swept_box
from wide_short_toe_retreat import ALLOWANCE, CANDIDATES, edges, two_sided_gap


class WideRetreat(unittest.TestCase):
    def test_releases_away_on_both_sides(self):
        for ident,_,q,d in edges(CANDIDATES['area_preserving']):
            s=swept_box(q,(0,d,0))
            self.assertGreater(positive(s,q),0)
            self.assertEqual((limits(q)[1][0]>0), d>0, ident)

    def test_real_rigid_profile_bound(self):
        _,_,tip,_,_,outer,_=CANDIDATES['area_preserving']
        self.assertAlmostEqual(two_sided_gap(outer-tip),.145)

    def test_even_ideal_common_stem_cannot_meet_reference(self):
        self.assertAlmostEqual(two_sided_gap(.75),.25)
        self.assertLess(two_sided_gap(.75),ALLOWANCE)

    def test_each_station_physically_connects(self):
        decoded=dict((ident,q) for ident,_,q,_ in edges(CANDIDATES['area_preserving']))
        for x in (-16,16):
            for side in (-1,1):
                prefix=f'edge{x:+d}_{side:+d}'
                stem=decoded[prefix+'_shank']
                for toe in ('main','isolation','lower-vc'):
                    self.assertGreater(positive(stem,decoded[prefix+'_'+toe+'-toe']),0)
