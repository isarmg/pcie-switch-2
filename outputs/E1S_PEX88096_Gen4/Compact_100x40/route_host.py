"""Add source-evidenced TCP0 support parts and conservative low-speed copper."""

import argparse
from collections import defaultdict
from contextlib import contextmanager
import json
import math
from pathlib import Path
from runpy import run_path
import sys

import pcbnew as pcb


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Backplane_Routed"))
import route_sideband as router

SOURCE = HERE.parent / "UX5406SA_Host" / "generate_ux5406sa_host.py"
STOCK = Path("C:/Program Files/KiCad/10.0/share/kicad/footprints")
EVIDENCE = HERE / "HOST_TCP0_REFERENCE.json"
PLACEMENT = HERE / "HOST_TCP0_CANDIDATE.json"
USB_ARRAY = "Ralec_RTA03-2D_RA0606"
SELECTORS = ("SL4637", "SL4638", "SL4639", "SL4640", "SL4641")
CONTROL_PARTS = ("C1140", "R1146", "R1199")
CANONICAL = "E1S_12_100x40.kicad_pcb"
BACK = pcb.B_Cu
BASE_REFS = {"U0301": "U9001", "U1101": "U9011", "U4601": "U9012", "J1301": "J402"}
STOCK_REFS = {
    "U1102": ("Package_SON", "Winbond_USON-8-1EP_3x2mm_P0.5mm_EP0.2x1.6mm"),
    "U1104": ("Package_TO_SOT_SMD", "SOT-886"),
    "X1101": ("Crystal", "Crystal_SMD_2016-4Pin_2.0x1.6mm"),
    "D1301": ("Package_SON", "Texas_X2SON-2_1x0.6mm_P0.65mm"),
    "L1102": ("Inductor_SMD", "L_0806_2016Metric"),
    "L1301": ("Inductor_SMD", "L_0603_1608Metric"),
    "ERN1302": ("Resistor_SMD", "R_Array_Concave_2x0603"),
}
LOW_SPEED = (
    "TBT0_CC", "TBT0_SBU", "TCP0_SBU", "A_BSBU", "RT0_RESET", "RT0_PESET",
    "RT0_CSN", "RT0_HOLD", "RT0_WP", "RT0_DI", "RT0_DO", "RT0_CLK", "RT0_CT1",
    "X_25M_RT0", "TBT_I2C", "TBT_SMB", "TBT_LSX0", "TBT_FORCE_PWR",
    "PDA_I2C3", "PDA_TBT_PORT0", "TBT_PORT0_EN", "N33304300",
)


def evidence(gencad):
    source = run_path(str(SOURCE))
    _, nets, fields = source["read_boardview"](gencad)
    pathways = source["tb4_paths"](0, "U1101", "J1301", nets)
    chain = [row[index] for index in (5, 10, 12) for row in pathways]
    support = [
        "X1101", "R1151", "R1152", "C1151", "C1152", "U1102",
        "C1109", "R1105", "R1107", "R1108", "R1109", "R1110",
        "U1104", "R1141", "R1122", "R1123", "R1124", "R2501",
        "R1181", "R1182", "R1183", "R1184", "C1181", "C1182",
        "R4680", "R4681", "C4640", "C4641", "C1161",
        "ERN1302", "L1301", "D1301", "C1308", "C4620", "L1102",
        *[f"C{x}" for x in range(1110, 1118)],
        *[f"C{x}" for x in range(1130, 1140)],
    ]
    choices = ("SL1102", "SL4637", "SL4638", "SL4639", "SL4640", "SL4641",
               "EL1301", "U1105", "U4604", "PU9003", "PU9007")
    requested = {net for ref in [*chain, *support, *BASE_REFS, *choices] if ref != "U0301"
                 for net in nets[ref].values() if net not in ("GND", "---")}
    return {
        "references": BASE_REFS,
        "cpu_balls": {ball: net for ball, net in nets["U0301"].items() if net in requested},
        "parts": {ref: {"part": fields.get(ref, ""), "pins": nets[ref]}
                  for ref in [*chain, *support]},
        "unresolved_source_parts": {
            ref: {"part": fields.get(ref, ""), "pins": nets[ref]} for ref in choices
        },
        "control_parts": {
            ref: {"part": fields.get(ref, ""), "pins": nets[ref]}
            for ref in CONTROL_PARTS
        },
        "source_hs_paths": pathways,
        "r1304_series_value_status": "220 kΩ source field conflicts with series position and R1303 at 2.2 Ω",
        "source_file": gencad.name,
    }


