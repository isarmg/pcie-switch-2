"""A separate 12 V BTB pair per upper drive: DC and landing envelopes only."""
import argparse
import hashlib
import json
import math
from pathlib import Path

from upper_btb_c_loop import MAIN_FACE, LOWER_U, UPPER_FACE, make_loop, STACK, BTB_LENGTH, UPPER_Z
from upper_daughterboard_space import BOARD, ROWS, box
from step_io import read
from lower_current_assembly_gate import SOURCE_SHA256


def dc(w, t, watts, contact=.005):
    rho = 1.724e-8 * (1+.00393*65)
    fpc = 2*rho*(.034/(w*1e-3)+.001/.00025)/(t*1e-6)
    loop = fpc+4*contact+.020
    voltage = (11.4+math.sqrt(11.4**2-4*watts*loop))/2
    current = watts/voltage
    assert abs(11.4-voltage-current*loop) < 1e-10
    return dict(drive_V=round(voltage, 6), current_A=round(current, 6), loop_ohm=round(loop, 9),
                copper_W=round(current**2*fpc, 6), each_contact_W=round(current**2*contact, 6),
                input_minimum_for_10p8_V=round(10.8+loop*watts/10.8, 6))


def run(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == SOURCE_SHA256
    parts = read(path)
    assert len(parts) == 50
    # Model the larger receptacle land-pattern bounds at the full .70 mm stack.
    # This is intentionally NOT the actual polarized housing or FPC termination.
    a, d, h, u, uz = 4.92/2, 2.60/2, .70, 7.50, 45.10
    board = box(*BOARD)
    original = [x for cy in ROWS for x in
                (box(-UPPER_FACE-STACK,-UPPER_FACE,cy-BTB_LENGTH/2,cy+BTB_LENGTH/2,UPPER_Z-1.1,UPPER_Z+1.1),
                 box(-LOWER_U-1.1,-LOWER_U+1.1,cy-BTB_LENGTH/2,cy+BTB_LENGTH/2,MAIN_FACE,MAIN_FACE+STACK),
                 make_loop(cy))]
    results = []
    occupied = [*parts, board, *original]
    for cy in ROWS:
        y = cy-u if cy>0 else cy+u
        for end, q, attach in [
            ("upper",box(-UPPER_FACE-h,-UPPER_FACE,y-a,y+a,uz-d,uz+d),board),
            ("mainboard",box(-LOWER_U-d,-LOWER_U+d,y-a,y+a,MAIN_FACE,MAIN_FACE+h),parts[2])
        ]:
            nudge = (.01,0,0) if end=="upper" else (0,0,-.01)
            contact = q.translate(nudge).intersect(attach).Volume()
            results.append(dict(end=end, y_center_mm=round(y,5),
                                assembly_conflicts=[i for i,p in enumerate(occupied) if q.intersect(p).Volume()>1e-6],
                                shell_gap_mm=round(q.distance(parts[0]),6),
                                land_contact_nudge_mm3=round(contact,6)))
            occupied.append(q)
    rated = dc(1.2,35,37.5)
    assert 11.130 < rated["drive_V"] < 11.131 and 3.36 < rated["current_A"] < 3.38
    assert dc(.7,18,37.5)["drive_V"] < 10.83
    return dict(input_step_sha256=SOURCE_SHA256, landing_stencil_mm=[4.92,2.6], mating_stack_mm=h,
                upper_z_center_mm=uz, placements=results,
                dc_screen=dict(run_25w=dc(1.2,35,25), peak_37p5w=rated,
                               peak_stressed_contacts=dc(1.2,35,37.5,.010),
                               peak_thin_flex=dc(.7,18,37.5)),
                no_new_flex_trace_layout_or_mating_tool_test=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", type=Path)
    print(json.dumps(run(parser.parse_args().step), indent=2, sort_keys=True))
