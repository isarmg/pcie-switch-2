"""Check full-mate bounding envelopes against the compact G4 shell, not fabrication."""
import argparse
import hashlib
import json
from pathlib import Path

import cadquery as cq
import numpy as np

from build_pcie_shell import DEPTH, HEIGHT, WALL, extend
from print_models.profiles import boundary

BOARD = (Path(__file__).resolve().parent.parent /
         "outputs/E1S_PEX88096_Gen4/Compact_100x46/E1S_12_100x46.step")
THICKNESS, DRIVE_LENGTH, MATE_STANDOFF = 5.9, 111.49, 3.17


def top_profile(wall):
    edges = extend(boundary("mac-mini", "g4", wall)[0], DEPTH)
    samples = np.vstack([s.xy(np.linspace(0, 1, 4097)) for s in edges])
    keep = (samples[:, 0] >= 0) & (samples[:, 1] >= 0)
    x, y = samples[keep].T
    order = np.lexsort((y, x))[::-1]
    x, y = x[order], y[order]
    ux, idx = np.unique(x, return_index=True)
    return ux, y[idx]


def check(step):
    solids = cq.importers.importStep(str(step)).val().Solids()
    bounds = [s.BoundingBox() for s in solids]
    pcb, = [b for b in bounds if b.xlen > 99 and b.ylen > 45]
    slots = sorted([(b.xmin+b.xmax)/2 for b in bounds
                    if abs(b.xlen-6) < .001 and abs(b.zmax-10.645) < .001])
    if len(slots) != 12 or not np.allclose(np.diff(slots), 8, atol=.001):
        raise ValueError("Unexpected connector count or locations")
    # Ten pieces are the two USB-C frames/tongues in this specific STEP.
    # Openings are assumed for them, not modeled; fail rather than hide any other rear component.
    def usb(b):
        return (b.zmin < -7 and b.zmax < .0 and b.xlen <= 3.001
                and any(b.xmin >= c-1.501 and b.xmax <= c+1.501 for c in (76,88)))
    usb_parts = [b for b in bounds if usb(b)]
    if len(usb_parts) != 10:
        raise ValueError("Unexpected port envelopes; recheck the STEP before excluding")
    rest = [b for b in bounds if not usb(b)]
    shift_x = np.linspace(-4, 4, 16001)
    top_x, top_y = top_profile(WALL)
    outer_x, outer_y = top_profile(0)
    def limit(x):
        return np.interp(x, top_x, top_y, right=-1e5)
    left = min(slots)-THICKNESS/2
    right = max(slots)+THICKNESS/2
    drive_front = pcb.zmax + DRIVE_LENGTH + MATE_STANDOFF
    front = limit(np.maximum(abs(left-50+shift_x),abs(right-50+shift_x))) - drive_front
    rear = np.full_like(front, -np.inf)
    for b in rest:
        outermost = np.maximum(abs(b.xmin-50+shift_x),abs(b.xmax-50+shift_x))
        front = np.minimum(front, limit(outermost)-b.zmax)
        rear = np.maximum(rear, -limit(outermost)-b.zmin)
    space = front-rear
    best = int(np.argmax(space))
    aligned = DEPTH/-2 - min(b.zmin for b in usb_parts)
    local_x = max(abs(b.xmax-50) for b in usb_parts)
    local = -np.interp(local_x, outer_x, outer_y) - min(b.zmin for b in usb_parts)
    center = len(shift_x)//2
    def at(z):
        return {"front_mm": round(float(front[center]-z), 4),
                "rear_mm": round(float(z-rear[center]), 4)}
    return {
        "step_sha256": hashlib.sha256(step.read_bytes()).hexdigest(),
        "step_solids": len(solids), "slots": len(slots), "pitch_mm": 8,
        "ssd_thickness_mm": THICKNESS, "board_height_mm": round(float(pcb.ylen), 4),
        "internal_height_mm": round(HEIGHT-2*WALL, 4),
        "nominal_vertical_free_mm": round(float(HEIGHT-2*WALL-pcb.ylen), 4),
        "full_mate_pcb_face_to_drive_front_mm": DRIVE_LENGTH+MATE_STANDOFF,
        "through_panel_port_pieces_excluded": len(usb_parts),
        "rear_ports_aligned_to_global_skin": at(aligned),
        "rear_ports_shifted_to_curved_skin": at(local),
        "best_front_plus_rear_free_mm": round(float(space[best]), 4),
        "best_lateral_shift_mm": round(float(shift_x[best]), 4),
        "clearance_model": "rectangular component/SSD envelopes; sampled G4; no tolerance, guides, service stroke or plug",
        "full_fit_verified": bool(space[best] > 0),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--board", type=Path, default=BOARD)
    print(json.dumps(check(p.parse_args().board), indent=2))