def exact_part(source, field):
    if source in STOCK_REFS:
        return STOCK_REFS[source]
    if source.startswith("R"):
        return ("Resistor_SMD", "R_0402_1005Metric" if "(0402)" in field else "R_0201_0603Metric")
    package = "0201_0603Metric"
    if "(0603)" in field:
        package = "0603_1608Metric"
    elif "(0402)" in field:
        package = "0402_1005Metric"
    return ("Capacitor_SMD", f"C_{package}")


def value(source, field):
    if source == "R1304":
        return "VALUE TBD"
    if "//" in field:
        _, _, manufacturer_part = field.partition("//")
        if source.startswith(("U", "X", "D", "L")):
            return manufacturer_part.split("/")[-1]
    if field.startswith("RES "):
        return f"{field.split()[1]} Ω"
    if field.startswith("MLCC "):
        return field.split()[1]
    return field.strip() or "SOURCE FIELD TBD"


def bounding_box(item):
    if isinstance(item, pcb.FOOTPRINT):
        box = item.GetBoundingBox(False, False)
    else:
        box = item.GetBoundingBox()
    return tuple(pcb.ToMM(v) for v in (box.GetLeft(), box.GetTop(), box.GetRight(), box.GetBottom()))


def region(source, index):
    if source == "U1102" or source.startswith("R110") or source == "C1109":
        return (93, 8)
    if source in {"X1101", "R1151", "R1152", "C1151", "C1152"}:
        return (79.5, 3)
    if source.startswith("C110") or source.startswith("R118"):
        return (76.1, 12.5)
    if source.startswith("C13") or source.startswith("R13") or source.startswith("R468"):
        return (81.2, 15.5 + (index % 3) * 2.5)
    if source.startswith(("C111", "C113")) or source == "L1102":
        return (79.6, 11.9)
    if source in {"L1301", "D1301", "C4620", "C4640", "C4641", "ERN1302"}:
        return (80.4, 23.7)
    return (88.2, 12.4)


def choose_site(footprint, obstacles, preference, *, bounds=(73.40, .55, 99.30, 31.60), traces=()):
    box = bounding_box(footprint)
    points = [(x / 2, y / 2) for y in range(2, 62) for x in range(148, 198)]
    for x, y in sorted(points, key=lambda point: math.dist(preference, point)):
        left, top, right, bottom = (x + box[0], y + box[1], x + box[2], y + box[3])
        if not (bounds[0] < left < right < bounds[2] and bounds[1] < top < bottom < bounds[3]):
            continue
        if any(left - .17 < r and right + .17 > l and top - .17 < b and bottom + .17 > t
               for l, t, r, b in obstacles):
            continue
        if any(router.touches_box(start, finish, (left - radius, top - radius,
                                                   right + radius, bottom + radius))
               for start, finish, radius in traces):
            continue
        footprint.SetPosition(router.vector((x, y)))
        obstacles.append((left, top, right, bottom))
        return (x, y)
    return None


def net_name(source):
    return "/GND" if source == "GND" else "/CPU/" + source


