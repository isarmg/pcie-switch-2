"""Route the board's 100 MHz common reference clock through one 15-output buffer."""

import argparse
from functools import cache
import json
import math
from pathlib import Path
import re
import sys

import pcbnew as p

from resize_compact import OUT, SOURCE

if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

from build_routed import save, write_report
import route_pcie as pcie
import route_switch as switch
from route_host import route_item_id


CLOCK = "U9901"
PART = "Renesas_NLG64_9x9_P0.5_EP6.15"
STOCK = Path("C:/Program Files/KiCad/10.0/share/kicad/footprints")
GROUND = "/GND"
VDD = "/REFCLK/P3V3_CLK"
OUTPUTS = ((17, 18), (21, 22), (23, 24), (27, 28), (29, 30), (33, 34), (37, 38), (39, 40),
           (43, 44), (45, 46), (49, 50), (53, 54), (55, 56), (59, 60), (61, 62))
POWER = (19, 26, 31, 36, 41, 48, 51, 58, 63)
RETURNS = (2, 6, 16, 20, 25, 32, 35, 42, 47, 52, 57, 64, 65)


def create_footprint(library):
    base = "QFN-64-1EP_9x9mm_P0.5mm_EP6x6mm"
    original = (STOCK / "Package_DFN_QFN.pretty" / (base + ".kicad_mod")).read_text(encoding="utf-8")
    original = original.replace('(footprint "' + base, '(footprint "' + PART, 1)

    def revised(match):
        pin, fragment = match.group(1), match.group(0)
        if pin == "65":
            return fragment.replace("(size 6 6)", "(size 6.15 6.15)")
        at = re.search(r"\(at (-?[\d.]+) (-?[\d.]+)\)", fragment)
        x, y = [float(value) for value in at.groups()]
        if abs(x) > abs(y):
            at_new = f"(at {math.copysign(4.375, x):g} {y:g})"
            size = "(size 0.55 0.25)"
        else:
            at_new = f"(at {x:g} {math.copysign(4.375, y):g})"
            size = "(size 0.25 0.55)"
        fragment = fragment.replace(at.group(0), at_new)
        return re.sub(r"\(size [^)]*\)", size, fragment, count=1)

    updated = re.sub(r'(?ms)^\t\(pad "([0-9]+)" .*?^\t\)', revised, original)
    library.mkdir(exist_ok=True)
    (library / (PART + ".kicad_mod")).write_text(updated, encoding="utf-8")


def net(board, name):
    existing = board.FindNet(name)
    if existing is not None:
        return existing
    signal = p.NETINFO_ITEM(board, name)
    board.Add(signal)
    return signal


def components(board):
    return {foot.GetReference(): switch.pads(foot) for foot in board.GetFootprints()}


@cache
def footprint_template(library, part):
    template = p.FootprintLoad(str(library), part)
    if template is None:
        raise ValueError(f"Missing footprint {part}")
    return template


def add_part(board, part, ref, value, library, x, y, pinout, *, copper=None, occupied=None):
    f = p.FOOTPRINT(footprint_template(library, part))
    f.SetPosition(pcie.geometry.vector((x, y)))
    box = switch.courtyard(f)
    edge = board.GetBoardEdgesBoundingBox()
    outline = tuple(p.ToMM(v) for v in (edge.GetLeft(), edge.GetTop(), edge.GetRight(), edge.GetBottom()))
    if not (box[0] >= outline[0] + .35 and box[1] >= outline[1] + .35 and
            box[2] <= outline[2] - .35 and box[3] <= outline[3] - .35):
        return None
    positions = occupied if occupied is not None else (switch.courtyard(other) for other in board.GetFootprints()
                                                       if other.GetLayer() == p.F_Cu)
    if any(switch.overlap(box, other, .06) for other in positions):
        return None
    if copper is not None:
        for pad in f.Pads():
            if not pad.IsOnLayer(p.F_Cu):
                continue
            at = pcie.geometry.xy(pad.GetPosition())
            width, height = pcie.geometry.xy(pad.GetSize())
            bounds = math.hypot(width, height) / 2 + .085
            if not copper.clear_obstacles(p.F_Cu, -1, at, at, bounds):
                return None
    # Load a fresh footprint for insertion so that instances do not share UUIDs.
    f = p.FootprintLoad(str(library), part)
    f.SetFPID(p.LIB_ID(library.stem, part))
    f.SetReference(ref)
    f.SetValue(value)
    f.SetPosition(pcie.geometry.vector((x, y)))
    f.Reference().SetVisible(False)
    f.Value().SetVisible(False)
    board.Add(f)
    contact = switch.pads(f)
    for pin, name in pinout.items():
        contact[str(pin)].SetNet(net(board, name))
    if occupied is not None:
        occupied.append(box)
    return contact


