import unittest
from slot_reset import corners,HeldReset,NETS
class Timing(unittest.TestCase):
    def test_thresholds_and_timing(self):
        c=corners()
        self.assertGreater(c['fall_V'][0],10.8)
        self.assertLess(c['rise_V'][1],11.48)
        self.assertGreater(c['CT_charge_delay_estimate_ms'][0],100)
    def test_logic_levels(self):
        c=corners()
        self.assertGreater(c['powered_PIN_min_high_V'],2)
        self.assertLess(c['powered_PIN_max_low_V'],.8)
        self.assertLess(c['VDD_0_PIN_max_V'],.8)
    def test_timer_restarts_after_brownout(self):
        m=HeldReset(11,11.2,.153)
        self.assertFalse(m.release(0,12,True))
        self.assertFalse(m.release(.152,12,True))
        self.assertTrue(m.release(.154,12,True))
        self.assertFalse(m.release(.155,10.8,True))
        self.assertFalse(m.release(.157,11.1,True))
        self.assertFalse(m.release(.158,12,True))
        self.assertFalse(m.release(.31,12,True))
        self.assertTrue(m.release(.312,12,True))
    def test_host_gate_and_boundary(self):
        m=HeldReset(11,11.2,.15)
        self.assertFalse(m.release(0,12,False))
        self.assertFalse(m.release(1,12,False))
        self.assertTrue(m.release(1.1,12,True))
        self.assertFalse(m.release(1.2,12,False))
        self.assertEqual(NETS['U3'],{1:'GND',2:'GND',3:'L1_SLOT_READY',4:'L1_PERST_DRV',5:'L1_RST3V3',6:'L1_HOST_READY'})
if __name__=='__main__':unittest.main()
