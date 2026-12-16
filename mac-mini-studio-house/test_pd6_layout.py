import unittest

from build_pd6_layout import BACKPLANE_RELIEF, copper_plate, layout, power_budget, validate


class SixBayStudy(unittest.TestCase):
    def test_reference_geometry(self):
        boxes, mating = layout()
        self.assertEqual(len(validate(boxes, mating)), 22)
        self.assertEqual(len(mating), 6)
        self.assertEqual(boxes["Host board full-height reserve"][:2], (-55,-51))
        self.assertEqual(boxes["Host board full-height reserve"][3:5], (55,51))
        self.assertNotIn("PD and DC-DC reserve", boxes)
        from pd6_platform import PLACEMENT
        self.assertEqual(PLACEMENT["INTEGRATED_PD_EPR_DC_DC"][0] -
                         boxes["Battery including protection reserve"][3], 25)
        self.assertAlmostEqual(boxes["Copper plate 3"][5] - boxes["Copper plate 1"][2], 18)
        self.assertAlmostEqual(boxes["E1S 2.1"][2]-boxes["E1S 1.1"][5], 2.1)
        self.assertAlmostEqual(copper_plate(0).BoundingBox().xlen, 122.5, places=4)
        backplane = boxes["New backplane laminate reserve"]
        self.assertLess(BACKPLANE_RELIEF[1],backplane[1])
        self.assertGreater(BACKPLANE_RELIEF[3],backplane[4])
        self.assertGreater(boxes["Copper plate 2"][4], boxes["Socket 1.1"][1])

    def test_collision_and_protrusion_rejected(self):
        boxes, mating = layout()
        boxes["Battery including protection reserve"] = (-8, -35, 3, 40, 35, 20)
        with self.assertRaisesRegex(ValueError, "Unexpected overlap"):
            validate(boxes, mating)
        boxes, mating = layout()
        boxes["New backplane laminate reserve"] = (-48.25, 59.5, 27.5, 48.25, 60.7, 43.1)
        with self.assertRaisesRegex(ValueError, "exceeds the actual G4 cavity"):
            validate(boxes, mating)

    def test_epr_input_not_output(self):
        p = power_budget()
        self.assertEqual(p["input_max_W"],240)
        self.assertEqual(p["estimated_downstream_W"],216)
        self.assertEqual(p["remaining_other_loads_all_disks_active_W"],-4)
        self.assertEqual(p["remaining_other_loads_three_disks_active_W"],56)


if __name__ == "__main__":
    unittest.main()
