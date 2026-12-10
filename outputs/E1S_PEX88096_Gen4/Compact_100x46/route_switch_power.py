"""Build a placement candidate for the two verified PEX88096 AIC regulators."""

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import sys

import pcbnew as pcb


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Compact_100x40"))
import route_switch as switch


SOURCE = HERE.parents[2] / "work/PEX88096_AIC_import/PEX88096_probe.kicad_pcb"
TOP, BACK = pcb.F_Cu, pcb.B_Cu
MM = pcb.ToMM
VEC = switch.pcie.geometry.vector
DIGITAL_RAILS = ("P0V9", "P1V8")
ANALOG_RAILS = ("P0V9A", "P1V8A")
FIXED_PARTS = {
    "PL4": (BACK, (92.94, 32.65), .4, "1", (82.35, 35.55)),
    "PL3": (BACK, (95.99, 21.35), 1.5, "1", (97.05, 12.1)),
    "PU2": (BACK, (82.35, 35.55), 4.5, "8", (92.55, 32.6)),
    "PU1": (BACK, (97.05, 12.1), 3.1, "11", (95.35, 20.15)),
}
PART_VALUES = {
    "PU1": "TPS54821RHLR", "PU2": "TPS543C20RVFR",
    "PL1": "IHLP1616BZERR22M01 0.22 µH", "PL2": "IHLP1616BZERR22M01 0.22 µH",
    "PL3": "IHLP2525CZER2R2M01 2.2 µH", "PL4": "IHLP5050FDERR47M01 0.47 µH",
    "PL5": "YI453215U121-8R0T", "PL6": "YI453215U121-8R0T", "PL7": "YI453215U121-8R0T",
    "PC4": "GRM188R61A106KE69D 10 µF 10 V", "PC10": "GRM188R61A106KE69D 10 µF 10 V",
    "PC5": "GRM155R71H183KA12D 18 nF", "PC15": "GRM155R71H183KA12D 18 nF",
    "PC6": "16SVPF270M 270 µF 16 V", "PC12": "GRM155R61E105KA12D 1 µF 25 V",
    "PC13": "GRM1555C1H120JA01D 12 pF", "PC16": "GRM155R71H102KA01D 1 nF 50 V",
    "PR1": "RC0402FR-07100KL 100 kΩ", "PR2": "RC0402FR-0751K1L 51.1 kΩ",
    "PR3": "RC0402FR-0740K2L 40.2 kΩ", "PR4": "RC0402FR-0751K1L 51.1 kΩ",
    "PR5": "RC0402FR-0740K2L 40.2 kΩ", "PR6": "0402WGF1873TCE 187 kΩ",
    "PR9": "RC0402FR-0710KL 10 kΩ", "PR10": "RC0402FR-0710KL 10 kΩ (AIC DNP)",
    "PR11": "RC0402FR-071RL 1 Ω", "PR12": "RC0402FR-0710KL 10 kΩ", "PR13": "RC0402FR-070RL 0 Ω",
    "PR14": "RC0402FR-071RL 1 Ω", "PR15": "RC0402FR-071RL 1 Ω", "PR16": "RC0402FR-071RL 1 Ω",
    "PR17": "RC0402FR-0720KL 20 kΩ", "PR18": "RC0402FR-0710KL 10 kΩ",
}
PART_VALUES.update({f"PC{n}": "GRM31CR61E226KE15L 22 µF 25 V" for n in
                    (1, 2, 7, 8, 18, 19, 25, 26, 27, 28, 31, 32, 34, 35)})
PART_VALUES.update({f"PC{n}": "GRM155R71C104KA88D 100 nF 16 V" for n in (3, 9, 11, 14)})
PART_VALUES.update({f"PC{n}": "CC0402KRX7R7BB104 100 nF 16 V" for n in (20, 29, 30, 33, 36)})
PART_VALUES.update({f"PC{n}": "2R5SVPT560M 560 µF 2.5 V" for n in (17, 21, 22, 23, 24)})
POWER_CHIP_18 = ("PC1", "PC2", "PC3", "PC4", "PC5", "PC11", "PC13", "PC15", "PR1", "PR9",
                 "PR10", "PR17", "PR18", "PL1")
