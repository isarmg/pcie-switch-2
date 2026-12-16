import unittest
from ptl386h_contract import validate, PORTS, RAM

class Contract(unittest.TestCase):
    def test_requested_widths(self):
        links=validate()
        self.assertEqual(sorted((v['generation'],v['target_width']) for v in links.values()),
                         [(4,4)]*2+[(5,2)]*4)
        self.assertEqual(len({lane for v in links.values() for lane in v['root_group']}),20)
    def test_d_root_groups_are_x4_and_logical_lane_numbers(self):
        for slot in ('L3','R3'):
            link=validate()[slot]
            self.assertEqual(link['root_config_width'],4)
            self.assertEqual(link["wire_lane_subset"], ("D1","D2") if slot=="L3" else ("D5","D6"))
    def test_no_invented_d_x2_bifurcation(self):
        with self.assertRaises(ValueError):
            validate(PORTS | {'L3':('D',5,(1,2),2),'R3':('D',5,(5,6),2)})
    def test_no_fake_gen5(self):
        with self.assertRaises(ValueError):
            validate(PORTS | {'L1':('A',5,(1,2,3,4),2)})
    def test_no_native_gbe(self):
        with self.assertRaises(ValueError):
            validate(use_native_gbe=True)
    def test_no_duplicate_root_lanes(self):
        with self.assertRaises(ValueError):
            validate(PORTS | {'R3':PORTS['L3']})
    def test_no_388h_four_disk_budget(self):
        with self.assertRaises(ValueError):
            validate({k:v for k,v in PORTS.items() if v[0]!='D'})
    def test_no_old_ram_density(self):
        with self.assertRaises(ValueError):
            validate(memory=RAM|{'package_density_Gbit':128})
