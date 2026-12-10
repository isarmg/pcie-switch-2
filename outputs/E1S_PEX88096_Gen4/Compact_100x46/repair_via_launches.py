"""Repair overlapping and closely spaced laser launches without moving their core routes."""

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path

import pcbnew as pcb

from resize_compact import OUT
from build_routed import save, write_report
import route_pcie as pcie
import route_switch as switch


HOLE_GAP = .251
WIDTH = .10


def uuid(item):
    return str(item.m_Uuid.AsString())


class DrillMap:
    """Conservative XY clearance against drills, allowing one launch to be relocated."""

    def __init__(self, board, vias):
        self.cells = defaultdict(dict)
        self.holes = {}
        for key, via in vias.items():
            self.add(key, pcie.geometry.xy(via.GetPosition()), pcb.ToMM(via.GetDrillValue()) / 2)
        for foot in board.GetFootprints():
            for pad in foot.Pads():
                drill = pad.GetDrillSize()
                if drill.x and drill.y:
                    self.add(uuid(pad), pcie.geometry.xy(pad.GetPosition()), pcb.ToMM(max(drill.x, drill.y)) / 2)

    @staticmethod
    def cell(point):
        return tuple(math.floor(n) for n in point)

    def add(self, key, point, radius):
        if key in self.holes:
            old, _ = self.holes[key]
            self.cells[self.cell(old)].pop(key)
        value = (point, radius)
        self.holes[key] = value
        self.cells[self.cell(point)][key] = value

    def clear(self, key, point, radius):
        left, top = self.cell(point)
        for x in range(left - 2, left + 3):
            for y in range(top - 2, top + 3):
                for other, (center, drill_radius) in self.cells.get((x, y), {}).items():
                    if other != key and math.dist(point, center) < radius + drill_radius + HOLE_GAP:
                        return False
        return True


def copper_index(board):
    geometry = pcie.geometry
    geometry.ROUTING_LAYERS = (pcb.F_Cu, pcb.B_Cu, *switch.MECHANICAL_CORE)
    geometry.CLEARANCE = .082
    geometry.WIDTH = WIDTH
    geometry.HOLE_CLEARANCE = .105
    indexed = {(f.GetReference(), index): [pad] for f in board.GetFootprints() for index, pad in enumerate(f.Pads())}
    return switch.make_copper_index(board, indexed)


def move_laser(board, via, key, holes, copper):
    g = pcie.geometry
    origin = g.xy(via.GetPosition())
    outer, inner = (via.TopLayer(), via.BottomLayer())
    if inner == pcb.B_Cu:
        outer, inner = inner, outer
    if outer not in (pcb.F_Cu, pcb.B_Cu):
        return None
    net = via.GetNet()
    code = net.GetNetCode()
    drill = pcb.ToMM(via.GetDrillValue()) / 2
    radius = pcb.ToMM(via.GetWidth(outer)) / 2
    for length in (.18, .25, .31, .382, .45, .53, .64, .76, .90, 1.06):
        for octant in range(32):
            angle = octant * math.tau / 32
            point = pcie.offset(origin, (math.cos(angle), math.sin(angle)), length)
            if not holes.clear(key, point, drill):
                continue
            if not all(copper.clear(layer, code, point, point, radius)
                       and copper.clear(layer, code, origin, point, WIDTH / 2) for layer in (outer, inner)):
                continue
            via.SetPosition(g.vector(point))
            holes.add(key, point, drill)
            copper.trace([outer, inner], code, point, point, radius)
            for layer in (outer, inner):
                g.add_path(board, copper, net, layer, [origin, point])
            return {"old_mm": origin, "new_mm": point, "net": via.GetNetname()}
    return None