POWER_CHIP_09 = ("PC7", "PC8", "PC9", "PC10", "PC12", "PC14", "PC16", "PR2", "PR3", "PR4",
                 "PR5", "PR6", "PR11", "PR12", "PR14", "PR15", "PR16", "PL2")
POLYMER = ("PC6", "PC17", "PC21", "PC22", "PC23", "PC24")
ANALOG = ("PL5", "PL6", "PL7", "PC31", "PC32", "PC33", "PC34", "PC35", "PC36")


def position(item):
    return switch.pcie.geometry.xy(item.GetPosition())


def bounds(item):
    shape = item.GetCourtyard(item.GetLayer())
    box = shape.BBox() if shape.OutlineCount() else item.GetBoundingBox(False, False)
    return box_mm(box)


def box_mm(box):
    return tuple(map(MM, (box.GetLeft(), box.GetTop(), box.GetRight(), box.GetBottom())))


def obstacle_free(box, outline, obstacles, minimum_edge=.25):
    if (box[0] < outline[0] + minimum_edge or box[1] < outline[1] + minimum_edge
            or box[2] > outline[2] - minimum_edge or box[3] > outline[3] - minimum_edge):
        return False
    return all(not switch.overlap(box, other) for other in obstacles.values())


def offsets(radius):
    # Include the precise preferred coordinate before sampling 0.3 mm increments.
    scale = .3
    size = math.ceil(radius / scale)
    return sorted(((x * scale, y * scale) for x in range(-size, size + 1) for y in range(-size, size + 1)
                   if math.hypot(x * scale, y * scale) <= radius + 1e-9), key=lambda xy: math.hypot(*xy))


def track_obstacles(board, reserved):
    """Index exposed copper and holes on both sides before moving new footprints."""
    geometry = switch.pcie.geometry
    traces = {TOP: defaultdict(list), BACK: defaultdict(list)}
    for footprint in board.GetFootprints():
        for index, pad in enumerate(footprint.Pads()):
            if pad.GetAttribute() in (pcb.PAD_ATTRIB_PTH, pcb.PAD_ATTRIB_NPTH):
                label = footprint.GetReference() + "_hole_" + str(index)
                other = BACK if footprint.GetLayer() == TOP else TOP
                reserved[other][label] = box_mm(pad.GetBoundingBox())
    for track in board.GetTracks():
        for layer in (TOP, BACK):
            if not track.IsOnLayer(layer):
                continue
            if isinstance(track, pcb.PCB_VIA):
                a = b = position(track)
                margin = MM(track.GetWidth(layer)) / 2 + .145
            else:
                a, b = (geometry.xy(value) for value in (track.GetStart(), track.GetEnd()))
                margin = MM(track.GetWidth()) / 2 + .145
            for cell in geometry.Copper.bins(geometry.bounds(a, b, margin)):
                traces[layer][cell].append((a, b, margin))
    return traces


def surface_copper_clear(pads, center, traces):
    geometry = switch.pcie.geometry
    x, y = center
    for left, top, right, bottom in pads:
        box = (left+x, top+y, right+x, bottom+y)
        for cell in geometry.Copper.bins(box):
            for a, b, margin in traces[cell]:
                if geometry.touches_box(a, b, (box[0]-margin, box[1]-margin, box[2]+margin, box[3]+margin)):
                    return False
    return True


