import math
import unittest

from removable_top_fingers import limits,positive,swept_box
from planar_fold_fixture import (
    BORE_R, AXIS_R, fold_cover, folded_cover, stem, toe, turn, TIERS,
)

class PlanarFold(unittest.TestCase):
    def test_full_rotation_envelope_includes_multiple_intermediate_shapes(self):
        for y in (-1,1):
            g=toe(8.,y,'pcb')
            b=fold_cover(8.,y,'pcb')
            for deg in (0.,13.,27.5,48.,73.,90.):
                v=turn(g,8.,y,deg)
                self.assertAlmostEqual(positive(b,v),g.Volume(),places=7)
    def test_closed_rotation_error_cover(self):
        for side in (-1,1):
            for tier in TIERS:
                g=toe(8.,side,tier)
                cover=folded_cover(8.,side,tier,2.)
                for angle in (88.,89.,90.,91.,92.):
                    self.assertAlmostEqual(positive(cover,turn(g,8.,side,angle)),g.Volume(),places=7)
    def test_pivot_bore_remains_clear_and_axially_captured(self):
        self.assertGreater(BORE_R,AXIS_R)
        pin=stem(8.,-1)
        for t in TIERS:
            toe_=toe(8.,-1,t)
            self.assertLess(positive(pin,toe_),1e-8)
            self.assertGreater(positive(pin,toe_.translate((0,0,.02))),0)
            self.assertGreater(positive(pin,toe_.translate((0,0,-.02))),0)
    def test_lift_cover_reaches_full_height(self):
        b=folded_cover(8.,1,'isolation')
        a=swept_box(b,(0,0,31.))
        self.assertAlmostEqual(limits(a)[2][0],limits(b)[2][0],places=5)
        self.assertAlmostEqual(limits(a)[2][1]-limits(b)[2][1],31.,places=5)
