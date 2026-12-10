"""Complete local PEX88096 regulator controls on the checked 100×46 trial."""

import argparse
from contextlib import contextmanager
import json
import math
from pathlib import Path
import shutil

import pcbnew as pcb

import route_switch_power as power


switch = power.switch
pcie = switch.pcie
geom = pcie.geometry
HERE = Path(__file__).resolve().parent
SOURCE = HERE / "work/PEX_Reference_Power_Footprints.kicad_pcb"
TOP, BACK = pcb.F_Cu, pcb.B_Cu
CONTROL_LINKS = (
    (('PU1', '8'), ('PC13', '1')), (('PU1', '8'), ('PR9', '1')),
    (('PR9', '2'), ('PC15', '1')), (('PU1', '7'), ('PR17', '1')),
    (('PU1', '7'), ('PR18', '1')), (('PU1', '1'), ('PR1', '2')),
    (('PU1', '14'), ('PR10', '1')), (('PR10', '1'), ('PR13', '2')),
)


def insert_missing(board, parts, source):
    original = pcb.LoadBoard(str(source))
    reference = {f.GetReference(): f for f in original.GetFootprints()}
    outline = power.box_mm(board.GetBoardEdgesBoundingBox())
    reserved = {face: {ref: power.bounds(part) for ref, part in parts.items() if part.GetLayer() == face}
                for face in (TOP, BACK)}
    tracks = power.track_obstacles(board, reserved)
    nets = {pad.GetNetname(): pad.GetNet() for part in parts.values()
            for pad in part.Pads() if pad.GetNetCode() > 0}
    changes = {}
    for ref, side, at in (("PC8", BACK, (67.5, 37.0)), ("PR9", TOP, (83.4, 3.3))):
        if ref in parts:
            raise ValueError(f"{ref} already present in baseline")
        foot = power.find_footprint(reference[ref], side, at, 1.0, ("1", None), outline,
                                    reserved[side], tracks[side])
        if foot is None:
            raise ValueError(f"No clear site for {ref} near {at}")
        mapping = power.normalized_source_nets(reference[ref])
        foot.SetValue(power.PART_VALUES[ref])
        foot.Reference().SetVisible(False)
        foot.Value().SetVisible(False)
        board.Add(foot)
        for pad in foot.Pads():
            signal = mapping[pad.GetNumber()]
            pad.SetNet(nets["/GND" if signal == "GND" else "/PEX/" + signal])
        parts[ref] = foot
        reserved[side][ref] = power.bounds(foot)
        changes[ref] = {"at_mm": power.position(foot), "orientation_deg": foot.GetOrientationDegrees(),
                        "side": board.GetLayerName(side), "value": foot.GetValue()}
    return changes


def outline_boxes(pad):
    """Cover the real custom pad with hulls between consecutive vertex heights."""
    shape = pcb.SHAPE_POLY_SET()
    pad.TransformShapeToPolygon(shape, TOP, 0, pcb.FromMM(.001), pcb.ERROR_OUTSIDE)
    for index in range(shape.OutlineCount()):
        chain = shape.Outline(index)
        points = [geom.xy(chain.CPoint(i)) for i in range(chain.PointCount())]
        levels = sorted({y for _, y in points})
        edges = list(zip(points, points[1:] + points[:1]))
        for low, high in zip(levels, levels[1:]):
            middle = (low + high) / 2
            crossings = []
            for (x1, y1), (x2, y2) in edges:
                if not min(y1, y2) < middle < max(y1, y2):
                    continue
                slope = (x2 - x1) / (y2 - y1)
                crossings.append((x1 + (middle-y1)*slope, x1 + (low-y1)*slope, x1 + (high-y1)*slope))
            crossings.sort()
            for left, right in zip(crossings[::2], crossings[1::2]):
                yield (min(left[1:]), low, max(right[1:]), high)


@contextmanager
def fine_copper(board):
    params = {"ROUTING_LAYERS": (TOP, BACK, *switch.MECHANICAL_CORE), "WIDTH": .1,
              "CLEARANCE": .085, "HOLE_CLEARANCE": .251, "GRID": .125}
    previous = {name: getattr(geom, name) for name in params}
    try:
        for name, value in params.items():
            setattr(geom, name, value)
        indexed = {(f.GetReference(), i): [pad] for f in board.GetFootprints() for i, pad in enumerate(f.Pads())}
        thermal = next((key for key, (pad,) in indexed.items() if key[0] == "PU1" and pad.GetNumber() == "15"), None)
        pad = indexed.pop(thermal)[0] if thermal is not None else None
        copper = switch.make_copper_index(board, indexed)
        if pad is not None:
            for shape in outline_boxes(pad):
                copper.insert((TOP, "through"), shape, pad.GetNetCode(), None)
        yield copper
    finally:
        for name, value in previous.items():
            setattr(geom, name, value)


def fine_path(copper, layer, code, raw_starts, raw_ends):
    # Use the router's same grid-anchor search and hand over exact attach coordinates.
    origins, origins_raw = switch.grid_anchors(copper, layer, code, [(p, p, False) for p in raw_starts])
    targets, targets_raw = switch.grid_anchors(copper, layer, code, [(p, p, False) for p in raw_ends])
    if not origins or not targets:
        return None
    found = geom.grid_route(copper, layer, code, origins, targets)
    if found:
        a = origins_raw[found[0]][0]
        b = targets_raw[found[-1]][0]
        points = [a, *map(geom.precise, found), b]
        return a, b, geom.simplified(copper, layer, code, points)
    return None


