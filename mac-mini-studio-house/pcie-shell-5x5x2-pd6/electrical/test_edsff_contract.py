import csv
from pathlib import Path
import tempfile, unittest
from edsff_contract import contacts,make

class ContractTests(unittest.TestCase):
    def test_drawings(self):
        a=contacts()
        self.assertEqual(len(a),56)
        self.assertEqual(a['B11'],('P3V3_AUX_SLOT','to_media'))
        self.assertEqual({k for k,v in a.items() if v[0]=='P12V_SLOT'},{'B1','B2','B3','B4','B5','B6'})
        self.assertEqual(a['A12'][0],'PRSNT_N')
        self.assertEqual(a['B10'][0],'PERST_N')
        self.assertEqual(a['B7'][1],a['B8'][1])
    def test_direction_and_no_swaps(self):
        a=contacts()
        for lane,p in enumerate((17,20,23,26)):
            for offset,pol in enumerate(('N','P')):
                self.assertEqual(a[f'A{p+offset}'],(f'HOST_RX{lane}_{pol}','from_media'))
                self.assertEqual(a[f'B{p+offset}'],(f'HOST_TX{lane}_{pol}','to_media'))
    def test_generated_unique_media_pin_not_host_pin(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);make(p)
            with (p/'PD6-EDSFF-56x6.csv').open() as f:
                entries=list(csv.DictReader(f))
            self.assertEqual(len({(x['reference'],x['media_edge_contact']) for x in entries}),336)
            self.assertEqual({x['physical_position'] for x in entries if x['pcie_generation_target']=='5'},{'L2'})
            self.assertFalse(any(x['cpu_ball'] or x['board_connector_contact'] for x in entries))
            self.assertFalse(any(x['net_intent'] for x in entries if x['direction_or_state']=='not_connected'))

if __name__=='__main__':
    unittest.main()