def clock_plan(board):
    pads = components(board)
    result = {"CPU→CLK": tuple((pads["U9001"][src], pads[CLOCK][dst]) for src, dst in (("AW1", "8"), ("AY2", "9"))),
              "CLK→PEX": tuple((pads[CLOCK][str(v)], pads["U9002"][target]) for v, target in zip(OUTPUTS[0], ("AB1", "AB2")))}
    for slot in range(1, 13):
        reference = f"J{slot}"
        result["CLK→" + reference] = tuple((pads[CLOCK][str(v)], pads[reference][target])
                                             for v, target in zip(OUTPUTS[slot], ("B15", "B14")))
    return result


def copper_pair(board, ends, layers, *, deep=False):
    saved = {route_item_id(track) for track in board.GetTracks()}
    geometry = pcie.geometry
    for order in (ends, ends[::-1]):
        geometry.ROUTING_LAYERS = (p.F_Cu, p.B_Cu, *switch.MECHANICAL_CORE)
        geometry.WIDTH = pcie.WIDTH
        geometry.CLEARANCE = pcie.CLEARANCE
        geometry.HOLE_CLEARANCE = .105
        indexed = {(foot.GetReference(), number): [pad] for foot in board.GetFootprints()
                   for number, pad in enumerate(foot.Pads())}
        copper = switch.make_copper_index(board, indexed)
        launches = {}
        missing = None
        for first, second in order:
            for pad, neighbor in ((first, second), (second, first)):
                target = geometry.xy(neighbor.GetPosition())
                options = switch.launch_candidates(copper, {}, pad, target)
                if not options:
                    missing = pcie.endpoint(pad)
                    break
                laser, buried, _ = options[0]
                switch.add_launch(board, copper, pad.GetNet(), pad, laser, buried)
                source = geometry.xy(pad.GetPosition())
                launches[pcie.endpoint(pad)] = (buried, math.dist(source, laser) + math.dist(laser, buried))
            if missing:
                break
        if not missing:
            a, b = (tuple(launches[pcie.endpoint(pair[index])][0] for pair in ends) for index in (0, 1))
            necks = tuple(tuple(launches[pcie.endpoint(pin)][1] for pin in pair) for pair in ends)
            nets = tuple(first.GetNet() for first, _ in ends)
            routed = pcie.copper_pair(board, copper, a, b, nets, layers, necks)
            if routed is None:
                routed = pcie.same_layer_pair(board, copper, a, b, nets, layers, necks)
            if routed is None:
                routed = pcie.grid_pair(board, copper, a, b, nets, layers, necks, layer_limit=3)
            if routed is None and deep:
                routed = pcie.edge_pair(board, copper, a, b, nets, layers, necks)
            if routed is None and deep:
                routed = pcie.grid_pair(board, copper, a, b, nets, layers, necks, grid=.15, layer_limit=10)
            if routed:
                return {"status": "routed", **routed}
        for track in list(board.GetTracks()):
            if route_item_id(track) not in saved:
                board.DeleteNative(track)
    return {"status": "unrouted", "escape": missing}


