"""Add the recovered physical Lunar Lake SPI boot circuit to a separate board copy."""

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
from runpy import run_path
import shutil
import sys

import pcbnew as pcb


HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "Compact_100x40"
sys.path.insert(0, str(BASE))
from audit_pcie import Connectivity, node
import route_host as host
from route_host_hs import escape
import route_pcie as pcie


BACK = pcb.B_Cu
STOCK = Path("C:/Program Files/KiCad/10.0/share/kicad/footprints")
SOURCE = HERE.parent / "UX5406SA_Host" / "generate_ux5406sa_host.py"
BOOT_SUPPORT = (
    "U2802", "U2801", "Q2803", "Q2802",
    "SL2819", "SL2835", "SL2820",
    "R2831", "R2832", "R2833", "R2834", "R2821", "R2822",
    "R2811", "R2812", "R2814", "R2815", "R2817", "R2818",
    "R2803", "R2804", "R2840", "R2841", "R2842", "R2843",
    "C2801", "C2830", "C2840",
)
SPECIAL = {
    "U2802": ("Package_SON", "WSON-8-1EP_8x6mm_P1.27mm_EP3.4x4.3mm", "W25Q256JWEIN", (70, .1)),
    "U2801": ("Package_DFN_QFN", "UQFN-16_1.8x2.6mm_P0.4mm", "TMUX1574RSVR", (58, 4.3)),
    "Q2803": ("Package_TO_SOT_SMD", "SOT-563", "EM6K1GT2R / verify part marking", (63, 4.2)),
    "Q2802": ("Package_TO_SOT_SMD", "SOT-563", "Dual NMOS / source MPN unresolved", (63, 2.1)),
}
ANCHORS = (
    (44, 4.5), (49, 4), (52, 4), (57, 3), (63, 5), (68, 4.4), (74, 1.5),
)
FIXED_BLOCKS = ("SPI0_FLASH_", "PCH_SPI0_", "SPI_", "EC_S", "PM_RSMRST", "N590")
RAILS = {"GND", "+3VA", "+1.8VA_EC", "+5VSUS"}


def box(item):
    return host.bounding_box(item)


def place(footprint, blocks, traces, prefer):
    bounds = box(footprint)
    points = [(x / 4, y / 4) for y in range(-21, 155) for x in range(177, 397)
              if y <= 23 or x >= 294]
    for x, y in sorted(points, key=lambda p: math.dist(prefer, p)):
        left, top, right, bottom = (x + bounds[0], y + bounds[1], x + bounds[2], y + bounds[3])
        if left < 43.0 or right > 99.3 or top < -5.35 or bottom > 39.35:
            continue
        if any(left - .18 < r and right + .18 > l and top - .18 < b and bottom + .18 > t
               for l, t, r, b in blocks):
            continue
        if any(host.router.touches_box(start, finish, (left - margin, top - margin,
                                                        right + margin, bottom + margin))
               for start, finish, margin in traces):
            continue
        footprint.SetPosition(host.router.vector((x, y)))
        blocks.append((left, top, right, bottom))
        return (x, y)
    return None


def overlap_barriers(board):
    boxes = [box(footprint) for footprint in board.GetFootprints() if footprint.GetLayer() == BACK]
    boxes.extend(box(item) for item in board.GetDrawings() if item.GetLayer() == pcb.B_SilkS)
    trace_shapes = []
    for item in board.GetTracks():
        if not item.IsOnLayer(BACK):
            continue
        if isinstance(item, pcb.PCB_VIA):
            a = b = host.router.xy(item.GetPosition())
            width = item.GetWidth(BACK)
        else:
            a, b = map(host.router.xy, (item.GetStart(), item.GetEnd()))
            width = item.GetWidth()
        trace_shapes.append((a, b, pcb.ToMM(width) / 2 + .16))
    return boxes, trace_shapes


def spec(reference, source_part, index):
    if reference in SPECIAL:
        return SPECIAL[reference]
    if reference.startswith("SL"):
        return ("Jumper", "SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
                f"{reference} / assembly strap TBD", (60.5, 4.6))
    lib, item = host.exact_part(reference, source_part)
    return lib, item, host.value(reference, source_part), ANCHORS[index % len(ANCHORS)]