def supports(board, data):
    existing = {item.GetReference(): item for item in board.GetFootprints()}
    missing = set(BASE_REFS.values()) - existing.keys()
    if missing:
        raise ValueError(f"Missing compact host base parts {sorted(missing)}")
    net_table = {str(net.GetNetname()): net for net in board.GetNetsByNetcode().values()}
    obstacles = [bounding_box(item) for item in existing.values() if item.GetLayer() == BACK]
    obstacles.extend(bounding_box(item) for item in board.GetDrawings() if item.GetLayer() == pcb.B_SilkS)
    result = {"added": {}, "unavailable": {}, "verified_original_pins": 0}
    endpoints = defaultdict(list)
    for source, target in BASE_REFS.items():
        specifications = (data["cpu_balls"] if source == "U0301" else {
            row["pin"]: row["net"] for row in router_csv()
            if row["reference"] == source and row["net"] not in ("", "---", "GND")
        })
        found = {pad.GetNumber(): pad for pad in existing[target].Pads()}
        for number, signal in specifications.items():
            if number not in found:
                if source == "J1301" and number.isnumeric():
                    continue
                raise ValueError(f"{target}.{number} missing in compact board")
            pad = found[number]
            if pad.GetNetname() != net_name(signal):
                raise ValueError(f"{target}.{number}: {pad.GetNetname()} differs from source {signal}")
            endpoints[signal].append(pad)
            result["verified_original_pins"] += 1

    order = sorted(data["parts"], key=lambda key: (-len(data["parts"][key]["pins"]), key))
    for index, source in enumerate(order):
        entry = data["parts"][source]
        reference = source[0] + str(9301 + index)
        if source.startswith("ERN"):
            reference = "RN" + str(9301 + index)
        if reference in existing:
            raise ValueError(f"Reference collision: {reference}")
        lib, item = exact_part(source, entry["part"])
        file = STOCK / f"{lib}.pretty" / f"{item}.kicad_mod"
        if not file.exists():
            result["unavailable"][source] = f"Stock footprint unavailable: {lib}:{item}"
            continue
        foot = pcb.FootprintLoad(str(file.parent), item)
        board.Add(foot)
        foot.Flip(router.vector((0, 0)), pcb.FLIP_DIRECTION_LEFT_RIGHT)
        foot.SetPosition(router.vector((0, 0)))
        foot.SetOrientationDegrees(0)
        foot.SetFPID(pcb.LIB_ID(lib, item))
        foot.SetReference(reference)
        foot.SetValue(value(source, entry["part"]))
        foot.Reference().SetVisible(False)
        foot.Value().SetVisible(False)
        pads = {pad.GetNumber(): pad for pad in foot.Pads() if pad.GetNumber()}
        if source == "U1102" and "EP" in pads:
            pads["9"] = pads.pop("EP")
        if set(pads) != set(entry["pins"]):
            result["unavailable"][source] = f"Stock footprint terminal set differs: {sorted(pads)}"
            board.Remove(foot)
            continue
        point = choose_site(foot, obstacles, region(source, index))
        if point is None:
            result["unavailable"][source] = "No clear PCB area located"
            board.Remove(foot)
            continue
        result["added"][source] = {"board_reference": reference, "position_mm": point,
                                  "source_part": entry["part"], "value": foot.GetValue()}
        for number, signal in entry["pins"].items():
            if signal == "---":
                continue
            label = net_name(signal)
            if label not in net_table:
                net_table[label] = pcb.NETINFO_ITEM(board, label)
                board.Add(net_table[label])
            pads[number].SetNet(net_table[label])
            endpoints[signal].append(pads[number])
    return result, endpoints


def router_csv():
    import csv
    path = HERE.parent / "Integrated_258V_Mainboard" / "TB4_INTERFACE.pins.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


@contextmanager
def back_settings(clearance, drill_clearance):
    previous = (router.TOP, router.ROUTING_LAYERS, router.CLEARANCE, router.HOLE_CLEARANCE,
                router.WIDTH, router.GRID)
    router.TOP, router.ROUTING_LAYERS = BACK, (BACK,)
    router.CLEARANCE, router.HOLE_CLEARANCE, router.WIDTH = clearance, drill_clearance, .115
    try:
        yield
    finally:
        (router.TOP, router.ROUTING_LAYERS, router.CLEARANCE, router.HOLE_CLEARANCE,
         router.WIDTH, router.GRID) = previous


def snapped(copper, code, src):
    gx, gy = router.integer(src)
    candidates = [(gx + dx, gy + dy) for dx in range(-4, 5) for dy in range(-4, 5)]
    starts = {}
    for candidate in sorted(candidates, key=lambda point: math.dist(src, router.precise(point))):
        dst = router.precise(candidate)
        if clear_trace(copper, code, [src, dst]):
            starts[candidate] = [src, dst]
            if len(starts) == 6:
                break
    return starts


def clear_trace(copper, code, points):
    return router.path_clear(copper, BACK, code, points) and all(
        copper.clear_obstacles("holes", code, a, b, router.WIDTH / 2 + router.HOLE_CLEARANCE)
        for a, b in zip(points, points[1:])
    )


