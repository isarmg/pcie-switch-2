"""Reduce power drill spans to through-holes and outer microvia/core transitions."""

import argparse
from collections import defaultdict
import math
from pathlib import Path

import pcbnew as p

from repair_via_launches import DrillMap, copper_index, uuid
from build_routed import save, write_report
import route_pcie as pcie
import route_switch as switch


FACES = (p.F_Cu, p.B_Cu)
CORE = (p.In1_Cu, p.In30_Cu)
MIN_CORE_TOOL = .15
MIN_THROUGH_TOOL = .20


def millimeters(value):
    return p.ToMM(value)


def existing_joins(board):
    joins = defaultdict(set)
    for track in board.GetTracks():
        if isinstance(track, p.PCB_VIA) or track.GetLayer() in FACES:
            continue
        for point in (track.GetStart(), track.GetEnd()):
            joins[(track.GetNetCode(), pcie.geometry.xy(point))].add(track.GetLayer())
    return joins


def feasible(copper, code, layers, point, radius):
    return all(copper.clear(layer, code, point, point, radius) for layer in layers)


def replace_through(via, holes, copper, key, at, drill, width):
    layers = (*FACES, *switch.MECHANICAL_CORE)
    if not holes.clear(key, at, drill / 2) or not feasible(copper, via.GetNetCode(), layers, at, width / 2):
        return False
    via.SetViaType(p.VIATYPE_THROUGH)
    via.SetLayerPair(*FACES)
    via.SetDrill(p.FromMM(drill))
    via.SetWidth(p.FromMM(width))
    holes.add(key, at, drill / 2)
    copper.trace([*layers, "through"], via.GetNetCode(), at, at, width / 2)
    return True


def replace_deep_blind(board, via, holes, copper, key, orig, joins):
    geometry = pcie.geometry
    face = next((layer for layer in (via.TopLayer(), via.BottomLayer()) if layer in FACES), None)
    if face is None:
        return False
    entry = pcie.TRANSITION[face]
    net = via.GetNet()
    code = net.GetNetCode()
    original_drill = millimeters(via.GetDrillValue())
    original_width = millimeters(via.GetWidth(face))
    drill = max(MIN_CORE_TOOL, original_drill)
    width = max(original_width, drill + .15)
    route_layers = {*joins, entry}
    trace_radius = .08 if drill >= .20 else .055
    previous_width = geometry.WIDTH
    try:
        geometry.WIDTH = trace_radius * 2
        for length in (.40, .48, .60, .72, .88, 1.04, 1.22, 1.42, 1.68, 1.92, 2.20, 2.60):
            for i in range(32):
                angle = i * math.tau / 32
                at = pcie.offset(orig, (math.cos(angle), math.sin(angle)), length)
                if math.dist(at, orig) < drill / 2 + original_drill / 2 + .251:
                    continue
                if not holes.clear(key, at, drill / 2):
                    continue
                if not feasible(copper, code, switch.MECHANICAL_CORE, at, width / 2):
                    continue
                links = {}
                for layer in route_layers:
                    options = ([orig, at], *pcie.octilinear(orig, at))
                    path = next((points for points in options if geometry.path_clear(copper, layer, code, points)), None)
                    if path is not None:
                        links[layer] = path
                if len(links) != len(route_layers):
                    continue
                via.SetViaType(p.VIATYPE_MICROVIA)
                via.SetLayerPair(*(face, entry) if face == p.F_Cu else (entry, face))
                pcie.add_via(board, net, at, p.VIATYPE_BURIED, CORE, width, drill)
                copper.trace([*switch.MECHANICAL_CORE, "through"], code, at, at, width / 2)
                holes.add("core:" + key, at, drill / 2)
                for layer, path in links.items():
                    geometry.add_path(board, copper, net, layer, path)
                return True
    finally:
        geometry.WIDTH = previous_width
    return False


def extend_buried(via, copper, point):
    if via.GetViaType() != p.VIATYPE_BURIED:
        return False
    width = millimeters(via.GetWidth(via.TopLayer()))
    if not feasible(copper, via.GetNetCode(), switch.MECHANICAL_CORE, point, width / 2):
        return False
    via.SetLayerPair(*CORE)
    copper.trace([*switch.MECHANICAL_CORE, "through"], via.GetNetCode(), point, point, width / 2)
    return True


def apply(board):
    copper = copper_index(board)
    vias = {uuid(item): item for item in board.GetTracks() if isinstance(item, p.PCB_VIA)}
    holes = DrillMap(board, vias)
    joins = existing_joins(board)
    report = {"converted_through": [], "converted_staggered": [], "extended_core": [], "unresolved": []}
    for key, via in vias.items():
        layers = via.TopLayer(), via.BottomLayer()
        same_core = via.GetViaType() == p.VIATYPE_BURIED and layers == CORE
        if same_core or via.GetViaType() in (p.VIATYPE_MICROVIA, p.VIATYPE_THROUGH):
            continue
        point = pcie.geometry.xy(via.GetPosition())
        drill = max(MIN_THROUGH_TOOL, millimeters(via.GetDrillValue()))
        width = max(drill + .15, millimeters(via.GetWidth(layers[0])))
        record = {"at_mm": point, "net": via.GetNetname(), "original_span": [board.GetLayerName(i) for i in layers]}
        if extend_buried(via, copper, point):
            report["extended_core"].append(record)
        elif replace_through(via, holes, copper, key, point, drill, width):
            report["converted_through"].append(record)
        elif replace_deep_blind(board, via, holes, copper, key, point, joins[(via.GetNetCode(), point)]):
            report["converted_staggered"].append(record)
        else:
            report["unresolved"].append(record)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    if args.board.resolve() == args.candidate.resolve():
        parser.error("Use a separate candidate pending DRC and power checks")
    board = p.LoadBoard(str(args.board.resolve()))
    report = apply(board)
    if board.Zones():
        p.ZONE_FILLER(board).Fill(board.Zones())
    save(board, args.candidate.resolve())
    write_report(args.candidate.with_suffix(".drills.json"), report)
    print({name: len(rows) for name, rows in report.items()}, flush=True)