def find_footprint(original, side, anchor, radius, facing, outline, obstacles, traces):
    foot = pcb.FOOTPRINT(original)
    foot.SetPosition(VEC((0, 0)))
    if foot.GetLayer() != side:
        foot.Flip(VEC((0, 0)), pcb.FLIP_DIRECTION_LEFT_RIGHT)
    options = []
    search = offsets(radius)
    for angle in (0, 90, 180, 270):
        foot.SetOrientationDegrees(angle)
        a, b, c, d = bounds(foot)
        ref = original.GetReference()
        terminal_boxes = [box_mm(pad.GetBoundingBox()) for pad in foot.Pads()]
        edge_opt = ref in ("PL4", "PC23", "PC24")
        clearance = {"PL4": .15, "PC23": .075, "PC24": .075}.get(ref, .25)
        if edge_opt:
            copper_box = tuple(function(values) for function, values in zip((min, min, max, max), zip(*terminal_boxes)))
        aim = position(next((pad for pad in foot.Pads() if pad.GetNumber() == facing[0]), foot))
        for dx, dy in search:
            x, y = anchor[0] + dx, anchor[1] + dy
            if not obstacle_free((x+a, y+b, x+c, y+d), outline, obstacles, minimum_edge=clearance):
                continue
            if edge_opt:
                left, top, right, bottom = copper_box
                if not obstacle_free((x+left, y+top, x+right, y+bottom), outline, {}, minimum_edge=.425):
                    continue
            if not surface_copper_clear(terminal_boxes, (x, y), traces):
                continue
            cost = math.hypot(dx, dy)
            if facing[1] is not None:
                cost += .8 * (math.dist((x + aim[0], y + aim[1]), facing[1]) - math.dist((x, y), facing[1]))
            options.append((cost, (x, y), angle))
            break
    if not options:
        return None
    _, at, angle = min(options)
    foot.SetPosition(VEC(at))
    foot.SetOrientationDegrees(angle)
    return foot


def normalized_source_nets(foot):
    """Transfer Altium's one connected duplicate pad to all same-number terminals."""
    mapping = defaultdict(set)
    for pad in foot.Pads():
        if pad.GetNetname():
            mapping[pad.GetNumber()].add(pad.GetNetname())
    if any(len(names) != 1 for names in mapping.values()):
        raise ValueError(f"Conflicting source pad numbers on {foot.GetReference()}")
    return {pin: next(iter(names)) for pin, names in mapping.items()}


def rules(reference, baseline, outline):
    regulator18 = position(baseline["PU1"]) if "PU1" in baseline else FIXED_PARTS["PU1"][1]
    regulator09 = position(baseline["PU2"]) if "PU2" in baseline else FIXED_PARTS["PU2"][1]
    face09 = baseline["PU2"].GetLayer() if "PU2" in baseline else BACK
    face18 = baseline["PU1"].GetLayer() if "PU1" in baseline else BACK
    if reference == "PL4":
        return (FIXED_PARTS[reference], (TOP, (90.15, 1.35), 2.1, "1", (78.35, -2.45)))
    if reference == "PL3":
        return (FIXED_PARTS[reference], (TOP, (93.45, 2.1), 3.0, "1", (86.45, -2.65)))
    if reference == "PU2" and "PL4" in baseline and baseline["PL4"].GetLayer() == TOP:
        return ((TOP, (78.25, -2.45), 4.5, "8", position(baseline["PL4"])),)
    if reference == "PU1" and "PL3" in baseline and baseline["PL3"].GetLayer() == TOP:
        return ((TOP, (86.45, -2.65), 3.5, "11", position(baseline["PL3"])),)
    if reference in FIXED_PARTS:
        return (FIXED_PARTS[reference],)
    if reference in POWER_CHIP_18:
        dist = 5 if reference in ("PC3", "PC4", "PC11", "PC13", "PR1", "PR9") else 10
        return ((face18, regulator18, dist, "1", None),)
    if reference in POWER_CHIP_09:
        if reference == "PL2" and face09 == BACK:
            return ((BACK, (71.35, 36.55), 4.5, "2", regulator09),)
        dist = 7 if reference in ("PC9", "PC10", "PC12", "PC14", "PR2", "PR3", "PR6", "PR11") else 11
        return ((face09, regulator09, dist, "1", None),)
    y_top = outline[1] + 4.2
    if reference == "PR13":
        return ((BACK, (97, 25), 8, "1", regulator09),)
    if reference in ANALOG:
        near = (20 + 3 * (int(reference[2:]) % 6), y_top)
        return ((BACK, near, 8, "1", None), (TOP, (49, 4), 9, "1", None))
    if reference in ("PC23", "PC24"):
        x = 11.8 if reference == "PC23" else 21.0
        return ((TOP, (x, -2.3), 1.8, "1", None), (BACK, (50.0, y_top), 9, "1", None))
    if reference in POLYMER:
        group = {
            "PC6": (68, y_top), "PC17": (61.5, y_top), "PC21": (69.5, 35.9),
            "PC22": (84.5, y_top),
        }
        return ((BACK, group[reference], 11, "1", None), (TOP, group[reference], 11, "1", None),
                (BACK, (50.0, y_top), 7, "1", None), (TOP, (38.0, y_top), 7, "1", None))
    if int(reference[2:]) <= 20:
        return ((BACK, (96, 23.9), 8.5, "1", None), (TOP, (94, 3), 6, "1", None))
    return ((BACK, (85, 34), 12, "1", None), (BACK, (43, y_top), 11, "1", None),
            (TOP, (31.5, 7.77), 4.0, "1", None))