def move_buried(board, laser, via, key, holes, copper):
    """Keep a laser in a dense BGA land and relocate the underlying core drill."""
    g = pcie.geometry
    origin = g.xy(via.GetPosition())
    net = via.GetNet()
    code = net.GetNetCode()
    linked = {item.GetLayer() for item in board.GetTracks()
              if not isinstance(item, pcb.PCB_VIA) and item.GetNetCode() == code
              and any(math.dist(origin, g.xy(point)) <= .000003 for point in (item.GetStart(), item.GetEnd()))}
    if not linked:
        return None
    capture = laser.BottomLayer() if laser.TopLayer() == pcb.F_Cu else laser.TopLayer()
    linked.add(capture)
    drill = pcb.ToMM(via.GetDrillValue()) / 2
    radius = pcb.ToMM(via.GetWidth(via.TopLayer())) / 2
    span = switch.MECHANICAL_CORE
    for length in (.382, .45, .53, .64, .76, .9, 1.06, 1.24, 1.44, 1.68, 1.92, 2.24):
        for octant in range(32):
            angle = octant * math.tau / 32
            point = pcie.offset(origin, (math.cos(angle), math.sin(angle)), length)
            if not holes.clear(key, point, drill):
                continue
            if not all(copper.clear(layer, code, point, point, radius) for layer in span):
                continue
            if not all(copper.clear(layer, code, origin, point, WIDTH / 2) for layer in linked):
                continue
            via.SetPosition(g.vector(point))
            holes.add(key, point, drill)
            copper.trace([*span, "through"], code, point, point, radius)
            for layer in linked:
                g.add_path(board, copper, net, layer, [origin, point])
            return {"old_mm": origin, "new_mm": point, "net": via.GetNetname(), "moved_core": True}
    return None


def apply(board, drc):
    vias = {uuid(item): item for item in board.GetTracks() if isinstance(item, pcb.PCB_VIA)}
    holes = DrillMap(board, vias)
    same_center = defaultdict(list)
    for key, (point, _) in holes.holes.items():
        same_center[point].append(key)
    target = {}
    # The CLI limits how many markers it emits for each test. Scan the native
    # board itself to include every coincident microvia and drill pair.
    for group in same_center.values():
        if len(group) > 1:
            for key in group:
                if key in vias and vias[key].GetViaType() == pcb.VIATYPE_MICROVIA:
                    target[key] = False
    for violation in drc["violations"]:
        if violation["type"] not in {"holes_co_located", "hole_to_hole"}:
            continue
        lasers = [item["uuid"] for item in violation["items"] if item["uuid"] in vias and
                  vias[item["uuid"]].GetViaType() == pcb.VIATYPE_MICROVIA]
        for key in lasers:
            target[key] = target.get(key, False) or violation["type"] == "hole_to_hole"
    copper = copper_index(board)
    changed, blocked = {}, {}
    for key in sorted(target, key=lambda key: not target[key]):
        via = vias[key]
        result = move_laser(board, via, key, holes, copper)
        if result is None:
            origin = pcie.geometry.xy(via.GetPosition())
            for other in same_center.get(origin, ()):
                buried = vias.get(other)
                if (buried is not None and buried.GetViaType() == pcb.VIATYPE_BURIED
                        and buried.GetNetCode() == via.GetNetCode()):
                    result = move_buried(board, via, buried, other, holes, copper)
                    if result is not None:
                        break
        if result:
            changed[key] = result
        else:
            blocked[key] = {"net": via.GetNetname(), "position_mm": pcie.geometry.xy(via.GetPosition())}
    return {"laser_launches_moved": changed, "launches_requiring_escape_redesign": blocked}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("native_drc", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    candidate = args.candidate.resolve()
    if args.board.resolve() == candidate or candidate.parent == OUT:
        parser.error("Use a separate candidate under work for DRC verification")
    board = pcb.LoadBoard(str(args.board.resolve()))
    report = apply(board, json.loads(args.native_drc.read_text(encoding="utf-8-sig")))
    if board.Zones():
        pcb.ZONE_FILLER(board).Fill(board.Zones())
    save(board, candidate)
    write_report(candidate.with_suffix(".vias.json"), report)
    print("Repaired launch positions:", len(report["laser_launches_moved"]), flush=True)