def try_trace(board, copper, net, first, second):
    a, b = (router.xy(pad.GetPosition()) for pad in (first, second))
    code = net.GetNetCode()
    for trial in sorted(router.paths(a, b), key=router.length):
        if clear_trace(copper, code, trial):
            router.add_path(board, copper, net, BACK, trial)
            return True
    starts = snapped(copper, code, a)
    ends = snapped(copper, code, b)
    if not starts or not ends:
        return False
    grid = router.grid_route(copper, BACK, code, starts, ends)
    if not grid:
        return False
    trace = [a, *[router.precise(pt) for pt in grid], b]
    reduced = router.simplified(copper, BACK, code, trace)
    if not clear_trace(copper, code, reduced):
        return False
    router.add_path(board, copper, net, BACK, reduced)
    return True


def low_speed_routes(board, endpoints):
    footprint_pads = {f.GetReference(): list(f.Pads()) for f in board.GetFootprints()}
    with back_settings(.13, .26):
        copper = router.Copper(board, footprint_pads)
        routed, pending = [], []
        for signal, pads in sorted(endpoints.items()):
            if not signal.startswith(LOW_SPEED):
                continue
            pads = sorted((pad for pad in pads if pad.IsOnLayer(BACK)),
                          key=lambda pad: (pad.GetPosition().x, pad.GetPosition().y))
            if len(pads) < 2:
                pending.append({"signal": signal, "reason": "Only one installed endpoint"})
                continue
            anchor = pads.pop(0)
            reached = [anchor]
            while pads:
                choices = sorted(((a, b) for a in reached for b in pads),
                                 key=lambda ends: math.dist(*[router.xy(p.GetPosition()) for p in ends]))
                for first, second in choices:
                    if try_trace(board, copper, first.GetNet(), first, second):
                        routed.append({"signal": signal,
                                       "from": f"{first.GetParentFootprint().GetReference()}.{first.GetNumber()}",
                                       "to": f"{second.GetParentFootprint().GetReference()}.{second.GetNumber()}"})
                        reached.append(second)
                        pads.remove(second)
                        break
                else:
                    pending.append({"signal": signal, "reason": "No clear back copper path",
                                    "endpoints_left": len(pads)})
                    break
    return routed, pending


def augment_host(board, *, add_copper=True, source=EVIDENCE):
    """Mutate only the passed KiCad board and return a JSON-serializable audit."""
    data = json.loads(source.read_text(encoding="utf-8"))
    result, endpoints = supports(board, data)
    if add_copper and any(zone.IsOnLayer(BACK) and zone.IsFilled() for zone in board.Zones()):
        raise ValueError("Route host before filling back copper areas")
    routed, pending = low_speed_routes(board, endpoints) if add_copper else ([], [])
    result.update({
        "low_speed_connections": routed,
        "low_speed_connections_pending": pending,
        "tb4_high_speed_copper_routed": False,
        "unresolved_source_parts": list(data["unresolved_source_parts"]),
        "source_part_discrepancy": data["r1304_series_value_status"],
        "firmware_and_supply": [
            "JHL9040R NVM, SN2205023BAREPR USB-PD policy and unused second port setup",
            "Intel host BIOS/TCSS enable and EC coordination",
            "Retimer supply switch, power/PG, 1.8 V and 0.9 V regulator/sense and reset gate inputs",
            "USB-C VBUS source/sink switches, current limit, ESD population and programmable PD settings",
        ],
    })
    return result


def pad_set(footprint):
    return {pad.GetNumber(): pad for pad in footprint.Pads()}


def route_item_id(item):
    return item.m_Uuid.AsString()


def existing_connections(board):
    graphs = defaultdict(lambda: defaultdict(set))
    for trace in board.GetTracks():
        if isinstance(trace, pcb.PCB_VIA) or trace.GetLayer() != BACK:
            continue
        a, b = tuple(trace.GetStart()), tuple(trace.GetEnd())
        graph = graphs[trace.GetNetCode()]
        graph[a].add(b)
        graph[b].add(a)
    return graphs


def connected(graph, a, b):
    seen = {a}
    queue = [a]
    while queue:
        point = queue.pop()
        if point == b:
            return True
        new = graph.get(point, set()) - seen
        seen.update(new)
        queue.extend(new)
    return False


