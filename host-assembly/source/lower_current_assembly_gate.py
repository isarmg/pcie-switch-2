"""Check the current 50-solid upright host; neither edit nor release its STEP."""
import argparse
import hashlib
import json
from pathlib import Path

import cadquery as cq

SOURCE_SHA256 = "8ace5be16fb27d453f946b7a57aea85388e8177a0929ed5866a78d0c0538913c"
LOWER = (2, 3, 4, 11, 12, 13, 17, 18, 19, *range(42, 50))
BATTERY = tuple(range(20, 42))


def rnd(x):
    return round(x, 6)


def block(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1-x0, y1-y0, z1-z0, cq.Vector(x0, y0, z0))


def v(a, b):
    return a.intersect(b).Volume()


def sweep(solid, shell, height):
    faces = [f for f in solid.Faces() if f.geomType() == "PLANE" and abs(f.normalAt().z) > .999999]
    assert faces and all(abs(f.normalAt().z) <= 1e-6 for f in solid.Faces() if f not in faces)
    shapes = [solid, *(cq.Solid.extrudeLinear(f.outerWire(), f.innerWires(), cq.Vector(0, 0, height)) for f in faces)]
    return dict(max_swept_intersection_mm3=rnd(max(v(x, shell) for x in shapes)),
                minimum_swept_gap_mm=rnd(min(x.distance(shell) for x in shapes)))


def section_control(solids, i):
    b = solids[i].BoundingBox()
    top = solids[2].BoundingBox().zmax
    sink = solids[4]
    bb = sink.BoundingBox()
    # A 20 micrometre slice stays well inside the straight 2 mm plate.
    z = (bb.zmin + bb.zmax) / 2
    footprint = (b.xmax-b.xmin)*(b.ymax-b.ymin)
    section = block(b.xmin, b.xmax, b.ymin, b.ymax, z-.01, z+.01)
    corridor = block(b.xmin, b.xmax, b.ymin, b.ymax, top, b.zmin)
    # Exact Boolean of the actual model. Does not assume every pin/anchor has
    # the whole housing footprint; no supplier land pattern is in the model.
    area = min(footprint, v(section, sink)/.02)
    return dict(socket_index=i, solder_plane_to_socket_bottom_mm=rnd(b.zmin-top),
                socket_bbox_footprint_mm2=rnd(footprint),
                same_xy_plate_covered_section_mm2=rnd(area),
                same_xy_unblocked_section_mm2=rnd(max(0, footprint-area)),
                complete_vertical_corridor_copper_intersection_mm3=rnd(v(corridor, sink)))


def run(path):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != SOURCE_SHA256:
        raise ValueError("STEP differs from checked 761dc466 upright geometry")
    s = cq.importers.importStep(str(path)).val().Solids()
    assert len(s) == 50
    # Guard solid-order assumptions and press direction before relying on them.
    def bounds(i):
        return tuple(round(vv, 3) for vv in (s[i].BoundingBox().zmin, s[i].BoundingBox().zmax))
    assert bounds(2) == (25.2, 26.8) and bounds(4) == (32.6, 34.6)
    assert all(bounds(i) == (34.49, 40.71) for i in (17,18,19))
    fixed_top = max(s[i].BoundingBox().zmax for i in BATTERY)
    lowest = min(s[i].BoundingBox().zmin for i in LOWER)
    assert lowest > fixed_top
    return dict(input_step_sha256=digest, solids=len(s),
                lower_parts=list(LOWER), sweep_z_mm=[0, 30],
                lower_vs_current_battery_min_z_separation_mm=rnd(lowest-fixed_top),
                current_battery_max_z_mm=rnd(fixed_top),
                lower_vs_shell={str(i): sweep(s[i], s[0], 30) for i in LOWER},
                straight_vertical_connector_corridors=[section_control(s, i) for i in (17,18,19)],
                production_released=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.step), indent=2, sort_keys=True))