def select_order():
    tight = ("PC9", "PC12", "PC14", "PR11", "PC10", "PC11", "PC3", "PC4", "PL2", "PL1", "PC7",
             "PC8", "PC1", "PC2", "PC16", "PR14", "PR6", "PR2", "PR3", "PR4", "PR5")
    primary = (*FIXED_PARTS, *tight, *POLYMER, *ANALOG)
    return (*primary, *sorted(PART_VALUES.keys() - set(primary)))


def control_links(groups, terminals):
    names = {"P1V8_RT", "P1V8_FB", "P1V8_COMP", "P1V8_COMP_R", "P1V8_SS", "P1V8_PG",
             "P0V9_EN", "P0V9_PG", "P0V9_RSP", "P0V9_RSN", "P0V9_VSEL", "P0V9_ILIM", "P0V9_SS",
             "P0V9_RT", "P0V9_RAMP"}
    pairs = []
    for net in sorted(names):
        endpoints = sorted(groups[net], key=lambda point: (not point[0].startswith("PU"), point))
        if len(endpoints) < 2:
            continue
        start, *rest = endpoints
        pairs.extend((start, end) for end in rest if end[0] in terminals)
    return pairs


def load_side_links(board, terminals):
    parts = {foot.GetReference(): foot for foot in board.GetFootprints()}
    terminals.update({ref: switch.pads(parts[ref]) for ref in ("U9002", "U9701", "U9702") if ref in parts})
    links = []
    for ref, pin, rail in (("U9702", "5", "P0V9"), ("U9701", "8", "P1V8")):
        signal = "/PEX/" + rail
        sink = terminals.get(ref, {}).get(pin)
        load_rail_pads = [pad for pad in terminals.get("U9002", {}).values() if pad.GetNetname() == signal]
        if sink is None or sink.GetNetname() != signal or not load_rail_pads:
            continue
        nearest = min(load_rail_pads, key=lambda pad: math.dist(position(pad), position(sink)))
        links.append(((ref, pin), ("U9002", nearest.GetNumber())))
    return links


def endpoint_distance(terminals, first, second):
    if first[0] not in terminals or second[0] not in terminals:
        return None
    return round(math.dist(position(terminals[first[0]][first[1]]), position(terminals[second[0]][second[1]])), 3)