def anchor_part(board, original, net_table, source_pins):
    if original.GetFPID().GetLibItemName() == USB_ARRAY:
        return original
    previous_pads = pad_set(original)
    for track in board.GetTracks():
        for pad in previous_pads.values():
            if track.GetNetCode() == pad.GetNetCode() and pad.GetPosition() in (track.GetStart(), track.GetEnd()):
                raise ValueError("USB 2.0 array already has copper on uncorrected pad pattern")
    footprint = pcb.FootprintLoad(str(HERE / "Local.pretty"), USB_ARRAY)
    board.Add(footprint)
    footprint.Flip(router.vector((0, 0)), pcb.FLIP_DIRECTION_LEFT_RIGHT)
    footprint.SetPosition(original.GetPosition())
    footprint.SetOrientationDegrees(original.GetOrientationDegrees())
    footprint.SetFPID(pcb.LIB_ID("Local", USB_ARRAY))
    footprint.SetReference(original.GetReference())
    footprint.SetValue("RTA03-2D000JTP / dual 0 Ω")
    footprint.Reference().SetVisible(False)
    footprint.Value().SetVisible(False)
    for number, pad in pad_set(footprint).items():
        pad.SetNet(net_table[net_name(source_pins[number])])
    board.DeleteNative(original)
    return footprint


def extension_parts(board, data, placement):
    existing = {item.GetReference(): item for item in board.GetFootprints()}
    net_table = {str(net.GetNetname()): net for net in board.GetNetsByNetcode().values()}
    array = placement["added"]["ERN1302"]["board_reference"]
    footprint = anchor_part(board, existing[array], net_table, data["parts"]["ERN1302"]["pins"])
    existing[array] = footprint
    obstacles = [bounding_box(item) for item in existing.values() if item.GetLayer() == BACK]
    obstacles.extend(bounding_box(item) for item in board.GetDrawings() if item.GetLayer() == pcb.B_SilkS)
    traces = []
    for item in board.GetTracks():
        if not item.IsOnLayer(BACK):
            continue
        if isinstance(item, pcb.PCB_VIA):
            point = router.xy(item.GetPosition())
            traces.append((point, point, pcb.ToMM(item.GetWidth(BACK)) / 2 + .18))
        else:
            traces.append((router.xy(item.GetStart()), router.xy(item.GetEnd()),
                           pcb.ToMM(item.GetWidth()) / 2 + .18))
    added = {}
    new_sources = {ref: data["unresolved_source_parts"][ref] for ref in SELECTORS}
    new_sources.update(data["control_parts"])
    for index, (source, item) in enumerate(new_sources.items()):
        option = source in SELECTORS
        lib, name = ("Resistor_SMD", "R_0201_0603Metric") if option else exact_part(source, item["part"])
        reference = f'{"R" if option else source[0]}{9620 + index}'
        foot = existing.get(reference)
        if foot is None:
            foot = pcb.FootprintLoad(str(STOCK / f"{lib}.pretty"), name)
            board.Add(foot)
            foot.Flip(router.vector((0, 0)), pcb.FLIP_DIRECTION_LEFT_RIGHT)
            foot.SetPosition(router.vector((0, 0)))
            foot.SetFPID(pcb.LIB_ID(lib, name))
            foot.SetReference(reference)
            foot.SetValue(f"0 Ω option ({source})" if option else value(source, item["part"]))
            foot.SetDNP(option)
            foot.Reference().SetVisible(False)
            foot.Value().SetVisible(False)
            preferred = (89, 9 + 1.0 * index) if option else (87.5, 13 + (index - 5) * 2.0)
            if choose_site(foot, obstacles, preferred, traces=traces) is None:
                board.Remove(foot)
                continue
            existing[reference] = foot
            for number, signal in item["pins"].items():
                signal_net = net_name(signal)
                if signal_net not in net_table:
                    net = pcb.NETINFO_ITEM(board, signal_net)
                    board.Add(net)
                    net_table[signal_net] = net
                pad_set(foot)[number].SetNet(net_table[signal_net])
        added[source] = {"ref": reference, "dnp": option}
    return existing, array, added


