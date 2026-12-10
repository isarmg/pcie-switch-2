"""Make four load-side PEX88096 power islands in an independent PCB copy."""

import argparse
import json
import math
from pathlib import Path
import shutil

import pcbnew as pcb

from finish_pex_power import add_laser, fine_copper, fine_path
from pex_stage_copper import copper_area
from route_switch_power import BACK, TOP, box_mm, position, switch


HERE = Path(__file__).resolve().parent
PLAN = {
    "/PEX/P0V9": (pcb.In15_Cu, (8.4, -3.95, 44.0, 30.0)),
    "/PEX/P0V9A": (pcb.In17_Cu, (12.8, -3.95, 41.5, 28.4)),
    "/PEX/P1V8": (pcb.In21_Cu, (12.65, -4.0, 40.0, 36.6)),
    "/PEX/P1V8A": (pcb.In23_Cu, (12.65, -4.0, 41.5, 32.0)),
}
DISCRETE_REFS = {"PL5", "PL6", "PL7", "PC17", "PC18", "PC19", "PC20", "PC21", "PC22", "PC23", "PC24",
                 "PC25", "PC26", "PC27", "PC28", "PC29", "PC30", "PC31", "PC32", "PC33", "PC34", "PC35", "PC36"}
RETURN_BOX = (1.0, -4.3, 44.2, 39.15)
GND = "/GND"


def inside(point, box, inset=.24):
    a, b, c, d = box
    x, y = point
    return a+inset < x < c-inset and b+inset < y < d-inset


def load_pads(board):
    result = {name: [] for name in PLAN}
    for foot in board.GetFootprints():
        ref = foot.GetReference()
        if ref != "U9002" and ref not in DISCRETE_REFS:
            continue
        for pad in foot.Pads():
            name = pad.GetNetname()
            if name in PLAN:
                result[name].append((ref, pad))
    return result


def connected_buried(board, terminals):
    board.BuildConnectivity()
    network = board.GetConnectivity()
    result = set()
    for net, pads in terminals.items():
        layer, bounds = PLAN[net]
        for ref, pad in pads:
            for item in network.GetConnectedItems(pad):
                if (isinstance(item, pcb.PCB_VIA) and item.GetNetname() == net and item.IsOnLayer(layer)
                        and inside(position(item), bounds)):
                    result.add((ref, pad.GetNumber()))
                    break
    return result


def check_island_conflicts(board):
    for zone in board.Zones():
        for net, (layer, box) in PLAN.items():
            if zone.IsOnLayer(layer) and zone.GetNetname() != net and switch.overlap(box, box_mm(zone.GetBoundingBox()), .45):
                raise ValueError(f"Local {net} island would overlap existing {zone.GetNetname()} zone")


def add_load_islands(board):
    check_island_conflicts(board)
    paths = load_pads(board)
    reached = connected_buried(board, paths)
    summary = {}
    with fine_copper(board) as copper:
        for net, terminals in paths.items():
            layer, box = PLAN[net]
            a, b, c, d = box
            center = ((a+c)/2, (b+d)/2)
            added, reused, outside, blocked = [], [], [], []
            for ref, pad in sorted(terminals, key=lambda item: (item[0] != "U9002", position(item[1]))):
                endpoint = ref, pad.GetNumber()
                if endpoint in reached:
                    reused.append(endpoint)
                elif not inside(position(pad), box, 0):
                    outside.append(endpoint)
                else:
                    candidates = switch.launch_candidates(copper, {}, pad, center)
                    path = next(((laser, buried) for laser, buried, _ in candidates if inside(buried, box)), None)
                    if path is None:
                        blocked.append(endpoint)
                    else:
                        switch.add_launch(board, copper, pad.GetNet(), pad, *path)
                        added.append(endpoint)
            if terminals:
                copper_area(board, "PEX88096 local " + net.split("/")[-1], terminals[0][1].GetNet(), layer,
                            ((a,b), (c,b), (c,d), (a,d)))
            summary[net] = {"layer": board.GetLayerName(layer), "added": added, "reused": reused,
                            "outside_island": outside, "blocked": blocked}
    return summary


