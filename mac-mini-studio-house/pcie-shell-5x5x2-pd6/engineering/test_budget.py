import unittest
from decimal import Decimal as D
from budget import record, power, stack, assess

class BudgetTests(unittest.TestCase):
    def test_existing_18_is_nominal_only(self):
        x=record()
        self.assertEqual(x['two_reference_layers_nominal_mm'],D("18"))
        self.assertFalse(x['nominal_18mm_DFM']['height_pass'])
    def test_original_solidigm_fails_without_interface(self):
        self.assertEqual(stack([2]*3,[9.5]*2,[]),25)
        self.assertFalse(record()['unmodified_PS1010_18mm_DFM']['stock_drive_within_5p9mm'])
    def test_tolerance_candidate(self):
        x=record()
        self.assertEqual(x['candidate_tolerance_stack_mm'],D("19.19"))
        self.assertEqual(x['proposed_margin_stack_mm'],D(".31"))
        self.assertEqual(x['proposed_roof_gap_mm'],D("1.80"))
    def test_load(self):
        self.assertEqual(power(12)['headroom_after_reserve_W'],44)
        self.assertEqual(power(25)['headroom_after_reserve_W'],-34)
        self.assertEqual(power(12,efficiency=.85)['headroom_after_reserve_W'],32)
    def test_geometry_never_grants_production_approval(self):
        a=assess(20,D(19),5.9,"sample",{})
        self.assertTrue(a['height_pass'])
        self.assertFalse(a['approved_for_fabrication'])

if __name__=="__main__":
    unittest.main()