def apply(board, library):
    if any(zone.IsFilled() for zone in board.Zones()):
        raise ValueError("Clock routing needs unfilled zones")
    create_footprint(library)
    pre = components(board)
    pins = {**{pin: GROUND for pin in RETURNS}, **{pin: VDD for pin in POWER},
            1: "/REFCLK/VDDA", 7: "/REFCLK/VDDR", 3: "/REFCLK/FSEL_100",
            5: "/REFCLK/CKPWRGD_N", 8: "/UPSTREAM/REFCLK_P", 9: "/UPSTREAM/REFCLK_N",
            OUTPUTS[0][0]: "/REFCLK/PEX_P", OUTPUTS[0][1]: "/REFCLK/PEX_N"}
    for index in range(1, 13):
        for source, contact in zip(OUTPUTS[index], ("B15", "B14")):
            pins[source] = pre[f"J{index}"][contact].GetNetname()
    driver = add_part(board, PART, CLOCK, "9ZXL1550DKILFT", library, 52.5, .25, pins)
    if driver is None:
        raise RuntimeError("The specified clock buffer courtyard is occupied")
    for item in list(board.GetTracks()):
        if item.GetNetname() in {"/UPSTREAM/REFCLK_P", "/UPSTREAM/REFCLK_N"}:
            board.DeleteNative(item)
    for pad, pol in (("AB1", "P"), ("AB2", "N")):
        pre["U9002"][pad].SetNet(net(board, f"/REFCLK/PEX_{pol}"))

    routed = {}
    for index, (name, ends) in enumerate(clock_plan(board).items()):
        layers = pcie.LAYERS[index:] + pcie.LAYERS[:index]
        routed[name] = copper_pair(board, ends, layers)
        print(name, routed[name]["status"], flush=True)
    for name, ends in clock_plan(board).items():
        if routed[name]["status"] != "routed":
            routed[name] = copper_pair(board, ends, pcie.LAYERS, deep=True)
            print(name, "retry", routed[name]["status"], flush=True)
    return {"clock_buffer": "9ZXL1550DKILFT", "routed_routes": routed,
            "supply_routes_completed": False,
            "requires": ["Filter and bypass 3.3 V VDD, VDDA and VDDR per Renesas",
                         "Drive power-good before enabling the output fanout, retain CLKREQ policy",
                         "Check PEX AB1/AB2 termination and route impedance against device channel",
                         "Complete per-slot reset and power sequence before powering"]}


def verify(board):
    board.BuildConnectivity()
    native = board.GetConnectivity()
    return {name: all(any(isinstance(item, p.PAD) and pcie.endpoint(item) == pcie.endpoint(last)
                          and last.GetNetCode() == item.GetNetCode() for item in native.GetConnectedItems(first))
                      for first, last in ends) for name, ends in clock_plan(board).items()}