def verify_load_islands(board):
    terminals = load_pads(board)
    board.BuildConnectivity()
    network = board.GetConnectivity()
    result = {}
    for net, group in terminals.items():
        bga = {pad.GetNumber(): pad for ref, pad in group if ref == "U9002"}
        def linked(pad):
            return {item.GetNumber() for item in network.GetConnectedItems(pad) if isinstance(item, pcb.PAD)
                    and item.GetNetname() == net and item.GetParentFootprint().GetReference() == "U9002"}
        largest = max((linked(pad) for pad in bga.values()), key=len, default=set())
        reachable_discretes = [f"{ref}.{pad.GetNumber()}" for ref, pad in group if ref != "U9002"
                               and largest.intersection(linked(pad))]
        result[net] = {"bga_balls": len(bga), "bga_balls_in_largest_island": len(largest),
                       "excluded_balls": sorted(bga.keys() - largest), "attached_discretes": reachable_discretes}
    return result


def return_pads(board):
    return [(foot.GetReference(), pad) for foot in board.GetFootprints()
            if foot.GetReference() == "U9002" or foot.GetReference() in DISCRETE_REFS
            for pad in foot.Pads() if pad.GetNetname() == GND and inside(position(pad), RETURN_BOX, .10)]


def ground_laser(copper, pad, face, layer):
    geometry = switch.pcie.geometry
    point = position(pad)
    code = pad.GetNetCode()
    diameter, hole = switch.pcie.LASER_LAND, switch.pcie.LASER_DRILL
    directions = [(math.cos(i*math.pi/4), math.sin(i*math.pi/4)) for i in range(8)]
    options = [point] + [switch.pcie.offset(point, vector, d) for d in (.24, .37, .51, .70) for vector in directions]
    for at in options:
        if (inside(at, RETURN_BOX)
                and copper.clear_obstacles("holes", code, at, at, hole/2 + .251)
                and all(copper.clear(copper_layer, code, at, at, diameter/2) for copper_layer in (face, layer))
                and geometry.path_clear(copper, face, code, [point, at])):
            return at
    return None


def add_returns(board):
    scope = return_pads(board)
    ground_net = scope[0][1].GetNet()
    board.BuildConnectivity()
    network = board.GetConnectivity()
    reused, added, blocked, ties = [], [], [], []
    for ref, pad in scope:
        face = TOP if pad.IsOnLayer(TOP) else BACK
        if any(isinstance(item, pcb.PCB_VIA) and item.IsOnLayer(switch.pcie.TRANSITION[face])
               and inside(position(item), RETURN_BOX) for item in network.GetConnectedItems(pad)):
            reused.append((ref, pad.GetNumber()))
    found = set(reused)
    with fine_copper(board) as copper:
        for ref, pad in scope:
            endpoint = ref, pad.GetNumber()
            if endpoint in found:
                continue
            face = TOP if pad.IsOnLayer(TOP) else BACK
            pos = ground_laser(copper, pad, face, switch.pcie.TRANSITION[face])
            if pos is None:
                blocked.append(endpoint)
                continue
            add_laser(board, copper, ground_net, pad, pos, face)
            added.append(endpoint)
        drill, land = switch.pcie.DRILL, switch.pcie.DIAMETER
        for x in range(4, 44, 3):
            for y in (-3.1, .3, 5.5, 12.5, 18.5, 25.5, 32.5, 37.1):
                at = x, y
                if (all(copper.clear(layer, ground_net.GetNetCode(), at, at, land/2) for layer in switch.MECHANICAL_CORE)
                        and copper.clear_obstacles("holes", ground_net.GetNetCode(), at, at, drill/2 + .251)):
                    switch.pcie.add_via(board, ground_net, at, pcb.VIATYPE_BURIED,
                                       (pcb.In1_Cu, pcb.In30_Cu), land, drill)
                    copper.trace(switch.MECHANICAL_CORE, ground_net.GetNetCode(), at, at, land/2)
                    copper.trace(["holes"], -1, at, at, drill/2)
                    ties.append(at)
    a, b, c, d = RETURN_BOX
    for layer in (pcb.In1_Cu, pcb.In30_Cu):
        if not any(zone.IsOnLayer(layer) and zone.GetNetname() == GND and
                   inside((a,b), box_mm(zone.GetBoundingBox()), 0) and inside((c,d), box_mm(zone.GetBoundingBox()), 0)
                   for zone in board.Zones()):
            copper_area(board, "PEX local ground", ground_net, layer, ((a,b), (c,b), (c,d), (a,d)))
    return {"added": added, "reused": reused, "blocked": blocked, "plane_stitch_centers": ties}


