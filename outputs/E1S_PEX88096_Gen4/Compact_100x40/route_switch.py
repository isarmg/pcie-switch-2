"""Add the reference AIC's PEX88096 boot flash and reset to the compact PCB."""

import argparse
import json
import math
from pathlib import Path

import pcbnew as pcb

import route_pcie as pcie


HERE = Path(__file__).resolve().parent
STOCK = Path("C:/Program Files/KiCad/10.0/share/kicad/footprints")
TOP, BACK = pcb.F_Cu, pcb.B_Cu
PEX = "/PEX/"
GROUND = "/GND"
V18 = PEX + "P1V8"
V09 = PEX + "P0V9"
HOST_RESET = "/CPU/PLT_RST#_1V8"
MR = PEX + "HOST_PERST_3V3_N"
RESET = PEX + "SYS_PWRONRST#"
TIMER = PEX + "RESET_CT"

FLASH = (("AA35", "1", "SPI_FLASH_CS#"), ("Y31", "2", "SPI_SDIO1"),
         ("P28", "3", "SPI_SDIO2"), ("Y30", "5", "SPI_SDIO0"),
         ("AA32", "6", "SPI_CLK"), ("N28", "7", "SPI_SDIO3"))
PACKAGE = "Package_TO_SOT_SMD"
R0402 = "R_0402_1005Metric"
C0402 = "C_0402_1005Metric"
WIDTH, CLEARANCE, HOLE_CLEARANCE = .105, .085, .251
MECHANICAL_CORE = tuple(getattr(pcb, f"In{i}_Cu") for i in range(1, 31))


class BoardForPadIndex:
    """Provide board geometry without the shared router's through-via assumption."""

    def __init__(self, board):
        self.GetFootprints = board.GetFootprints
        self.GetBoardEdgesBoundingBox = board.GetBoardEdgesBoundingBox

    @staticmethod
    def GetTracks():
        return ()


def make_copper_index(board, indexed):
    geometry = pcie.geometry
    copper = geometry.Copper(BoardForPadIndex(board), indexed)
    for track in board.GetTracks():
        code = track.GetNetCode()
        if isinstance(track, pcb.PCB_VIA):
            point = geometry.xy(track.GetPosition())
            for layer in geometry.ROUTING_LAYERS:
                if track.IsOnLayer(layer):
                    copper.trace([layer], code, point, point, pcb.ToMM(track.GetWidth(layer)) / 2)
            copper.trace(["holes"], -1, point, point, pcb.ToMM(track.GetDrillValue()) / 2)
        else:
            layer = track.GetLayer()
            a, b = (geometry.xy(position) for position in (track.GetStart(), track.GetEnd()))
            copper.trace([layer], code, a, b, pcb.ToMM(track.GetWidth()) / 2)
    return copper


def pads(footprint):
    return {pad.GetNumber(): pad for pad in footprint.Pads()}


def overlap(a, b, clearance=.05):
    return (a[0] < b[2] + clearance and a[2] > b[0] - clearance
            and a[1] < b[3] + clearance and a[3] > b[1] - clearance)


def courtyard(footprint):
    shape = footprint.GetCourtyard(TOP)
    box = shape.BBox() if shape.OutlineCount() else footprint.GetBoundingBox(False, False)
    return tuple(map(pcb.ToMM, (box.GetLeft(), box.GetTop(), box.GetRight(), box.GetBottom())))


def place(board, nets, obstacles, reference, value, library, item, at, pin_nets):
    path = (HERE if library == "Local" else STOCK) / (library + ".pretty")
    footprint = pcb.FootprintLoad(str(path), item)
    if footprint is None:
        raise FileNotFoundError(path / (item + ".kicad_mod"))
    footprint.SetFPID(pcb.LIB_ID(library, item))
    footprint.SetReference(reference)
    footprint.SetValue(value)
    footprint.Reference().SetVisible(False)
    footprint.Value().SetVisible(False)
    footprint.SetOrientationDegrees(at[2])
    footprint.SetPosition(pcie.geometry.vector(at[:2]))
    bounds = courtyard(footprint)
    edges = board.GetBoardEdgesBoundingBox()
    board_bounds = tuple(map(pcb.ToMM, (edges.GetLeft(), edges.GetTop(), edges.GetRight(), edges.GetBottom())))
    if (bounds[0] < board_bounds[0] + .25 or bounds[1] < board_bounds[1] + .25
            or bounds[2] > board_bounds[2] - .25 or bounds[3] > board_bounds[3] - .25):
        return None, "courtyard too close to PCB edge"
    conflicts = [ref for ref, box in obstacles.items() if overlap(bounds, box)]
    if conflicts:
        return None, "courtyard conflict with " + ", ".join(sorted(conflicts))
    terminals = pads(footprint)
    if set(pin_nets) - terminals.keys():
        raise ValueError(f"{reference} missing pads {set(pin_nets) - terminals.keys()}")
    board.Add(footprint)
    for number, name in pin_nets.items():
        if name not in nets:
            nets[name] = pcb.NETINFO_ITEM(board, name)
            board.Add(nets[name])
        terminals[number].SetNet(nets[name])
    obstacles[reference] = bounds
    return terminals, None