def add_parts(board, gen):
    extractor = run_path(str(SOURCE))["read_boardview"]
    raw_pads, signals, partnames = extractor(gen)
    blocks, traces = overlap_barriers(board)
    name_table = {net.GetNetname(): net for net in board.GetNetsByNetcode().values()}
    references = {f.GetReference(): f for f in board.GetFootprints()}
    result, blocked = {}, {}
    members = defaultdict(list)
    allowed = {name for ref in BOOT_SUPPORT for name in signals[ref].values()}
    for pad in references["U9001"].Pads():
        original = signals["U0301"][pad.GetNumber()]
        if original in allowed - RAILS and pad.GetNetname() == host.net_name(original):
            members[original].append(pad)
    for index, ref in enumerate(BOOT_SUPPORT, 1):
        lib, item, value, point = spec(ref, partnames.get(ref, ""), index)
        new_ref = f"{'JP' if ref.startswith('SL') else ref[0]}{7350 + index}"
        if new_ref in references:
            raise ValueError(f"Board already contains boot increment ref {new_ref}")
        part = pcb.FootprintLoad(str(STOCK / (lib + ".pretty")), item)
        if part is None:
            raise ValueError(f"{lib}:{item} is unavailable")
        board.Add(part)
        part.Flip(host.router.vector((0, 0)), pcb.FLIP_DIRECTION_LEFT_RIGHT)
        part.SetPosition(host.router.vector((0, 0)))
        part.SetReference(new_ref)
        part.SetValue(value)
        part.SetFPID(pcb.LIB_ID(lib, item))
        part.Reference().SetVisible(False)
        part.Value().SetVisible(False)
        if ref in {"Q2802", "Q2803"}:
            part.SetDNP(True)
        native = {pad.GetNumber(): pad for pad in part.Pads() if pad.GetNumber()}
        if set(native) != set(raw_pads[ref]) or set(native) != set(signals[ref]):
            raise ValueError(f"Package terminal mismatch on {ref}")
        position = place(part, blocks, traces, point)
        if position is None:
            blocked[ref] = "No courtyard and copper-clear position on B.Cu"
            board.DeleteNative(part)
            continue
        for ball, signal in signals[ref].items():
            label = host.net_name(signal)
            if label not in name_table:
                net = pcb.NETINFO_ITEM(board, label)
                board.Add(net)
                name_table[label] = net
            native[ball].SetNet(name_table[label])
            members[signal].append(native[ball])
        result[ref] = {"ref": new_ref, "center_mm": position, "part": value,
                       "assembly_open": ref.startswith("SL"), "dnp": part.IsDNP(),
                       "pin_nets": signals[ref]}
    return result, blocked, members


def host_graph(board):
    graphs = defaultdict(Connectivity)
    layers = (pcb.F_Cu, *[getattr(pcb, f"In{i}_Cu") for i in range(1, 31)], BACK)
    for track in board.GetTracks():
        graph = graphs[track.GetNetCode()]
        if isinstance(track, pcb.PCB_VIA):
            matching = [node(layer, track.GetPosition()) for layer in layers if track.IsOnLayer(layer)]
            for sub in matching[1:]:
                graph.join(matching[0], sub)
        else:
            graph.join(node(track.GetLayer(), track.GetStart()), node(track.GetLayer(), track.GetEnd()))
    return graphs


def hdi(board, copper, a, b, escapes, *, allow_dogbone):
    initial = {host.route_item_id(item) for item in board.GetTracks()}
    left, right = pcie.endpoint(a), pcie.endpoint(b)
    def fanout(first, second):
        if allow_dogbone:
            return escape(board, copper, first, second)
        return host.staggered_launch(pcie, board, copper, first, second)

    start_len = escapes.get(left) or fanout(a, b)
    end_len = escapes.get(right) or fanout(b, a)
    if start_len and end_len:
        start, stop = start_len[0], end_len[0]
        for layer in (pcb.In28_Cu, pcb.In26_Cu, pcb.In24_Cu, pcb.In22_Cu, pcb.In20_Cu, pcb.In18_Cu):
            trace = next((points for points in pcie.geometry_options(start, stop)
                          if host.router.path_clear(copper, layer, a.GetNetCode(), points)), None)
            if not trace:
                trace = pcie.single_grid(copper, layer, a.GetNet(), start, stop)
            if trace:
                host.router.add_path(board, copper, a.GetNet(), layer, trace)
                escapes[left], escapes[right] = start_len, end_len
                return board.GetLayerName(layer)
    for item in list(board.GetTracks()):
        if host.route_item_id(item) not in initial:
            board.DeleteNative(item)
    return None


