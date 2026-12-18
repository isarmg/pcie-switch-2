"""Test the geometric acceptance and rejection independently of file export."""
import unittest
from upper_power_flex_route import checks, box, flex, power_ends, stiffeners, EPS, ROWS

class TestPressEnvelope(unittest.TestCase):
    def test_boolean_rejects_interference_not_contact(self):
        cube=box(0,1,0,1,0,1)
        occ={"touch":box(1,2,0,1,0,1),"strike":box(.9,2,0,1,0,1)}
        d=checks(cube,occ)
        self.assertEqual(d['minimum_mm'],0)
        self.assertEqual(d['positive_overlap_mm3'],{"strike":.1})

    def test_three_routes_attach_to_each_pair_without_interpenetration(self):
        for cy in ROWS:
            y=cy+(-7.5 if cy>0 else 7.5)
            f=flex(y)
            for mate, displacement in zip(power_ends(y),((.01,0,0),(0,0,-.01))):
                self.assertLess(f.intersect(mate).Volume(),EPS)
                self.assertGreater(f.translate(displacement).intersect(mate).Volume(),.02)
            for back in stiffeners(y):
                self.assertLess(f.intersect(back).Volume(),EPS)
                self.assertLess(f.distance(back),EPS)

if __name__=='__main__':
    unittest.main()