def specifications(aux):
    flash = {pin: PEX + name for _, pin, name in FLASH}
    flash.update({"4": GROUND, "8": V18})
    return (
        ("U9701", "W25Q32JWSSIQ", "Package_SO", "SOIC-8_5.3x5.3mm_P1.27mm", (31, 3.6, 0), flash),
        ("U9702", "TPS3808G09DBVR", PACKAGE, "SOT-23-6", (38.35, 4.75, 0),
         {"1": RESET, "2": GROUND, "3": MR, "4": TIMER, "5": V09, "6": aux}),
        ("U9703", "SN74LV1T34DBVR", PACKAGE, "SOT-23-5", (43.35, 3.85, 0),
         {"2": HOST_RESET, "3": GROUND, "4": MR, "5": aux}),
        ("C9701", "100nF 6.3V X7R", "Local", C0402, (36.7, 1.22, 0), {"1": V18, "2": GROUND}),
        ("C9702", "18nF 10V X7R", "Local", C0402, (40.2, 7.25, 0), {"1": TIMER, "2": GROUND}),
        ("C9703", "100nF 6.3V X7R", "Local", C0402, (41.1, 1.1, 0), {"1": aux, "2": GROUND}),
        ("C9704", "100nF 6.3V X7R", "Local", C0402, (46.3, 3.85, 90), {"1": aux, "2": GROUND}),
        ("R9701", "10k 1% pull-up", "Resistor_SMD", R0402, (38.95, 1.22, 0), {"1": RESET, "2": V18}),
        ("R9702", "100k 1% pull-down", "Resistor_SMD", R0402, (43.25, 7.25, 0), {"1": HOST_RESET, "2": GROUND}),
    )


def launch_candidates(copper, existing, pad, target):
    geometry = pcie.geometry
    start = geometry.xy(pad.GetPosition())
    endpoint = pcie.endpoint(pad)
    if endpoint in existing:
        laser, buried = existing[endpoint]
        return [(laser, buried, False)]
    face = TOP if pad.IsOnLayer(TOP) else BACK
    transition = pcie.TRANSITION[face]
    code = pad.GetNetCode()
    bearing = math.atan2(target[1] - start[1], target[0] - start[0])
    directions = [(math.cos(bearing + j * math.pi / 4), math.sin(bearing + j * math.pi / 4))
                  for j in (0, 1, -1, 2, -2, 3, -3, 4)]
    laser_positions = [start] + [pcie.offset(start, direction, distance)
                                for distance in (.19, .29, .39, .52, .66, .8) for direction in directions]
    available = []
    for laser in laser_positions:
        if not (copper.clear(face, code, start, laser, WIDTH / 2)
                and copper.clear_obstacles("holes", code, laser, laser, pcie.LASER_DRILL / 2 + HOLE_CLEARANCE)
                and all(copper.clear(layer, code, laser, laser, pcie.LASER_LAND / 2)
                        for layer in (face, transition))):
            continue
        core_positions = [pcie.offset(laser, direction, distance)
                          for distance in (.38, .48, .68, .85, 1.04, 1.24, 1.44, 1.8)
                          for direction in directions]
        begin = len(available)
        for buried in core_positions:
            if (all(copper.clear(layer, code, buried, buried, pcie.DIAMETER / 2) for layer in MECHANICAL_CORE)
                    and copper.clear_obstacles("holes", code, buried, buried, pcie.DRILL / 2 + HOLE_CLEARANCE)
                    and copper.clear(transition, code, laser, buried, WIDTH / 2)):
                available.append((laser, buried, True))
                if len(available) - begin == 8:
                    break
        if len(available) >= 16:
            break
    return available


