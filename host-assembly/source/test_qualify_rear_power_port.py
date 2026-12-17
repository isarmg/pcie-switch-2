import json
from pathlib import Path
from unittest import TestCase
from qualify_rear_power_port import check

class TestFixedJ2(TestCase):
    def test_even_favorable_mouth_is_blocked(self):
        current=json.loads((Path(__file__).resolve().parents[1] / "reports" / 'rear-usbc-check.json').read_text())
        r=check(current)
        self.assertEqual(r['nominal_center_mismatch_mm'],1.76)
        self.assertEqual(r['actual_center_z_mm'],23.64)
        self.assertEqual(r['nominal_mouth_obscured_mm'],1.03)
        self.assertEqual(r['mouth_obscured_interval_mm'],[.77,1.31])
        self.assertFalse(r['passes_center_slice'])
        self.assertFalse(r['install_approved'])

    def test_ch_only_raise_does_not_certify_part(self):
        current=json.loads((Path(__file__).resolve().parents[1] / "reports" / 'rear-usbc-check.json').read_text())
        nominal=check(current)
        self.assertEqual(nominal['board_top_required_for_nominal_alignment_z_mm'],20.36)
        current['vertical_offset_from_PCB_top_to_USB_axis_mm']=5.04
        moved=check(current)
        self.assertEqual(moved['nominal_center_mismatch_mm'],0)
        self.assertFalse(moved['electric_or_epr_qualification'])
        self.assertFalse(moved['full_3d_fit_verified'])
        self.assertFalse(moved['install_approved'])