def connect_remaining_controls(board, footprints):
    groups = defaultdict(list)
    for footprint in footprints:
        for pad in footprint.Pads():
            label = pad.GetNetname()
            if label.startswith("/CPU/") and label[5:].startswith(LOW_SPEED):
                groups[label[5:]].append(pad)
    graphs = existing_connections(board)
    footprint_pads = {f.GetReference(): list(f.Pads()) for f in board.GetFootprints()}
    records, pending = [], []
    with back_settings(.085, .11):
        copper = router.Copper(board, footprint_pads)
        for signal, pads in sorted(groups.items()):
            if len(pads) < 2:
                continue
            current = [pads[0]]
            remaining = pads[1:]
            while remaining:
                candidates = sorted(((a, b) for a in current for b in remaining),
                                    key=lambda pair: math.dist(*[router.xy(p.GetPosition()) for p in pair]))
                for a, b in candidates:
                    pos_a, pos_b = tuple(a.GetPosition()), tuple(b.GetPosition())
                    graph = graphs[a.GetNetCode()]
                    if connected(graph, pos_a, pos_b):
                        current.append(b)
                        remaining.remove(b)
                        break
                    if try_trace(board, copper, a.GetNet(), a, b):
                        records.append({"signal": signal,
                                        "from": f"{a.GetParentFootprint().GetReference()}.{a.GetNumber()}",
                                        "to": f"{b.GetParentFootprint().GetReference()}.{b.GetNumber()}"})
                        current.append(b)
                        remaining.remove(b)
                        break
                else:
                    pending.append({"signal": signal, "endpoints_left": len(remaining)})
                    break
    return records, pending


def staggered_launch(pcie, board, copper, pad, other):
    base = router.xy(pad.GetPosition())
    goal = router.xy(other.GetPosition())
    net, code = pad.GetNet(), pad.GetNetCode()
    laser, buried = (pcb.In30_Cu, BACK), (pcb.In1_Cu, pcb.In30_Cu)
    if not all(copper.clear(layer, code, base, base, pcie.LASER_LAND / 2) for layer in laser):
        return None
    if not copper.clear_obstacles("holes", code, base, base, .305):
        return None
    facing = math.atan2(goal[1] - base[1], goal[0] - base[0])
    angles = [facing + math.pi * turn / 8 for turn in (0, 1, -1, 2, -2, 3, -3, 4, -4,
                                                      5, -5, 6, -6, 7, -7, 8)]
    for length in (.40, .50, .62, .75, .92, 1.1, 1.32, 1.56, 1.8, 2.0):
        for angle in angles:
            landing = pcie.offset(base, (math.cos(angle), math.sin(angle)), length)
            if not copper.clear_obstacles("holes", code, landing, landing, .33):
                continue
            if not all(copper.clear(layer, code, landing, landing, pcie.DIAMETER / 2)
                       for layer in pcie.CORE):
                continue
            if not copper.clear(laser[0], code, base, landing, pcie.WIDTH / 2):
                continue
            pcie.add_via(board, net, base, pcb.VIATYPE_MICROVIA, laser, pcie.LASER_LAND, pcie.LASER_DRILL)
            copper.trace(list(laser), code, base, base, pcie.LASER_LAND / 2)
            copper.trace(["holes"], -1, base, base, pcie.LASER_DRILL / 2)
            pcie.add_via(board, net, landing, pcb.VIATYPE_BURIED, buried, pcie.DIAMETER, pcie.DRILL)
            copper.trace([*pcie.CORE, "through"], code, landing, landing, pcie.DIAMETER / 2)
            copper.trace(["holes"], -1, landing, landing, pcie.DRILL / 2)
            router.add_path(board, copper, net, laser[0], [base, landing])
            return (landing, length)
    return None