def add_launch(board, copper, net, pad, laser, buried):
    geometry = pcie.geometry
    source = geometry.xy(pad.GetPosition())
    face = TOP if pad.IsOnLayer(TOP) else BACK
    transition = pcie.TRANSITION[face]
    laser_layers = (TOP, transition) if face == TOP else (transition, BACK)
    pcie.add_via(board, net, laser, pcb.VIATYPE_MICROVIA, laser_layers, pcie.LASER_LAND, pcie.LASER_DRILL)
    copper.trace(laser_layers, net.GetNetCode(), laser, laser, pcie.LASER_LAND / 2)
    copper.trace(["holes"], -1, laser, laser, pcie.LASER_DRILL / 2)
    pcie.add_via(board, net, buried, pcb.VIATYPE_BURIED, (pcb.In1_Cu, pcb.In30_Cu), pcie.DIAMETER, pcie.DRILL)
    copper.trace(MECHANICAL_CORE, net.GetNetCode(), buried, buried, pcie.DIAMETER / 2)
    copper.trace(["holes"], -1, buried, buried, pcie.DRILL / 2)
    if source != laser:
        geometry.add_path(board, copper, net, face, [source, laser])
    if laser != buried:
        geometry.add_path(board, copper, net, transition, [laser, buried])


def compatible(a, b):
    if not (a[2] and b[2]):
        return True
    sizes = (pcie.LASER_DRILL, pcie.DRILL)
    return all(math.dist(a_at, b_at) >= (a_drill + b_drill) / 2 + HOLE_CLEARANCE
               for a_at, a_drill in zip(a[:2], sizes) for b_at, b_drill in zip(b[:2], sizes))


def grid_anchors(copper, layer, code, options):
    geometry = pcie.geometry
    anchors, launches = {}, {}
    for option in options:
        point = option[1]
        x, y = geometry.integer(point)
        cells = [(x + dx, y + dy) for dx in (0, -1, 1) for dy in (0, -1, 1)]
        for cell in sorted(cells, key=lambda ij: math.dist(point, geometry.precise(ij))):
            path = [point, geometry.precise(cell)]
            if cell not in anchors and geometry.path_clear(copper, layer, code, path):
                anchors[cell] = path
                launches[cell] = option
    return anchors, launches


def find_inner_path(copper, code, options_a, options_b, inner_layers):
    geometry = pcie.geometry
    for source in options_a:
        for target in options_b:
            if not compatible(source, target):
                continue
            for layer in inner_layers:
                for points in pcie.geometry_options(source[1], target[1]):
                    if geometry.path_clear(copper, layer, code, points):
                        return source, target, layer, points
    for layer in inner_layers:
        starts, start_options = grid_anchors(copper, layer, code, options_a)
        goals, goal_options = grid_anchors(copper, layer, code, options_b)
        if not starts or not goals:
            continue
        path = geometry.grid_route(copper, layer, code, starts, goals)
        if path:
            source, target = start_options[path[0]], goal_options[path[-1]]
            if compatible(source, target):
                points = [source[1], *map(geometry.precise, path), target[1]]
                return source, target, layer, geometry.simplified(copper, layer, code, points)
    return None


def connect(board, copper, existing, first, second, inner_layers):
    geometry = pcie.geometry
    net = first.GetNet()
    code = net.GetNetCode()
    if code <= 0 or code != second.GetNetCode():
        raise ValueError("Switch support connection endpoints must have matching assigned nets")
    a, b = (geometry.xy(pad.GetPosition()) for pad in (first, second))
    for face in (TOP, BACK):
        if not all(pad.IsOnLayer(face) for pad in (first, second)):
            continue
        for points in pcie.geometry_options(a, b):
            if geometry.path_clear(copper, face, code, points):
                geometry.add_path(board, copper, net, face, points)
                return {"layer": board.GetLayerName(face), "length_mm": round(geometry.length(points), 4)}
    options_a = launch_candidates(copper, existing, first, b)
    options_b = launch_candidates(copper, existing, second, a)
    result = find_inner_path(copper, code, options_a, options_b, inner_layers)
    if result is None:
        return None
    source, target, layer, points = result
    length = geometry.length(points)
    for pad, pin_position, launch in ((first, a, source), (second, b, target)):
        laser, buried, is_new = launch
        length += math.dist(pin_position, laser) + math.dist(laser, buried)
        if is_new:
            add_launch(board, copper, net, pad, laser, buried)
            existing[pcie.endpoint(pad)] = laser, buried
    geometry.add_path(board, copper, net, layer, points)
    return {"layer": board.GetLayerName(layer), "length_mm": round(length, 4)}