def laser_sites(copper, pad, face, exit_layer):
    point = power.position(pad)
    code = pad.GetNetCode()
    offsets = [(0, 0)] + [(d * math.cos(a * math.pi / 4), d * math.sin(a * math.pi / 4))
                          for d in (.18, .28, .4, .55, .72, .9) for a in range(8)]
    sites = []
    for dx, dy in offsets:
        at = round(point[0]+dx, 6), round(point[1]+dy, 6)
        rad = pcie.LASER_LAND / 2
        if (geom.path_clear(copper, face, code, [point, at])
                and all(copper.clear(layer, code, at, at, rad) for layer in (face, exit_layer))
                and copper.clear_obstacles("holes", code, at, at, pcie.LASER_DRILL/2 + .251)):
            sites.append(at)
    return sites


def add_laser(board, copper, net, pad, at, face):
    exit_layer = pcie.TRANSITION[face]
    layers = (face, exit_layer) if face == TOP else (exit_layer, face)
    pcie.add_via(board, net, at, pcb.VIATYPE_MICROVIA, layers, pcie.LASER_LAND, pcie.LASER_DRILL)
    copper.trace(layers, net.GetNetCode(), at, at, pcie.LASER_LAND / 2)
    copper.trace(["holes"], -1, at, at, pcie.LASER_DRILL / 2)
    geom.add_path(board, copper, net, face, [power.position(pad), at])


def route_local(board, copper, first, second, laser_pads):
    net = first.GetNet()
    code = net.GetNetCode()
    if code <= 0 or code != second.GetNetCode():
        raise ValueError(f"Controller endpoints differ on {first.GetNetname()}, {second.GetNetname()}")
    a, b = map(power.position, (first, second))
    for face in (TOP, BACK):
        if not all(pad.IsOnLayer(face) for pad in (first, second)):
            continue
        for points in pcie.geometry_options(a, b):
            if geom.path_clear(copper, face, code, points):
                geom.add_path(board, copper, net, face, points)
                return face, geom.length(points)
        result = fine_path(copper, face, code, [a], [b])
        if result:
            _, _, points = result
            geom.add_path(board, copper, net, face, points)
            return face, geom.length(points)
        exit_layer = pcie.TRANSITION[face]
        keys = [pcie.endpoint(pad) for pad in (first, second)]
        sites = [[laser_pads[key]] if key in laser_pads else laser_sites(copper, pad, face, exit_layer)
                 for key, pad in zip(keys, (first, second))]
        result = fine_path(copper, exit_layer, code, *sites) if all(sites) else None
        if result:
            aa, bb, points = result
            if math.dist(aa, bb) >= pcie.LASER_DRILL + .251:
                for key, pad, at in zip(keys, (first, second), (aa, bb)):
                    if key not in laser_pads:
                        add_laser(board, copper, net, pad, at, face)
                        laser_pads[key] = at
                geom.add_path(board, copper, net, exit_layer, points)
                return exit_layer, math.dist(a, aa) + geom.length(points) + math.dist(b, bb)
    return None


def complete_controls(board, parts, reserve_switch=False):
    terminals = {ref: switch.pads(part) for ref, part in parts.items()}
    routed, failed = [], []
    with fine_copper(board) as copper:
        if reserve_switch:
            for bounds in ((87.72, -3.48, 89.20, -2.28), (88.92, -2.52, 90.08, -.48),
                           (89.80, -.67, 91.82, 2.9), (89.60, 1.35, 91.8, 3.16)):
                copper.insert((pcb.In1_Cu,), bounds, -1, None)
        laser_pads, buried_pads = {}, {}
        for first, second in CONTROL_LINKS:
            a, b = terminals[first[0]][first[1]], terminals[second[0]][second[1]]
            entry = {"from": ".".join(first), "to": ".".join(second), "net": a.GetNetname()}
            result = route_local(board, copper, a, b, laser_pads)
            if result:
                layer, length = result
                routed.append({**entry, "layer": board.GetLayerName(layer), "length_mm": round(length, 4)})
            else:
                fallback = switch.connect(board, copper, buried_pads, a, b, (pcb.In28_Cu, pcb.In26_Cu))
                if fallback:
                    routed.append({**entry, **fallback})
                else:
                    failed.append({**entry, "reason": "no clearance-checked path found"})
    return routed, failed


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("baseline", type=Path)
    args.add_argument("candidate", type=Path)
    args.add_argument("--reference", type=Path, default=SOURCE)
    args.add_argument("--reserve-layer2-switch", action="store_true")
    options = args.parse_args()
    if options.baseline.resolve() == options.candidate.resolve() or options.candidate.parent.resolve() == HERE:
        args.error("Save a separate trial under work")
    board = pcb.LoadBoard(str(options.baseline))
    parts = {f.GetReference(): f for f in board.GetFootprints()}
    placed = insert_missing(board, parts, options.reference)
    routed, missing = complete_controls(board, parts, options.reserve_layer2_switch)
    if not pcb.SaveBoard(str(options.candidate), board):
        raise RuntimeError(f"Cannot save {options.candidate}")
    previous = json.loads(options.baseline.with_suffix(".power.json").read_text(encoding="utf-8-sig"))
    report = {"added_parts": placed, "power_reference_parts": len([ref for ref in power.PART_VALUES if ref in parts]),
              "copper": previous["copper"] + routed, "new_control_links": len(routed), "pending": missing,
              "verified_power_distribution": False}
    report["native_connectivity"] = switch.verify(pcb.LoadBoard(str(options.candidate)), report)
    options.candidate.with_suffix(".power.json").write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n",
                                                           encoding="utf-8")
    shutil.copy2(options.baseline.with_suffix(".kicad_pro"), options.candidate.with_suffix(".kicad_pro"))
    print(json.dumps({key: value for key, value in report.items() if key != "copper"},
                     indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
