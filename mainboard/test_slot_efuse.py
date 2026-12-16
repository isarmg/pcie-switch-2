import unittest
from slot_efuse import summarize

class Size(unittest.TestCase):
    def setUp(self): self.r=summarize()
    def test_supply_window_can_start_on_rising_supply(self):
        lo,hi=self.r['proposed_12V_bus_window_V']
        self.assertLess(self.r['uv_on_V'][1],lo)
        self.assertGreater(self.r['ov_rising_off_V'][0],hi)
        self.assertLess(self.r['ov_rising_off_V'][1],13.2)
    def test_drive_legal_pulse_below_min_fuse_trip(self):
        r=self.r
        self.assertGreater(r['drive_pulse_margin_to_min_trip_A'],0)
        self.assertLess(r['current_trip_A_scaled_for_1pct_R'][1],5.5)
        self.assertGreater(r['branch_min_drive_voltage_at_100us_peak_V'],10.8)
    def test_blank_and_ramp_are_distinct(self):
        r=self.r
        self.assertGreater(r['itimer_interval_ms'][0],.1)
        self.assertAlmostEqual(r['rise_typical_12V_ms'],19.8)
        self.assertLess(r['capacitive_current_5uF_plus_local_0p1uF_est_mA'],4)
    def test_pg_not_reset_supervisor_and_no_power_on_claim(self):
        r=self.r
        self.assertLess(r['pg_fall_V'][0],10.8)
        self.assertFalse(r['released_for_power_on'])
        self.assertFalse(r['spice_or_physical_run'])
