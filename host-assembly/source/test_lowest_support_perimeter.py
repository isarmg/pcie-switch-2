import math
import unittest
import cadquery as cq

from lowest_support_perimeter import perimeter_belt, planar_face


class PerimeterWitness(unittest.TestCase):
    def test_closed_ring_is_continuous_and_translatable(self):
        w=cq.Wire.makeCircle(10.,cq.Vector(0,0,25.),cq.Vector(0,0,1.))
        q=perimeter_belt(w,22.6,1.,.2)
        self.assertTrue(q.isValid())
        self.assertAlmostEqual(q.Volume(),math.pi*(11**2-9**2)*.2,places=7)
        self.assertAlmostEqual(q.BoundingBox().zmin,22.6,places=6)

    def test_planar_face_does_not_accept_noncoincident_z(self):
        s=cq.Workplane("XY").box(3,3,2,centered=(True,True,False)).val()
        self.assertAlmostEqual(planar_face(s,2).Area(),9.,places=7)
        with self.assertRaises(ValueError): planar_face(s,1.9)

if __name__=="__main__": unittest.main()
