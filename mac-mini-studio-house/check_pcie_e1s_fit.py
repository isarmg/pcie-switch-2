"""Screen centered axis-aligned E1.S banks against the 5×8×2 G4 enclosure."""
import json

import numpy as np

from print_models.g4 import selected_profile

# Same envelope and offset as build_pcie_shell.py. No CAD kernel is needed.
OUTER = (203.2, 127.0, 50.8)
WALL = 2.0
WIDTH, DEPTH, HEIGHT = (d - 2 * WALL for d in OUTER)
EXTEND = (OUTER[0] - OUTER[1]) / 2
G4 = selected_profile("mac-mini")
TOP_TANGENT = G4.tangent + EXTEND
DIAGONAL_X, DIAGONAL_Y = G4.position(1, WALL) + [EXTEND, 0]


def half_depth_at(x):
    """Inner +Y boundary at |x|, by bisection on the actual G4 law."""
    x = abs(x)
    if x > WIDTH / 2:
        return None
    if x == WIDTH / 2:
        return float(G4.tangent)
    if x <= TOP_TANGENT:
        return DEPTH / 2
    mirrored = x > DIAGONAL_X
    lo, hi = 0.0, 1.0
    for _ in range(48):
        mid = (lo + hi) / 2
        a, b = G4.position(mid, WALL)
        current = (b if mirrored else a) + EXTEND
        if (current < x) != mirrored:
            lo = mid
        else:
            hi = mid
    a, b = G4.position((lo + hi) / 2, WALL)
    return float(a if mirrored else b)


def plan_clearance(width, depth):
    """Total Y clearance over centered rectangle corners; negative means overlap."""
    limit = half_depth_at(width / 2)
    return -float("inf") if limit is None else 2 * limit - depth


def assess(slots, thickness, pitch, insertion_axis, installed_extra):
    # SFF-TA-1006 tables 5-3/5-4 worst high-side size, excludes latch/rails.
    thickness_max = thickness + 0.35
    span = thickness_max + (slots - 1) * pitch
    length = 118.75 + 0.55 + installed_extra
    width, depth = (length, span) if insertion_axis == "long" else (span, length)
    clearance = plan_clearance(width, depth)
    return {
        "slots": slots,
        "drive_nominal_thickness_mm": thickness,
        "proposed_slot_pitch_mm": pitch,
        "drive_insertion_axis": insertion_axis,
        "installed_extra_assumption_mm": installed_extra,
        "xy_mm": [round(width, 3), round(depth, 3)],
        "min_drive_to_drive_gap_mm": round(pitch - thickness_max, 3),
        "total_short_axis_clearance_at_corners_mm": (
            round(clearance, 3) if np.isfinite(clearance) else None
        ),
        "fits_corner_and_pitch_screen": bool(clearance >= 0 and pitch >= thickness_max),
    }


def main():
    # The 4.77 mm scenario reserves 3.17 mm for mating geometry and 1.60 mm
    # for PCB; it is a sensitivity input, not a verified mechanical dimension.
    cases = [
        ("as_drawn_12", 12, 9.5, 8, "long", 0),
        ("12_redesigned_long", 12, 9.5, 10.15, "long", 4.77),
        ("15_long_no_hardware", 15, 9.5, 9.85, "long", 0),
        ("15_short_no_hardware", 15, 9.5, 10.5, "short", 0),
        ("15_short_thin_hardware", 15, 9.5, 10.5, "short", 2),
        ("15_short_backplane_assumption", 15, 9.5, 10.5, "short", 4.77),
        ("15_stock_15mm_best_case", 15, 15, 15.35, "short", 0),
    ]
    results = {name: assess(*args) for name, *args in cases}
    # Edge and diagonal checks, plus topology and pitch regressions.
    assert abs(half_depth_at(WIDTH / 2) - G4.tangent) < 1e-9
    assert abs(half_depth_at(float(DIAGONAL_X)) - DIAGONAL_Y) < 1e-9
    assert half_depth_at(WIDTH / 2 + 0.001) is None
    assert not results["as_drawn_12"]["fits_corner_and_pitch_screen"]
    assert results["12_redesigned_long"]["fits_corner_and_pitch_screen"]
    assert not results["15_long_no_hardware"]["fits_corner_and_pitch_screen"]
    assert not results["15_short_backplane_assumption"]["fits_corner_and_pitch_screen"]
    assert not results["15_stock_15mm_best_case"]["fits_corner_and_pitch_screen"]
    print(json.dumps({
        "inside_centerline_xyz_mm": [round(d, 3) for d in (WIDTH, DEPTH, HEIGHT)],
        "drive_only_z_headroom_mm": round(HEIGHT - (33.75 + 0.25), 3),
        "existing_rotated_backplane_z_headroom_mm": round(HEIGHT - 46, 3),
        "cases": results,
    }, indent=2))


if __name__ == "__main__":
    main()