def copper_routes(board, terminals, links, inner_layers):
    geometry = pcie.geometry
    variables = ("ROUTING_LAYERS", "WIDTH", "CLEARANCE", "HOLE_CLEARANCE", "GRID")
    previous = {name: getattr(geometry, name) for name in variables}
    parameters = ((TOP, BACK, *MECHANICAL_CORE), WIDTH, CLEARANCE, HOLE_CLEARANCE, .22)
    for name, value in zip(variables, parameters):
        setattr(geometry, name, value)
    try:
        indexed = {(foot.GetReference(), index): [pad] for foot in board.GetFootprints()
                   for index, pad in enumerate(foot.Pads())}
        copper = make_copper_index(board, indexed)
        vias = {}
        routed, pending = [], []
        for first, second in links:
            entry = {"from": ".".join(first), "to": ".".join(second)}
            src = terminals.get(first[0], {}).get(first[1])
            dst = terminals.get(second[0], {}).get(second[1])
            if src is None or dst is None:
                pending.append({**entry, "reason": "footprint not placed"})
                continue
            entry["net"] = src.GetNetname()
            result = connect(board, copper, vias, src, dst, inner_layers)
            if result is None:
                pending.append({**entry, "reason": "no clearance-checked path found"})
            else:
                routed.append({**entry, **result})
        return routed, pending
    finally:
        for name, value in previous.items():
            setattr(geometry, name, value)


def apply(board, names=None, *, route=True, inner_layers=(pcb.In28_Cu, pcb.In26_Cu),
          aux_net=PEX + "SUPPORT_3V3"):
    """Mutate the passed board, without saving it, and return switch-support evidence."""
    if route and any(zone.IsFilled() for zone in board.Zones()):
        raise ValueError("Run switch support before board plane fill")
    if any(layer not in pcie.CORE for layer in inner_layers):
        raise ValueError("Switch support route layers must be reachable by the compact core buried vias")
    nets = {name: net for name, net in board.GetNetsByName().items()}
    if names is not None:
        nets.update(names)
    footprints = {foot.GetReference(): foot for foot in board.GetFootprints()}
    terminals = {ref: pads(footprints[ref]) for ref in ("U9001", "U9002")}
    checks = [("U9002", ball, PEX + name) for ball, _, name in FLASH]
    checks.extend(("U9002", ball, name) for ball, name in (
        ("U31", RESET), ("AB1", "/UPSTREAM/REFCLK_P"), ("AB2", "/UPSTREAM/REFCLK_N")))
    checks.extend(("U9001", ball, name) for ball, name in (
        ("F24", HOST_RESET), ("AW1", "/UPSTREAM/REFCLK_P"), ("AY2", "/UPSTREAM/REFCLK_N")))
    for ref, ball, name in checks:
        if terminals[ref][ball].GetNetname() != name:
            raise ValueError(f"{ref}.{ball} net does not match reference design: {name}")

    obstacles = {ref: courtyard(foot) for ref, foot in footprints.items() if foot.GetLayer() == TOP}
    placed, unplaced = {}, {}
    for reference, value, library, item, at, pin_nets in specifications(aux_net):
        if reference in footprints:
            raise ValueError(f"Switch support reference already in use: {reference}")
        component, reason = place(board, nets, obstacles, reference, value, library, item, at, pin_nets)
        if component is None:
            unplaced[reference] = reason
            continue
        placed[reference] = {"part": value, "position_mm": at[:2], "angle_deg": at[2], "pins": pin_nets}
        terminals[reference] = component

    links = [(('U9002', 'U31'), ('U9702', '1'))]
    links.extend((('U9002', ball), ('U9701', pin)) for ball, pin, _ in FLASH)
    links.extend(((('U9702', '1'), ('R9701', '1')),
                  (('U9001', 'F24'), ('U9703', '2')), (('U9703', '2'), ('R9702', '1')),
                  (('U9703', '4'), ('U9702', '3')), (('U9702', '4'), ('C9702', '1')),
                  (('U9701', '8'), ('C9701', '1')), (('U9702', '6'), ('C9703', '1')),
                  (('U9703', '5'), ('C9704', '1')), (('U9701', '8'), ('R9701', '2')),
                  (('C9703', '1'), ('C9704', '1')),
                  (('U9702', '2'), ('C9702', '2')),
                  (('U9702', '2'), ('C9703', '2')),
                  (('U9703', '3'), ('C9704', '2')),
                  (('U9703', '3'), ('R9702', '2')),
                  (('U9701', '4'), ('C9701', '2'))))
    copper, pending = copper_routes(board, terminals, links, inner_layers) if route else ([], [])
    if names is not None:
        names.update(nets)
    return {
        "placed": placed, "not_placed": unplaced, "copper": copper, "pending": pending,
        "routing_enabled": route,
        "reference_sources": {
            "aic": "../Integrated_258V_Mainboard/PEX88096_REFERENCE_CIRCUITS.md",
            "reset_supervisor": "https://www.ti.com/lit/ds/symlink/tps3808.pdf",
            "reset_level_shifter": "https://www.ti.com/lit/ds/symlink/sn74lv1t34.pdf",
            "boot_flash": "https://winbond.com/export/sites/winbond/product-selection-guide/file/"
                          "2025-Product-Selection-Guide-Winbond-Code-Storage-Flash-Memory.pdf#page=39",
        },
        "reference_clock": {
            "nets": {"P": ["U9001.AW1", "U9002.AB1"], "N": ["U9001.AY2", "U9002.AB2"]},
            "layout_owned_by_pcie_router": True,
            "termination": "Original 100 ohm load was fed by 9DML0451 DIF3. Confirm Intel clock "
                           "driver type, termination and loading before installing a direct-link load.",
            "twelve_slot_clock_fanout_implemented": False,
        },
        "supply_dependencies": [
            f"Connect {aux_net} to a sequenced 3.3 V supply for U9702 and U9703.",
            f"Connect U9701.8 and R9701.2 to {V18}; connect U9702.5 to the quiet {V09} sense point.",
            "Stitch local bypass and reset ground returns into the switch ground reference plane.",
            "Program the intended PEX boot image with verified flash voltage, port profile and board straps.",
        ],
        "supply_reference": {
            "0.9 V": {"source": "TPS543C20RVFR + IHLP5050FDERR47M01 0.47uH", "regulator_A": 40,
                      "digital_A": 29.54, "analog_A": 7.887, "analog_filter": "PL6 and PL7 in parallel"},
            "1.8 V": {"source": "TPS54821RHLR + IHLP2525CZER2R2M01 2.2uH", "regulator_A": 8,
                      "digital_A": 2.653, "analog_A": 4.250, "analog_filter": "PL5"},
            "reference_consumption_W": {"typical": 35.8, "worst": 45.6},
            "chip_rail_tolerance_pct": 5,
            "chip_rail_design_target_pct": 2,
            "reference_sequence": "1.8-V PG enables 0.9-V regulator; confirm all rails before reset release",
            "reference_main_power_parts_body_area_mm2_approx": 302,
            "comment": "Estimate includes two regulators, inductors and 3 ferrites; capacitors, placement, "
                       "copper, thermal clearance and heatsink require additional area.",
        },
    }


