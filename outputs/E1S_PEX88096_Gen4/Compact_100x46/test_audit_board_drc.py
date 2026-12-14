"""Run with the KiCad system Python, from any directory."""
import json
from pathlib import Path
import tempfile
import unittest

import audit_board_drc as audit


DIRECTORY = Path(__file__).resolve().parent


class TestArchive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = audit.inspect(DIRECTORY)

    def test_pin_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / audit.PCB).write_text("modified")
            with self.assertRaisesRegex(ValueError, "Git blob mismatch"):
                audit.provenance(p)

    def test_ground(self):
        g = self.result["ground"]
        self.assertEqual(g["board_U9002_ground_pad_count"], 799)
        self.assertEqual(len({p["uuid"] for p in g["pads"]}), 499)
        self.assertEqual(len({p["ball"] for p in g["pads"]}), 499)
        self.assertEqual(g["unique_reported_non_pad_item_count"], 106)
        self.assertEqual(g["unconnected_edges_by_type"], {"pad_to_pad": 342, "pad_to_copper": 157})

    def test_upstream(self):
        self.assertEqual(len(self.result["upstream_lanes"]), 16)
        self.assertEqual(sum(s["archive_closed"] for lane in self.result["upstream_lanes"]
                             for s in lane["sections"]), 32)
        warnings = self.result["co_located_upstream_drills"]
        self.assertEqual([w["net"] for w in warnings],
                         ["/UPSTREAM/CPU_TX1_P_TX", "/UPSTREAM/CPU_TX2_P_TX"])
        self.assertEqual([w["xy_mm"] for w in warnings],
                         [[54.117994, 32.231878], [54.825892, 32.231878]])
        for w in warnings:
            self.assertEqual({v["via_type"] for v in w["vias"]}, {"microvia", "buried"})

    def test_committed_output(self):
        saved = json.loads((DIRECTORY / "DRC_AUDIT.json").read_text(encoding="utf-8"))
        for payload in (saved, self.result):
            payload["provenance"].pop("reader_kicad_version", None)
        self.assertEqual(json.loads(json.dumps(self.result)), saved)


if __name__ == "__main__":
    unittest.main()