def usb2_copper(board, originals, array):
    import route_pcie as pcie

    host = pad_set(originals["U9001"])
    resistor = pad_set(originals[array])
    port = pad_set(originals["J402"])
    groups = {
        "host_to_array": ((host["AK9"], resistor["3"]), (host["AJ8"], resistor["1"])),
        "array_to_receptacle": ((resistor["4"], port["A6"]), (resistor["2"], port["A7"])),
        "receptacle_duplicate_contacts": ((port["A6"], port["B6"]), (port["A7"], port["B7"])),
    }
    state = {route_item_id(track) for track in board.GetTracks()}
    escaped = {}
    result = {}


    def launch(copper, pad, other):
        key = pcie.endpoint(pad)
        if key not in escaped:
            escaped[key] = staggered_launch(pcie, board, copper, pad, other)
        return escaped[key]

    with back_settings(.085, .11):
        copper = pcie.configure_geometry(board)
        for name, lanes in groups.items():
            if any(not a.GetNetCode() or a.GetNetCode() != b.GetNetCode() for a, b in lanes):
                raise ValueError(f"USB 2.0 net mismatch at {name}")
            starts = [launch(copper, a, b) for a, b in lanes]
            ends = [launch(copper, b, a) for a, b in lanes]
            if any(point is None for point in (*starts, *ends)):
                result[name] = {"status": "blocked_escape"}
                break
            a, b = (tuple(point for point, _ in end) for end in (starts, ends))
            necks = tuple((start[1], end[1]) for start, end in zip(starts, ends))
            nets = tuple(start.GetNet() for start, _ in lanes)
            layers = (pcb.In24_Cu, pcb.In26_Cu, pcb.In28_Cu, *pcie.LAYERS)
            routed = pcie.copper_pair(board, copper, a, b, nets, layers, necks)
            if routed is None:
                routed = pcie.same_layer_pair(board, copper, a, b, nets, layers, necks)
            if routed is None:
                routed = pcie.grid_pair(board, copper, a, b, nets, layers, necks)
            if not routed:
                result[name] = {"status": "blocked_trunk"}
                break
            result[name] = {"status": "copper", **routed, "xy_delta_mm": abs(routed["P_mm"] - routed["N_mm"]),
                            "endpoints": [[pcie.endpoint(a), pcie.endpoint(b)] for a, b in lanes]}
    complete = all(result.get(name, {}).get("status") == "copper" for name in groups)
    if not complete:
        for cross in list(board.GetTracks()):
            if route_item_id(cross) not in state:
                board.DeleteNative(cross)
    return {"completed": complete, "segments": result, "commit": complete}


def extend_host(board, *, source=EVIDENCE, placement=PLACEMENT):
    """Complete additional verified host nets on the already augmented board."""
    if any(zone.IsOnLayer(BACK) and zone.IsFilled() for zone in board.Zones()):
        raise ValueError("Extend host before filling back copper areas")
    data = json.loads(source.read_text(encoding="utf-8"))
    placed = json.loads(placement.read_text(encoding="utf-8"))
    items, array, added = extension_parts(board, data, placed)
    pcie_result = usb2_copper(board, items, array)
    host_parts = [*BASE_REFS.values(), *(v["board_reference"] for v in placed["added"].values()),
                  *(v["ref"] for v in added.values())]
    done, pending = connect_remaining_controls(board, [items[ref] for ref in host_parts])
    return {"usb2": pcie_result, "control_components": added,
            "new_control_connections": done, "control_connections_pending": pending}


