"""Build and validate compact or legacy PCIe enclosure CAD using the original Mac mini G4 corners."""

import argparse
from pathlib import Path

import cadquery as cq
import numpy as np
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer

from print_models.build import planar_face, verify_wire, wire
from print_models.config import json_write, sha
from print_models.profiles import Segment, boundary

DEPTH, HEIGHT, WALL = 127.0, 50.8, 2.0
PROFILES = {"5x5x2": 127.0, "5x8x2": 203.2}
DEFAULT_PROFILE = "5x5x2"
TOP = HEIGHT - WALL
UPSTREAM = "6132a22afc4c2fc721ca7b3db7d31379c3c15c55"
TOL = 1e-5


def extend(segments, width):
    """Move each original corner as a rigid shape and reconnect only straight segments."""
    dx = (width - DEPTH) / 2
    corners = []
    for i in range(0, len(segments), 3):
        a, b, line = segments[i : i + 3]
        assert a.degree > 1 and b.degree > 1 and line.degree == 1
        shift = (dx if a.points[:, 0].mean() > 0 else -dx, 0)
        corners.append(tuple(Segment(s.degree, s.points + shift, s.knots) for s in (a, b)))
    return tuple(s for i, (a, b) in enumerate(corners)
                 for s in (a, b, Segment.line(b.points[-1], corners[(i + 1) % 4][0].points[0])))


def area_length(segments):
    area, length = np.sum([s.area_length() for s in segments], axis=0)
    return abs(area), length


def export(shape, filename):
    if not shape.isValid():
        raise ValueError(f"Invalid CAD shape: {filename.name}")
    writer = STEPControl_Writer()
    if writer.Transfer(shape.wrapped, STEPControl_AsIs) != IFSelect_RetDone:
        raise ValueError(f"STEP transfer failed: {filename.name}")
    if writer.Write(str(filename)) != IFSelect_RetDone:
        raise ValueError(f"STEP write failed: {filename.name}")
    readback = cq.importers.importStep(str(filename)).val()
    if not readback.isValid():
        raise ValueError(f"Invalid STEP readback: {filename.name}")
    return readback


def bounds(shape, lo, hi, width):
    b = shape.BoundingBox()
    got = [b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax]
    expected = [-width/2, -DEPTH/2, lo, width/2, DEPTH/2, hi]
    if max(abs(a-b) for a,b in zip(got, expected, strict=True)) > TOL:
        raise ValueError(f"Bounds mismatch: {got}")
    return got


def volume(shape, expected):
    properties = GProp_GProps()
    error = BRepGProp.VolumePropertiesGK_s(shape.wrapped, properties, 1e-9, True, True)
    got = properties.Mass()
    if error < 0 or abs(got/expected-1) > TOL:
        raise ValueError(f"Volume mismatch: {got}, expected {expected}")
    return got


def generate(out, profile=DEFAULT_PROFILE):
    width = PROFILES[profile]
    out.mkdir(parents=True, exist_ok=True)
    outer = extend(boundary("mac-mini", "g4")[0], width)
    inner = extend(boundary("mac-mini", "g4", WALL)[0], width)
    outer_area, perimeter = area_length(outer)
    inner_area, _ = area_length(inner)
    area_error = abs(inner_area - (outer_area - WALL*perimeter + np.pi*WALL**2))
    if area_error > .002:
        raise ValueError(f"2 mm offset area mismatch: {area_error}")

    upper = cq.Solid.extrudeLinear(wire(outer, WALL), [], (0, 0, HEIGHT-WALL))
    void = cq.Solid.extrudeLinear(wire(inner, WALL), [], (0, 0, TOP-WALL))
    upper = upper.cut(void, tol=1e-7)
    lower = cq.Solid.extrudeLinear(wire(outer, 0), [], (0, 0, WALL))
    volumes = [(HEIGHT-WALL)*outer_area - (TOP-WALL)*inner_area, WALL*outer_area]
    names = [f"pcie-{profile}-g4-upper.step", f"pcie-{profile}-g4-bottom.step"]
    upper_rb, lower_rb = [export(shape, out/name) for shape,name in zip((upper,lower), names)]
    assert all(len(s.Solids()) == 1 for s in (upper_rb, lower_rb))
    upper_box, lower_box = bounds(upper_rb, WALL, HEIGHT, width), bounds(lower_rb, 0, WALL, width)
    rim = planar_face(upper_rb, WALL)
    ceiling = planar_face(upper_rb, TOP)
    roof = planar_face(upper_rb, HEIGHT)
    assert len(rim.innerWires()) == 1 and not roof.innerWires() and not ceiling.innerWires()
    contours = {}
    for tag, contour, face_wire, z in (
        ("upper_roof", outer, roof.outerWire(), HEIGHT),
        ("upper_rim", outer, rim.outerWire(), WALL),
        ("upper_rim_inner", inner, rim.innerWires()[0], WALL),
        ("upper_ceiling", inner, ceiling.outerWire(), TOP),
        ("lower_top", outer, planar_face(lower_rb, WALL).outerWire(), WALL),
    ):
        print("Verifying", tag, flush=True)
        contours[tag] = verify_wire(contour, face_wire, z, 4)
    combo_name = f"pcie-{profile}-g4-assembly.step"
    combo = export(cq.Compound.makeCompound([upper_rb, lower_rb]), out/combo_name)
    parts = sorted(combo.Solids(), key=lambda s: s.BoundingBox().zmin)
    assert len(parts) == 2
    assert parts[0].intersect(parts[1]).Volume() < 1e-6
    evidence = {
        "upstream_commit": UPSTREAM,
        "profile": profile,
        "external_mm": [width, DEPTH, HEIGHT],
        "nominal_wall_roof_bottom_mm": [WALL]*3,
        "internal_centerline_mm": [width-2*WALL, DEPTH-2*WALL, HEIGHT-2*WALL],
        "upper_bounds_mm": upper_box,
        "bottom_bounds_mm": lower_box,
        "assembly_bounds_mm": bounds(combo, 0, HEIGHT, width),
        "upper_volume_mm3": volume(upper_rb, volumes[0]),
        "bottom_volume_mm3": volume(lower_rb, volumes[1]),
        "offset_area_error_mm2": area_error,
        "contours": contours,
        "sha256": {name: sha(out/name) for name in (*names, combo_name)},
    }
    json_write(out/"validation.json", evidence)
    print(f"Verified STEP readback: {width} x {DEPTH} x {HEIGHT} mm, 2 mm walls, roof and floor")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, default=DEFAULT_PROFILE)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or Path(__file__).parent/f"pcie-shell-{args.profile}"
    generate(output, args.profile)
