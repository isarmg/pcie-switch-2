"""Read-only board, vapor chamber, cover and carrier clearance checks on a grouped STEP."""
import argparse
import json
from pathlib import Path

from flat_housing import overlap
from inset_cover import check as check_enclosure
from step_io import read


def certify(parts, ssd_down=False):
    assert len(parts) == 50, "Expected the current grouped host, with 50 solids"
    enclosure_checks = check_enclosure(parts, ssd_down)
    b = [part.BoundingBox() for part in parts]
    above = (b[2].zmin - b[4].zmax) if ssd_down else (b[4].zmin - b[2].zmax)
    below = (b[3].zmin - b[2].zmax) if ssd_down else (b[2].zmin - b[3].zmax)
    assert abs(above - 5.8) < 1e-4 and abs(below - 1.1) < 1e-4
    d = -.01 if ssd_down else .01
    contact = [parts[i].translate((0, 0, d)).intersect(parts[1], tol=1e-7).Volume() / abs(d)
               for i in (6, 7)]
    assert min(contact) > 100
    holder_checks = overlap(parts, (20, 21))
    b_gap = (min(b[i].zmin for i in (20, 21)) - b[3].zmax) if ssd_down else (
        b[3].zmin - max(b[i].zmax for i in (20, 21)))
    assert b_gap >= -1e-4
    return {"above_board_mm": round(above, 6), "below_board_to_copper_mm": round(below, 6),
            "carrier_to_backing_mm": round(b_gap, 6),
            "copper_cover_nominal_contact_mm2": [round(area, 6) for area in contact],
            "enclosure_boolean_pair_checks": enclosure_checks,
            "carrier_boolean_pair_checks": holder_checks,
            "geometry_only": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assembly", type=Path)
    parser.add_argument("--ssd-down", action="store_true")
    args = parser.parse_args()
    print(json.dumps(certify(read(args.assembly), args.ssd_down), indent=2))
