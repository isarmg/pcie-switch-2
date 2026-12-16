"""Synthetic transition fixtures; not a test of real hardware."""
from io import StringIO
import unittest

from host_power_contract import FIELDS, trace

HEADER = ",".join(FIELDS) + "\n"
START = "0,0,0,0,0,0\n10,1,0,0,0,1\n20,1,1,0,0,1\n"
PG = "109,1,1,1,0,1\n"
RESET_RELEASE = "110,1,1,1,1,1\n"

class TraceTest(unittest.TestCase):
    def verify(self, data):
        return trace(StringIO(HEADER + data))

    def test_nominal_and_brownout_holds_reset(self):
        self.assertTrue(self.verify(START + PG + RESET_RELEASE + "503,0,0,0,0,1\n")["public_rules_trace_pass"])

    def test_premature_power_good(self):
        self.assertTrue(any("99ms" in a for a in self.verify(START + "108.9,1,1,1,0,1\n")["errors"]))

    def test_rail_dropout_restarts_delay(self):
        data = START + "107,0,1,0,0,1\n108,1,1,0,0,1\n" + PG
        self.assertTrue(any("99ms" in a for a in self.verify(data)["errors"]))

    def test_brownout_with_stuck_pwrok(self):
        data = START + PG + RESET_RELEASE + "503,1,0,1,1,1\n"
        self.assertTrue(any("core-well" in a for a in self.verify(data)["errors"]))

    def test_brownout_with_stuck_reset(self):
        data = START + PG + RESET_RELEASE + "503,0,0,0,1,1\n"
        self.assertTrue(any("released" in a for a in self.verify(data)["errors"]))

    def test_false_pulse_during_resume_reset(self):
        data = START + "109,1,1,1,0,0\n109.1,1,1,0,0,0\n"
        self.assertTrue(any("RSMRST#" in a for a in self.verify(data)["errors"]))

    def test_no_boot(self):
        self.assertFalse(self.verify(START)["public_rules_trace_pass"])

    def test_invalid_data(self):
        for row in ("20,1,1,1,0,1\n", "21,1,,1,0,1\n", "NaN,1,1,1,0,1\n"):
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.verify(START + row)

if __name__ == "__main__":
    unittest.main()