def trial_host_relocations(board, reserved, outline):
    """Shift the two specified passives before the Thunderbolt pairs are routed."""
    parts = {foot.GetReference(): foot for foot in board.GetFootprints()}
    board.BuildConnectivity()
    connectivity = board.GetConnectivity()
    result = {}
    for ref, at in (("R9369", (84.8, 29.15)), ("R9374", (84.8, 30.15))):
        part = parts.get(ref)
        if part is None or part.GetLayer() != BACK:
            continue
        if any(any(isinstance(item, pcb.PCB_TRACK) for item in connectivity.GetConnectedItems(pad))
               for pad in part.Pads() if pad.GetNetCode() > 0):
            result[ref] = {"status": "retained connected Thunderbolt layout"}
            continue
        origin = position(part)
        part.SetPosition(VEC(at))
        proposed = bounds(part)
        others = {key: value for key, value in reserved[BACK].items() if key != ref}
        if obstacle_free(proposed, outline, others):
            reserved[BACK][ref] = proposed
            result[ref] = {"status": "moved before routing", "from_mm": origin, "to_mm": at}
        else:
            part.SetPosition(VEC(origin))
            result[ref] = {"status": "retained due to courtyard overlap"}
    return result


def apply(board, reference=SOURCE, *, route_controls=True, input_net="/PEX/REG_12V",
          aux_net="/PEX/SUPPORT_3V3", inner_layers=(pcb.In28_Cu, pcb.In26_Cu), relocate_host=False):
    """Place exact reference components and route low-current controls in memory."""
    if route_controls and any(zone.IsFilled() for zone in board.Zones()):
        raise ValueError("Route switch power controls before PCB zone fill")
    reference = Path(reference)
    aic_board = pcb.LoadBoard(str(reference))
    originals = {foot.GetReference(): foot for foot in aic_board.GetFootprints()}
    missing = PART_VALUES.keys() - originals.keys()
    if missing:
        raise ValueError("Missing source power footprints: " + ", ".join(sorted(missing)))
    netnames = {name: net for name, net in board.GetNetsByName().items()}
    outline = board.GetBoardEdgesBoundingBox()
    board_bounds = tuple(map(MM, (outline.GetLeft(), outline.GetTop(), outline.GetRight(), outline.GetBottom())))
    reserved = {side: {foot.GetReference(): bounds(foot) for foot in board.GetFootprints() if foot.GetLayer() == side}
                for side in (TOP, BACK)}
    host_changes = trial_host_relocations(board, reserved, board_bounds) if relocate_host else {}
    obstacles = track_obstacles(board, reserved)
    monitors = {"P12V": input_net, "P3V3": aux_net, "GND": "/GND"}
    placed, blocked, entries, terminals, groups = {}, {}, {}, {}, defaultdict(list)
    for ref in select_order():
        footprint = None
        angles = rules(ref, placed, board_bounds)
        for face, at, radius, pin, target in angles:
            footprint = find_footprint(originals[ref], face, at, radius, (pin, target), board_bounds, reserved[face],
                                       obstacles[face])
            if footprint is not None:
                break
        if footprint is None:
            blocked[ref] = {"part": PART_VALUES[ref], "source_courtyard_mm": bounds(originals[ref]),
                            "proposed_neighborhoods_mm": [candidate[1] for candidate in angles]}
            continue
        if any(ref in group for group in reserved.values()):
            raise ValueError(f"Reference collides with existing compact part {ref}")
        pinout = normalized_source_nets(originals[ref])
        footprint.SetValue(PART_VALUES[ref])
        footprint.Reference().SetVisible(False)
        footprint.Value().SetVisible(False)
        if ref == "PR10":
            footprint.SetAttributes(footprint.GetAttributes() | pcb.FP_DNP)
        board.Add(footprint)
        for pad in footprint.Pads():
            number = pad.GetNumber()
            original_signal = pinout.get(number)
            if original_signal is None:
                pad.SetNet(None)
                continue
            name = monitors.get(original_signal, "/PEX/" + original_signal)
            if name not in netnames:
                netnames[name] = pcb.NETINFO_ITEM(board, name)
                board.Add(netnames[name])
            pad.SetNet(netnames[name])
        for pin, signal in pinout.items():
            groups[signal].append((ref, pin))
        placed[ref] = footprint
        terminals[ref] = switch.pads(footprint)
        reserved[face][ref] = bounds(footprint)
        entries[ref] = {"part": PART_VALUES[ref], "side": board.GetLayerName(face), "position_mm": position(footprint),
                        "orientation_deg": footprint.GetOrientationDegrees(), "courtyard_mm": bounds(footprint),
                        "reference_nets": pinout}

    links = control_links(groups, terminals) + load_side_links(board, terminals)
    copper, pending = switch.copper_routes(board, terminals, links, inner_layers) if route_controls else ([], [])
    placement = {ref: endpoints for ref, endpoints in sorted(groups.items())}
    return {
        "placed": entries, "blocked": blocked, "copper": copper, "pending": pending,
        "host_relocations": host_changes,
        "source": {"board": reference.name, "schematic": "PEX88096_AIC_GEN4_10SLIMSAS_EVM/POWER.schdoc"},
        "layer_assignment_for_high_current_rails": None,
        "rail_to_placed_endpoints": {rail: placement.get(rail, []) for rail in (*DIGITAL_RAILS, *ANALOG_RAILS, "P12V", "P3V3")},
        "sense_point": "The routing candidate includes U9702.5 to a nearby /PEX/P0V9 BGA ball where clearance "
                       "allows. The silicon-side quiet sense location and transient response still require validation.",
        "component_center_distance_mm": {
            "0.9 V SW to L": endpoint_distance(terminals, ("PU2", "8"), ("PL4", "1")),
            "1.8 V SW to L": endpoint_distance(terminals, ("PU1", "11"), ("PL3", "1")),
            "0.9 V mandatory input bypass": endpoint_distance(terminals, ("PU2", "21"), ("PC9", "2")),
        },
        "sequencing": "PU1.14 PGOOD pulls PU2.33 EN low via PR13; PU2 EN has an internal BP pull-up. "
                      "PR10 is DNP in the source. Verify deassertion timing with the 1.8-V rail under load.",
        "regulator_datasheets": ["https://www.ti.com/lit/ds/symlink/tps543c20.pdf",
                                "https://www.ti.com/lit/ds/symlink/tps54821.pdf"],
        "open_power_work": [
            "Validate switch high-frequency VIN, SW and return loops before routing heavy copper.",
            "Connect and size the 12-V regulated input branch, both complete output paths, Kelvin sense, and analog islands.",
            "Fan out every valid VDD and VSS ball into a checked regulator/ground distribution, and verify bypass and stability.",
            "At 37.427 A, an 18-mV total P0V9 budget is only 0.481 mΩ including the hot return and all vias.",
            "The 45-mm, 15-mm-wide 1-oz example conductor alone is ~1.44 mΩ at 20 °C.",
        ],
        "brings_up_rails": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--reference", type=Path, default=SOURCE)
    parser.add_argument("--placement-only", action="store_true")
    parser.add_argument("--trial-host-relocations", action="store_true")
    args = parser.parse_args()
    if args.board.resolve() == args.candidate.resolve() or args.candidate.parent.resolve() == HERE:
        parser.error("Use a separate workspace candidate path")
    board = pcb.LoadBoard(str(args.board))
    result = apply(board, args.reference, route_controls=not args.placement_only,
                   relocate_host=args.trial_host_relocations)
    if not pcb.SaveBoard(str(args.candidate), board):
        raise RuntimeError(f"Failed saving {args.candidate}")
    result["native_connectivity"] = switch.verify(pcb.LoadBoard(str(args.candidate)), result)
    args.candidate.with_suffix(".power.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print({"placed": len(result["placed"]), "blocked": list(result["blocked"]), "routed": len(result["copper"]),
           "connected": result["native_connectivity"]})


if __name__ == "__main__":
    main()
