import os, tempfile, unittest
from pathlib import Path
from audit_lpddr import ROOT, intel, match, micron

class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host, cls.common = intel(Path(os.environ['INTEL_BALL_XLSX']))
        cls.device = micron(ROOT/'mic_y52p_ball_grid.txt')
        cls.table = match(cls.host, cls.common, cls.device)

    def test_endpoint_anchors(self):
        d = {(ref,b): (sig,logical,host,status) for ref,b,sig,logical,host,_,status in self.table}
        self.assertEqual(d['U_MEM1','D1'][:3], ('DQ0_A','DDR0_DQ[0][0]','DW58'))
        self.assertEqual(d['U_MEM4','D15'][:3], ('DQ8_A','DDR6_DQ[1][0]','T57'))
        self.assertEqual(d['U_MEM1','H1'][2], 'G59')
        self.assertEqual(d['U_MEM1','H15'][1], 'U_MEM1_ZQ_A_TO_VDDQ_240R_1PCT')
        self.assertEqual(sum(row[-1]=='BLOCKED_NO_PUBLIC_HOST_DMI_MAP' for row in self.table),16)
        self.assertTrue(all(not row[4] for row in self.table if row[-1].startswith('BLOCKED')))

    def test_ascending_descending_alias_permutation(self):
        # Intel 842704 §18.1.10 Table 61: each row describes the same physical pad.
        perm=dict(zip(('CA6','CA5','CA4','CA3','CA2','CS0','CS1','CA1','CA0'),
                      ('CA0','CA1','CS1','CS0','CA2','CA3','CA4','CA5','CA6')))
        for c in self.host:
            for key,(_,aliases,_) in c.items():
                s=key.replace('[','').replace(']','')
                if s in perm:
                    self.assertEqual(aliases.split('/')[-1].split('_',1)[1].replace('[','').replace(']',''),perm[s])

    def test_source_shape_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            bad=Path(d)/'grid.txt'
            bad.write_text((ROOT/'mic_y52p_ball_grid.txt').read_text().replace('RESET_N','NC'))
            with self.assertRaisesRegex(ValueError,'H1'):
                micron(bad)
            with self.assertRaisesRegex(ValueError,'Unverified Intel'):
                intel(bad)
