import unittest
import pd6_platform as p

class Platform(unittest.TestCase):
    def test_six_root_ports_and_lane_budget(self):
        r = p.record()
        self.assertEqual((r["total_advertised_lanes"],r["routed_lanes_target"]),(28,24))
        self.assertIsNone(r["active_switch"])
        self.assertEqual(r["package_planform_mm"],[50,25])
        self.assertEqual(r["by_gen_payload_before_protocol_overhead_one_way_GBs"],
                         {"Gen4_x4":7.877,"Gen5_x4":15.754})
    def test_no_bifurcation_assumption(self):
        m=dict(p.DIRECT_SLOTS)
        m["E1S 2.3"]=("G5-0",4)
        with self.assertRaises(ValueError):
            p.validate_slots(m)
    def test_overlap_is_rejected(self):
        with self.assertRaises(ValueError):
            p.validate_floorplan({"one":(0,0,10,10),"second":(9,9,11,11)})

if __name__=="__main__":
    unittest.main()