def launch_inventory(board, groups):
    core = defaultdict(set)
    necks = defaultdict(set)
    for track in board.GetTracks():
        if isinstance(track, pcb.PCB_VIA):
            if track.GetViaType() == pcb.VIATYPE_BURIED:
                core[track.GetNetCode()].add(host.router.xy(track.GetPosition()))
            continue
        if track.GetLayer() == pcb.In30_Cu:
            start, stop = map(host.router.xy, (track.GetStart(), track.GetEnd()))
            necks[(track.GetNetCode(), start)].add(stop)
            necks[(track.GetNetCode(), stop)].add(start)
    launches = {}
    for pads in groups.values():
        for pad in pads:
            code, start = pad.GetNetCode(), host.router.xy(pad.GetPosition())
            previous = core[code] & necks[(code, start)]
            if previous:
                stop = min(previous, key=lambda point: math.dist(start, point))
                launches[pcie.endpoint(pad)] = (stop, math.dist(start, stop))
    return launches


def route_same_transition(board, a, b):
    """Connect one short boot net on the shared laser transition layer."""
    with host.back_settings(.084, .105):
        copper = pcie.configure_geometry(board)
        code = a.GetNetCode()
        start, stop = (host.router.xy(pad.GetPosition()) for pad in (a, b))
        for point in (start, stop):
            if not copper.clear_obstacles("holes", code, point, point, .305):
                return False
            if not all(copper.clear(layer, code, point, point, pcie.LASER_LAND / 2)
                       for layer in (BACK, pcb.In30_Cu)):
                return False
        trail = next((line for line in pcie.geometry_options(start, stop)
                      if host.router.path_clear(copper, pcb.In30_Cu, code, line)), None)
        if trail is None:
            for grid in (.3, .22, .18):
                host.router.GRID = grid
                trail = pcie.single_grid(copper, pcb.In30_Cu, a.GetNet(), start, stop)
                if trail:
                    break
        if not trail:
            return False
        for point in (start, stop):
            pcie.add_via(board, a.GetNet(), point, pcb.VIATYPE_MICROVIA,
                         (pcb.In30_Cu, BACK), pcie.LASER_LAND, pcie.LASER_DRILL)
        host.router.add_path(board, copper, a.GetNet(), pcb.In30_Cu, trail)
        return True


def routing(board, groups, *, allow_dogbone=False):
    routed = []
    outside = []
    graph = host_graph(board)
    escapes = launch_inventory(board, groups)
    with host.back_settings(.084, .105):
        copper = pcie.configure_geometry(board)
        for signal, pads in sorted(groups.items()):
            if signal not in RAILS and not signal.startswith(FIXED_BLOCKS):
                continue
            if len(pads) < 2:
                outside.append({"signal": signal, "pins": [pcie.endpoint(p) for p in pads]})
                continue
            pairs = [(a, b) for i, a in enumerate(pads) for b in pads[i + 1:]]
            pairs.sort(key=lambda x: math.dist(*(host.router.xy(pin.GetPosition()) for pin in x)))
            for a, b in pairs:
                connected = graph[a.GetNetCode()]
                l, r = (node(BACK, pin.GetPosition()) for pin in (a, b))
                if connected.find(l) == connected.find(r):
                    continue
                start, end = (host.router.xy(pin.GetPosition()) for pin in (a, b))
                route = next((path for path in pcie.geometry_options(start, end)
                              if host.clear_trace(copper, a.GetNetCode(), path)), None)
                if route:
                    host.router.add_path(board, copper, a.GetNet(), BACK, route)
                    layer = "B.Cu"
                else:
                    layer = hdi(board, copper, a, b, escapes, allow_dogbone=allow_dogbone)
                if layer:
                    connected.join(l, r)
                    routed.append({"signal": signal, "from": pcie.endpoint(a),
                                   "to": pcie.endpoint(b), "layer": layer})
                else:
                    copper = pcie.configure_geometry(board)
    return routed, outside