def verify(board, report):
    """Independently check local routes against KiCad's connected copper groups."""
    board.BuildConnectivity()
    connectivity = board.GetConnectivity()
    footprints = {foot.GetReference(): pads(foot) for foot in board.GetFootprints()}
    checked, disconnected = 0, []
    for route in report["copper"]:
        ref, number = route["from"].split(".")
        source = footprints.get(ref, {}).get(number)
        if source is None or source.GetNetname() != route["net"]:
            disconnected.append(route)
            continue
        neighbors = {".".join(pcie.endpoint(item)) for item in connectivity.GetConnectedItems(source)
                     if isinstance(item, pcb.PAD) and item.GetNetname() == route["net"]}
        checked += 1
        if route["to"] not in neighbors:
            disconnected.append(route)
    return {"connections_checked": checked, "disconnected": disconnected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--placement-only", action="store_true")
    args = parser.parse_args()
    if args.board.resolve() == args.candidate.resolve() or args.candidate.name == "E1S_12_100x40.kicad_pcb":
        parser.error("Candidate must differ from the input and canonical PCB")
    board = pcb.LoadBoard(str(args.board))
    report = apply(board, route=not args.placement_only)
    if not pcb.SaveBoard(str(args.candidate), board):
        raise RuntimeError(f"Failed saving {args.candidate}")
    report["native_connectivity"] = verify(pcb.LoadBoard(str(args.candidate)), report)
    args.candidate.with_suffix(".switch.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"placed": len(report["placed"]), "unplaced": report["not_placed"],
                      "routed": len(report["copper"]), "pending": report["pending"]}, indent=2))


if __name__ == "__main__":
    main()
