import unittest
from collections import Counter
from ptl386h_storage_io import rows

class StorageIO(unittest.TestCase):
    def setUp(self):
        self.pins={(r[1],r[5]):r for r in rows()}
    def test_media_and_logical_host_coverage(self):
        self.assertEqual(len(self.pins),336)
        self.assertEqual(Counter(r[1] for r in self.pins.values() if r[9]),
                         {'L1':16,'L2':8,'L3':8,'R1':16,'R2':8,'R3':8})
        self.assertEqual(len({r[9] for r in self.pins.values() if r[9]}),64)
    def test_nonreversed_pair_mapping(self):
        for slot,a,b in [('L1','A1','A2'),('L2','C1','C2'),('L3','D1','D2'),
                         ('R1','B1','B2'),('R2','C3','C4'),('R3','D5','D6')]:
            self.assertEqual(self.pins[slot,'A17'][9],f'PCIE_{a}_RX_N')
            self.assertEqual(self.pins[slot,'B21'][9],f'PCIE_{b}_TX_P')
    def test_no_gen5_x4_or_physical_pins_guessed(self):
        for slot in ('L2','L3','R2','R3'):
            for side in 'AB':
                for pin in (23,24,26,27):
                    self.assertEqual(self.pins[slot,f'{side}{pin}'][7],'no_connect_unused_x2')
        self.assertTrue(all(not r[-2] and not r[-1] for r in self.pins.values()))
    def test_single_port_reference_and_power(self):
        self.assertEqual(self.pins['L1','B14'][6:9],('REFCLKn0','to_media','L1_REFCLKn0'))
        self.assertEqual(self.pins['L1','A14'][6:9],('REFCLKn1','no_connect',''))
        self.assertTrue(all(self.pins['L1',f'B{n}'][6]=='12V' for n in range(1,7)))