def remove_affected_fill(board):
    used_layers = (BACK, *pcie.CORE)
    affect_fill = [zone for zone in board.Zones()
                   if zone.IsFilled() and any(zone.IsOnLayer(layer) for layer in used_layers)]
    for zone in affect_fill:
        zone.UnFill()
    return len(affect_fill)


def refill(board, count):
    if count:
        board.BuildConnectivity()
        pcb.ZONE_FILLER(board).Fill(board.Zones())


def add_boot(board, gencad):
    if any(foot.GetReference() == "U7351" for foot in board.GetFootprints()):
        raise ValueError("Boot parts are already on this board; use the saved manifest to resume")
    count = remove_affected_fill(board)
    placed, blocked, groups = add_parts(board, gencad)
    print(f"Boot part placement: {len(placed)} with clearance, {len(blocked)} open", flush=True)
    routed, outside = routing(board, groups)
    refill(board, count)
    return {"placed": placed, "blocked_placement": blocked, "new_connections": routed,
            "refilled_existing_zones": count,
            "one_endpoint_nets": outside,
            "required_groups": {signal: [pcie.endpoint(pad) for pad in pads] for signal, pads in groups.items()},
            "w25q256jwein_programmed": False, "platform_power_or_ec_implemented": False}


def finish_boot(board, report):
    count = remove_affected_fill(board)
    lookup = {f.GetReference(): host.pad_set(f) for f in board.GetFootprints()}
    groups = {net: [lookup[ref][ball] for ref, ball in pins]
              for net, pins in report["required_groups"].items()}
    routed, _ = routing(board, groups, allow_dogbone=True)
    si = groups["PCH_SPI0_SI"]
    if len(si) == 2:
        a, b = si
        graph = host_graph(board)[a.GetNetCode()]
        if graph.find(node(BACK, a.GetPosition())) != graph.find(node(BACK, b.GetPosition())):
            if route_same_transition(board, a, b):
                routed.append({"signal": "PCH_SPI0_SI", "from": pcie.endpoint(a),
                               "to": pcie.endpoint(b), "layer": "In30.Cu"})
    refill(board, count)
    return {**report, "new_connections": [*report["new_connections"], *routed],
            "off_pad_retry_connections": len(routed), "refilled_existing_zones": count}


def verify(board, report):
    lookup = {f.GetReference(): host.pad_set(f) for f in board.GetFootprints()}
    graph = host_graph(board)

    def root(pin):
        ref, ball = pin
        pad = lookup[ref][ball]
        return graph[pad.GetNetCode()].find(node(BACK, pad.GetPosition()))

    for row in report["new_connections"]:
        if root(row["from"]) != root(row["to"]):
            raise ValueError(f"Boot continuity regressed in saved PCB: {row}")
    groups = report["required_groups"]
    return {label: len({root(pin) for pin in pins}) for label, pins in groups.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("gencad", type=Path, nargs="?")
    parser.add_argument("--resume", type=Path)
    args = parser.parse_args()
    if args.candidate.resolve() == args.board.resolve() or args.candidate.name.startswith("E1S_12_100x"):
        parser.error("Choose a separate non-canonical candidate")
    board = pcb.LoadBoard(str(args.board))
    if args.resume:
        report = finish_boot(board, json.loads(args.resume.read_text(encoding="utf-8")))
    elif args.gencad:
        report = add_boot(board, args.gencad)
    else:
        parser.error("Supply a GenCAD source or a resume manifest")
    if not pcb.SaveBoard(str(args.candidate), board):
        raise RuntimeError("KiCad failed to save boot candidate")
    if args.board.with_suffix(".kicad_pro").exists():
        shutil.copy2(args.board.with_suffix(".kicad_pro"), args.candidate.with_suffix(".kicad_pro"))
    report["native_net_copper_islands"] = verify(pcb.LoadBoard(str(args.candidate)), report)
    args.candidate.with_suffix(".boot.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f'Placed {len(report["placed"])} source boot parts and verified '
          f'{len(report["new_connections"])} copper connections')


if __name__ == "__main__":
    main()