def close_host_control(board, *, placement=PLACEMENT):
    """Add routed selector-side, reset, and pull-up connections on an extended board."""
    import route_pcie as pcie
    from audit_pcie import Connectivity, node

    if any(zone.IsOnLayer(BACK) and zone.IsFilled() for zone in board.Zones()):
        raise ValueError("Finish host control before filling back copper areas")
    by_ref = {f.GetReference(): pad_set(f) for f in board.GetFootprints()}
    support = json.loads(placement.read_text(encoding="utf-8"))["added"]
    reset_gate = support["U1104"]["board_reference"]
    reset_pull = support["R1141"]["board_reference"]
    requirements = [
        ("U9012", "14", "R9623", "1"), ("R9623", "2", reset_gate, "1"),
        ("U9011", "L11", reset_gate, "4"), (reset_gate, "4", reset_pull, "1"),
        ("U9012", "16", "R9624", "1"),
    ]
    for suffix, host_pin, retimer_pin, pull in (
        (0, "25", "C9", "R1122"), (1, "26", "E7", "R1123"), (2, "24", "A10", "R1124"),
    ):
        jumper = f"R{9620 + suffix}"
        requirements.extend([
            ("U9012", host_pin, jumper, "1"),
            ("U9011", retimer_pin, jumper, "2"),
            (jumper, "2", support[pull]["board_reference"], "1"),
        ])

    copper_graphs = defaultdict(Connectivity)
    layers = (pcb.F_Cu, *[getattr(pcb, f"In{i}_Cu") for i in range(1, 31)], BACK)
    for item in board.GetTracks():
        graph = copper_graphs[item.GetNetCode()]
        if isinstance(item, pcb.PCB_VIA):
            points = [node(layer, item.GetPosition()) for layer in layers if item.IsOnLayer(layer)]
            for point in points[1:]:
                graph.join(points[0], point)
        else:
            graph.join(node(item.GetLayer(), item.GetStart()), node(item.GetLayer(), item.GetEnd()))

    records = []
    available = {}
    with back_settings(.085, .11):
        copper = pcie.configure_geometry(board)
        for source, source_ball, destination, destination_ball in requirements:
            a, b = by_ref[source][source_ball], by_ref[destination][destination_ball]
            if not a.GetNetCode() or a.GetNetCode() != b.GetNetCode():
                raise ValueError(f"Host control source pin mismatch: {source}.{source_ball}")
            item = {"net": a.GetNetname(), "from": [source, source_ball],
                    "to": [destination, destination_ball]}
            graph = copper_graphs[a.GetNetCode()]
            pa, pb = (node(BACK, pad.GetPosition()) for pad in (a, b))
            if graph.find(pa) == graph.find(pb):
                records.append({**item, "status": "existing"})
                continue
            old = {route_item_id(track) for track in board.GetTracks()}
            pair = [(pad, target) for pad, target in ((a, b), (b, a))]
            points = []
            for pad, target in pair:
                key = pcie.endpoint(pad)
                launch = available.get(key)
                if launch is None:
                    launch = staggered_launch(pcie, board, copper, pad, target)
                points.append(launch)
            trunk = None
            if all(points):
                start, end = (value[0] for value in points)
                for layer in (pcb.In22_Cu, pcb.In20_Cu, pcb.In28_Cu, pcb.In18_Cu):
                    trunk = next((path for path in pcie.geometry_options(start, end)
                                  if router.path_clear(copper, layer, a.GetNetCode(), path)), None)
                    if trunk:
                        router.add_path(board, copper, a.GetNet(), layer, trunk)
                        graph.join(pa, pb)
                        for (pad, _), launch in zip(pair, points):
                            available[pcie.endpoint(pad)] = launch
                        records.append({**item, "status": "new", "layer": board.GetLayerName(layer)})
                        break
            if not trunk:
                for track in list(board.GetTracks()):
                    if route_item_id(track) not in old:
                        board.DeleteNative(track)
                copper = pcie.configure_geometry(board)
                records.append({**item, "status": "open"})
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gencad", type=Path)
    parser.add_argument("--board", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--placement-only", action="store_true")
    parser.add_argument("--extend", action="store_true")
    parser.add_argument("--control", action="store_true")
    parser.add_argument("--placement-record", type=Path, default=PLACEMENT)
    args = parser.parse_args()
    if args.gencad:
        EVIDENCE.write_text(json.dumps(evidence(args.gencad), indent=2) + "\n", encoding="utf-8")
    if args.board:
        if not args.candidate or args.candidate.name == CANONICAL or args.candidate.resolve() == args.board.resolve():
            parser.error("Candidate must differ from the input and canonical board")
        board = pcb.LoadBoard(str(args.board))
        if args.control:
            segments = close_host_control(board, placement=args.placement_record)
            status = {"segments": segments}
            output = (HERE / "HOST_TCP0_CONTROL.json" if args.candidate.resolve().parent == HERE
                      else args.candidate.with_suffix(".host-control.json"))
            print("Host control: ", {state: sum(s["status"] == state for s in segments)
                                      for state in ("existing", "new", "open")})
        elif args.extend:
            status = extend_host(board, placement=args.placement_record)
            output = HERE / "HOST_TCP0_EXTENSION.json"
            print(f'USB2 copper complete {status["usb2"]["completed"]}; added '
                  f'{len(status["new_control_connections"])} low-speed connections')
        else:
            status = augment_host(board, add_copper=not args.placement_only)
            output = PLACEMENT
            print(f'Placed {len(status["added"])} reference parts; routed {len(status["low_speed_connections"])} low-speed connections')
        pcb.SaveBoard(str(args.candidate), board)
        output.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