def verify_returns(board):
    group = return_pads(board)
    board.BuildConnectivity()
    network = board.GetConnectivity()
    identifiers = {(ref, pad.GetNumber()) for ref, pad in group}
    # A front bypass capacitor makes the check include the plane-to-plane stitches.
    source = next((pad for ref, pad in group if ref == "PC23"), group[0][1])
    connected = {(item.GetParentFootprint().GetReference(), item.GetNumber())
                 for item in network.GetConnectedItems(source) if isinstance(item, pcb.PAD) and item.GetNetname() == GND}
    missing = identifiers - connected
    return {"ground_pads": len(identifiers), "ground_pads_in_common_group": len(identifiers & connected),
            "missing_bga_balls": sorted(number for ref, number in missing if ref == "U9002"),
            "missing_discrete_pads": sorted((ref, number) for ref, number in missing if ref != "U9002")}


def close_isolated_w20(board):
    missing = verify_returns(board)["missing_bga_balls"]
    if "W20" not in missing or "V19" in missing:
        return False
    pads = {pad.GetNumber(): pad for ref, pad in return_pads(board) if ref == "U9002"}
    source, target = pads["W20"], pads["V19"]
    with fine_copper(board) as copper:
        route = fine_path(copper, BACK, source.GetNetCode(), [position(source)], [position(target)])
        if route is None:
            return False
        _, _, points = route
        switch.pcie.geometry.add_path(board, copper, source.GetNet(), BACK, points)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--with-returns", action="store_true")
    parser.add_argument("--fill", action="store_true")
    args = parser.parse_args()
    board = pcb.LoadBoard(str(args.board))
    if args.verify:
        result = verify_load_islands(board)
        if args.with_returns:
            result["/GND"] = verify_returns(board)
        args.output.write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
        print(json.dumps(result, indent=2), flush=True)
        return
    if args.board.resolve() == args.output.resolve() or args.output.parent.resolve() == HERE:
        parser.error("Save a separate trial under work")
    result = add_load_islands(board)
    if args.with_returns:
        result["/GND"] = add_returns(board)
    if args.fill:
        board.BuildConnectivity()
        if not pcb.ZONE_FILLER(board).Fill(board.Zones()):
            raise RuntimeError("KiCad could not fill the zones")
        if args.with_returns and close_isolated_w20(board):
            result["/GND"]["surface_stitches"] = [("W20", "V19")]
            board.BuildConnectivity()
            if not pcb.ZONE_FILLER(board).Fill(board.Zones()):
                raise RuntimeError("KiCad could not refill the zones after the local return stitch")
    if not pcb.SaveBoard(str(args.output), board):
        raise RuntimeError(f"Cannot save {args.output}")
    shutil.copy2(args.board.with_suffix(".kicad_pro"), args.output.with_suffix(".kicad_pro"))
    args.output.with_suffix(".fanout.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print({net: {name: len(values) for name, values in entry.items() if name != "layer"}
           for net, entry in result.items()}, flush=True)


if __name__ == "__main__":
    main()