def apply_power(board):
    """Add per-pin bypass and separately filtered receiver and PLL rails."""
    terminals = components(board)
    if CLOCK not in terminals:
        raise ValueError("Route the clock buffer before adding its power network")
    groups = {
        VDD: [str(pin) for pin in POWER],
        "/REFCLK/VDDA": ["1"],
        "/REFCLK/VDDR": ["7"],
    }
    available = [(x / 4, y / 4) for x in range(181, 240) for y in range(-21, 26)]
    missing, links = [], []
    clearance = pcie.configure_geometry(board)
    occupied = [switch.courtyard(foot) for foot in board.GetFootprints() if foot.GetLayer() == p.F_Cu]

    def place(library, footprint, ref, value, prefer, connections):
        for x, y in sorted(available, key=lambda xy: math.dist(xy, prefer)):
            pads = add_part(board, footprint, ref, value, STOCK / (library + ".pretty"), x, y, connections,
                            copper=clearance, occupied=occupied)
            if pads is not None:
                terminals[ref] = pads
                return True
        missing.append(ref)
        return False

    ground_points = [(CLOCK, str(pin)) for pin in RETURNS]
    for index, (rail, pins) in enumerate(groups.items()):
        ref = f"FB{9901 + index}"
        source = "/P3V3_AUX" if index == 0 else VDD
        pos = (58, -3.2) if index == 0 else (46.5, -3.2 + 2.2 * (index - 1))
        if place("Inductor_SMD", "L_0603_1608Metric", ref, "BLM18AG601SN1", pos, {1: source, 2: rail}):
            previous = (ref, "2")
            supply = ("J6", "B11") if index == 0 else ("FB9901", "2")
            links.append((supply, (ref, "1")))
        else:
            previous = (CLOCK, pins[0])
        for pin in pins:
            pad = terminals[CLOCK][pin]
            origin = pcie.geometry.xy(pad.GetPosition())
            ref = f"C99{int(pin):02d}"
            if place("Capacitor_SMD", "C_0402_1005Metric", ref, "100 nF", origin, {1: rail, 2: GROUND}):
                links.extend((((CLOCK, pin), (ref, "1")), (previous, (ref, "1"))))
                previous = (ref, "1")
                ground = min(ground_points, key=lambda part: math.dist(origin, pcie.geometry.xy(terminals[part[0]][part[1]].GetPosition())))
                links.append((ground, (ref, "2")))
            else:
                links.append((previous, (CLOCK, pin)))
                previous = (CLOCK, pin)

    for ref, pin in (("R9901", "3"), ("R9902", "5")):
        signal = terminals[CLOCK][pin].GetNetname()
        position = pcie.geometry.xy(terminals[CLOCK][pin].GetPosition())
        if place("Resistor_SMD", "R_0402_1005Metric", ref, "10k", position, {1: VDD, 2: signal}):
            links.extend(((('FB9901', '2'), (ref, '1')), ((CLOCK, pin), (ref, '2'))))
    for first, second in zip(ground_points, ground_points[1:]):
        links.append((first, second))
    copper, pending = switch.copper_routes(board, terminals, links, (p.In30_Cu, p.In28_Cu, p.In26_Cu))
    return {"copper": copper, "pending": pending, "missing": missing}


def finish_receiver_filter(board, supply):
    """Populate and connect the VDDR filter on an already routed clock board."""
    ref = "FB9903"
    terminals = components(board)
    if ref in terminals or ref not in supply["missing"]:
        raise ValueError(f"Expected {ref} to be the outstanding receiver filter")
    for zone in board.Zones():
        zone.UnFill()
    clearance = pcie.configure_geometry(board)
    occupied = [switch.courtyard(foot) for foot in board.GetFootprints() if foot.GetLayer() == p.F_Cu]
    library = STOCK / "Inductor_SMD.pretty"
    target = ("C9907", "1")
    receiver = pcie.geometry.xy(terminals[target[0]][target[1]].GetPosition())
    bulk = pcie.geometry.xy(terminals["FB9901"]["2"].GetPosition())
    available = [(x / 4, y / 4) for y in range(-21, 158) for x in range(135, 266)]
    available.sort(key=lambda pos: math.dist(pos, receiver) + 0.35 * math.dist(pos, bulk))
    for x, y in available:
        pads = add_part(board, "L_0603_1608Metric", ref, "BLM18AG601SN1", library, x, y,
                        {1: VDD, 2: "/REFCLK/VDDR"}, copper=clearance, occupied=occupied)
        if pads is None:
            continue
        terminals[ref] = pads
        links = [(('FB9901', '2'), (ref, '1')), ((ref, '2'), target)]
        copper, pending = switch.copper_routes(board, terminals, links, (p.In30_Cu, p.In28_Cu, p.In26_Cu))
        if not pending:
            supply["missing"].remove(ref)
            supply["copper"].extend(copper)
            return supply
        raise ValueError(f"Placed {ref} at {x}, {y} but its links are incomplete: {pending}")
    raise ValueError(f"No legal front-side placement for {ref}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    board = p.LoadBoard(str(args.board.resolve()))
    report = apply(board, OUT / "Local.pretty")
    args.output.parent.mkdir(exist_ok=True)
    save(board, args.output.resolve())
    report["native"] = verify(p.LoadBoard(str(args.output.resolve())))
    write_report(args.output.with_suffix(".routing.json"), report)
    print(sum(report["native"].values()), "/", len(report["native"]), flush=True)
