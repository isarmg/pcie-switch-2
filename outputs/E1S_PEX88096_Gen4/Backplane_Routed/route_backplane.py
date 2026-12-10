"""Build the backplane PCB from the KiCad XML netlist and cable contact map."""

from collections import defaultdict
import argparse
import csv
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import pcbnew as pcb


ROOT = Path(__file__).resolve().parent
PROJECT = "Backplane_Routed"
KICAD = Path(pcb.__file__).resolve().parents[4] / "share" / "kicad" / "footprints"
if not KICAD.exists():
    KICAD = Path("C:/Program Files/KiCad/10.0/share/kicad/footprints")
LEFT, TOP, RIGHT, BOTTOM = 10, 10, 350, 132
SIGNAL_WIDTH = 0.13
SIGNAL_GAP = 0.15
PAIR_OFFSET = (SIGNAL_WIDTH + SIGNAL_GAP) / 2
VIA_DRILL, VIA_DIAMETER = 0.20, 0.45
SIGNAL_LAYERS = (pcb.In2_Cu, pcb.In4_Cu, pcb.In6_Cu, pcb.In8_Cu)


def xy(point):
    return tuple(round(pcb.ToMM(value), 6) for value in (point.x, point.y))


def vector(x, y):
    return pcb.VECTOR2I(int(pcb.FromMM(x)), int(pcb.FromMM(y)))


def cell(group):
    return LEFT + 22 + 54 * group


def slot_origin(slot):
    center = cell((slot - 1) // 2)
    return (center, 64) if slot % 2 else (center + 23, 91)


# Each group has a local placement grid. SMD power parts sit at the opposite
# end of the connector from the high-speed escape and low-speed parts.
SLOT_PARTS = {
    "J1": (0, 0, 180),
    "U1": (15, 0, 180), "U2": (13, 8, 0),
    "U3": (1.5, 10, 0), "U4": (20.5, -6.5, 180),
    "C1": (10, -5, 90), "C2": (9.3, 6.35, 90), "C3": (15, 3.6, 90),
    "C4": (10, 15.5, 0), "C5": (15, -4, 90), "C6": (8.3, 9, 0),
    "C7": (-2.8, 10, 90), "C8": (21, -10.5, 0),
    "D1": (1, 15.5, 90),
    "R1": (7, 12, 0), "R2": (10, 12, 0), "R3": (13, 12, 0),
    "R4": (4, 15.5, 0), "R5": (12.5, 4.5, 180), "R6": (20, -1.5, 180),
    "R7": (10, -8, 0), "R8": (10, -11, 0), "R9": (14, -10, 0),
    "R10": (5, 5, 0), "R11": (2, 5, 0), "R12": (0, 7, 0),
    "R13": (-1, 5, 0), "R14": (5, -5, 0), "R15": (1, 19, 0),
    "R16": (17, -9.5, 0), "R17": (-6, 14, 90), "R18": (-6, 17, 90),
}
OPTIONAL_SMBUS_PLACEMENT = {
    **{f"R{100 * slot + 17}": (5.6, 7.7, 90) for slot in (1, 3, 5, 7, 9, 11)},
    **{f"R{100 * slot + 18}": (-3.5, 5.5, 90) for slot in (1, 5, 7, 11)},
}
ROOT_PARTS = {
    "JP1": (22, 122, 90), "F1": (38, 114, 0),
    "JP2": (193, 122, 90), "F2": (209, 122, 0),
    "U1": (55, 114, 180), "L1": (61, 114, 0),
    "C1": (51.4, 114, 90), "C2": (51.4, 119, 90),
    "C3": (66, 112, 90), "C4": (66, 118, 90),
    "C5": (55, 118, 0), "R1": (60, 119, 0),
    "U2": (80, 111, 0), "U4": (85, 111, 0),
    "R2": (77, 115, 0), "R3": (80, 115, 0), "R4": (83, 115, 0),
    "C6": (81, 107.5, 0), "C7": (88, 114, 0),
    "U3": (226, 111, 0), "U5": (231, 111, 0),
    "R6": (220, 115, 0), "R7": (223, 115, 0), "R8": (226, 115, 0),
    "R9": (229, 115, 0), "C8": (221, 111, 0), "C9": (234, 114, 0),
}


def placement(ref):
    if ref.startswith("JH"):
        return cell(int(ref[2:]) - 1), 32, 0
    stem, suffix = re.fullmatch(r"([A-Z]+)(\d+)", ref).groups()
    slot, local = divmod(int(suffix), 100)
    if not slot:
        return ROOT_PARTS[ref]
    x, y = slot_origin(slot)
    dx, dy, angle = OPTIONAL_SMBUS_PLACEMENT.get(ref, SLOT_PARTS[f"{stem}{local}"])
    if slot % 2 and stem == "U" and local == 1:
        dx -= 0.25  # Clearance from the second row's In6 data lanes.
    return x + dx, y + dy, angle


def load_components(board, xml):
    components = {}
    pads = defaultdict(list)
    for comp in xml.findall("./components/comp"):
        ref = comp.attrib["ref"]
        lib, name = comp.findtext("footprint").split(":", 1)
        library = ROOT if lib == "E1S_Port" else KICAD
        f = pcb.FootprintLoad(str(library / f"{lib}.pretty"), name)
        if f is None:
            raise ValueError(f"Cannot load {lib}:{name} for {ref}")
        f.SetFPID(pcb.LIB_ID(lib, name))
        f.SetReference(ref)
        f.SetValue(comp.findtext("value"))
        f.SetDNP(comp.find("./property[@name='dnp']") is not None)
        for field_name, field_id in (("Datasheet", pcb.FIELD_T_DATASHEET),
                                     ("Description", pcb.FIELD_T_DESCRIPTION)):
            field = f.GetField(field_id)
            field.SetText(comp.findtext("./fields/field[@name='" + field_name + "']") or "")
        x, y, angle = placement(ref)
        f.SetOrientationDegrees(angle)
        f.SetPosition(vector(x, y))
        f.Value().SetVisible(False)
        if ref.startswith(("JH", "JP")) or re.fullmatch(r"J\d+01", ref):
            f.Reference().SetPosition(vector(x, y + 6))
        else:
            f.Reference().SetVisible(False)
        path = pcb.KIID_PATH()
        stamp = comp.findtext("tstamps").split()[0]
        for item in (comp.find("sheetpath").attrib["tstamps"] + "/" + stamp).split("/"):
            if item:
                path.push_back(pcb.KIID(item))
        f.SetPath(path)
        board.Add(f)
        components[ref] = f
        for pad in f.Pads():
            pads[ref, pad.GetNumber()].append(pad)
    objects = {}
    for member in xml.findall("./nets/net"):
        name = member.attrib["name"]
        net = pcb.NETINFO_ITEM(board, name)
        board.Add(net)
        objects[name] = net
        for node in member.findall("node"):
            key = node.get("ref"), node.get("pin")
            if not pads[key]:
                raise ValueError(f"Missing pad {key} on {name}")
            for pad in pads[key]:
                pad.SetNet(net)
    return components, pads, objects


def outline(board):
    corners = [(LEFT, TOP), (RIGHT, TOP), (RIGHT, BOTTOM), (LEFT, BOTTOM)]
    for a, b in zip(corners, corners[1:] + corners[:1]):
        line = pcb.PCB_SHAPE(board)
        line.SetShape(pcb.SHAPE_T_SEGMENT)
        line.SetStart(vector(*a))
        line.SetEnd(vector(*b))
        line.SetLayer(pcb.Edge_Cuts)
        line.SetWidth(pcb.FromMM(0.05))
        board.Add(line)


def add_track(board, net, layer, width, a, b):
    if a == b:
        return 0.0
    item = pcb.PCB_TRACK(board)
    item.SetLayer(layer)
    item.SetWidth(pcb.FromMM(width))
    item.SetStart(vector(*a))
    item.SetEnd(vector(*b))
    item.SetNet(net)
    board.Add(item)
    return math.dist(a, b)


def run(board, net, layer, points, width=SIGNAL_WIDTH):
    return sum(add_track(board, net, layer, width, a, b) for a, b in zip(points, points[1:]))


def via(board, net, point, drill=VIA_DRILL, width=VIA_DIAMETER):
    item = pcb.PCB_VIA(board)
    item.SetViaType(pcb.VIATYPE_THROUGH)
    item.SetPosition(vector(*point))
    item.SetWidth(pcb.FromMM(width))
    item.SetDrill(pcb.FromMM(drill))
    item.SetLayerPair(pcb.F_Cu, pcb.B_Cu)
    item.SetNet(net)
    board.Add(item)


def shifted(points, offset):
    """Offset a path with mitered joins and unchanged ends' normals."""
    normals = []
    for a, b in zip(points, points[1:]):
        length = math.dist(a, b)
        normals.append(((b[1] - a[1]) / length, (a[0] - b[0]) / length))
    for i, (x, y) in enumerate(points):
        u = normals[max(0, i - 1)]
        v = normals[min(i, len(normals) - 1)]
        scale = offset / (1 + u[0] * v[0] + u[1] * v[1])
        yield (x + (u[0] + v[0]) * scale, y + (u[1] + v[1]) * scale)


def centerline(x0, y0, x1, y1, corner):
    if abs(x0 - x1) < 0.001:
        return [(x0, y0), (x1, y1)]
    return [(x0, y0), (x0, corner), (x1, corner + abs(x1 - x0)), (x1, y1)]


def signal_pairs(board, pads, nets):
    by_net = {net.GetNetCode(): [] for net in nets.values()}
    for (ref, _), bank in pads.items():
        for pad in bank:
            if pad.GetNetCode() > 0:
                by_net[pad.GetNetCode()].append((ref, pad))
    with (ROOT / "HARNESS_SLOT_MAP.csv").open(encoding="utf-8", newline="") as source:
        mapping = list(csv.DictReader(source))
    group_numbers = {name: i + 1 for i, name in enumerate(("CN1", "CN3", "CN2", "CN4", "CN5", "CN7"))}
    groups = defaultdict(dict)
    for row in mapping:
        role = row["backplane_net"].split("_", 1)[1]
        if not role.startswith(("SW_RX", "SW_TX_AC", "REFCLK")):
            continue
        slot = int(row["slot"])
        socket = f"JH{group_numbers[row['source']]}"
        start = pads[socket, row["backplane_contact"]][0]
        ends = by_net[start.GetNetCode()]
        target = next(pad for ref, pad in ends if ref == f"J{100 * slot + 1}")
        groups[slot, role[:-2]][role[-1]] = start, target
    details = []
    for (slot, role), data in sorted(groups.items()):
        entry = [xy(data[pol][0].GetPosition()) for pol in ("P", "N")]
        exit = [xy(data[pol][1].GetPosition()) for pol in ("P", "N")]
        # The two contact rows escape in opposite directions.
        start_row = data["P"][0].GetNumber()[0]
        finish_row = data["P"][1].GetNumber()[0]
        a_y = entry[0][1] + (-1.45 if start_row == "A" else 1.45)
        b_y = exit[0][1] + (1.45 if finish_row == "A" else -1.45)
        a_x = sum(p[0] for p in entry) / 2
        b_x = sum(p[0] for p in exit) / 2
        clock = role == "REFCLK"
        half = (slot - 1) % 2
        crossover = (entry[0][0] > entry[1][0]) != (exit[0][0] > exit[1][0])
        if clock:
            layer = pcb.In10_Cu if half == 0 else pcb.In12_Cu
            cross_layer = pcb.In14_Cu
        else:
            layer = SIGNAL_LAYERS[2 * half + (start_row == "B")]
            cross_layer = pcb.In14_Cu if start_row == "A" else pcb.In16_Cu
        # Transverse displacement is monotone by lane across each group.
        # Starting the diagonals at a common Y keeps the bundles ordered.
        corner = 37.0 if half == 0 else 35.2
        initial = [(a_x, a_y + 0.8)]
        start_shift = 0.90 if start_row == "A" else 0
        if start_shift:
            initial.extend([(a_x, a_y + 2.0), (a_x + start_shift, a_y + 2.90)])
        end_shift = 0.90 if finish_row == "A" else 0
        b_terminal = b_y - (2.5 if crossover else 0.85)
        # Move around the opposite connector row's through-via columns.
        main_end = b_y - 5.7 if end_shift else b_terminal
        pair_path = initial[:-1] + centerline(initial[-1][0], initial[-1][1],
                                             b_x + end_shift, main_end, corner)
        if end_shift:
            pair_path.extend([(b_x + end_shift, main_end + 0.6),
                              (b_x, main_end + 1.5), (b_x, b_terminal)])
        lengths = {}
        for index, pol in enumerate(("P", "N")):
            start, target = data[pol]
            net = start.GetNet()
            launch = (entry[index][0], a_y)
            receive = (exit[index][0], b_y)
            length = run(board, net, pcb.F_Cu, [entry[index], launch])
            length += run(board, net, pcb.F_Cu, [receive, exit[index]])
            via(board, net, launch)
            via(board, net, receive)
            direction = 1 if entry[index][0] > a_x else -1
            middle = list(shifted(pair_path, direction * PAIR_OFFSET))
            length += run(board, net, layer, [launch, *middle])
            if crossover and pol == "P":
                transfer = (middle[-1][0] + direction * 0.45, middle[-1][1] + 0.45)
                length += run(board, net, layer, [middle[-1], transfer])
                via(board, net, transfer)
                length += run(board, net, cross_layer, [transfer, receive])
            else:
                length += run(board, net, layer, [middle[-1], receive])
            lengths[pol] = round(length, 4)
        details.append({
            "slot": slot, "pair": role, "layer": board.GetLayerName(layer),
            "crossover": crossover, "length_p_mm": lengths["P"],
            "length_n_mm": lengths["N"], "pair_skew_mm": round(abs(lengths["P"] - lengths["N"]), 4),
        })
    assert len(details) == 108
    return details


def label(board, text, point, size=1.3):
    item = pcb.PCB_TEXT(board)
    item.SetLayer(pcb.F_SilkS)
    item.SetPosition(vector(*point))
    item.SetText(text)
    item.SetTextSize(vector(size, size))
    item.SetTextThickness(pcb.FromMM(0.15))
    board.Add(item)


def build(signals_only=False):
    xml = ET.parse(ROOT / f"{PROJECT}.xml").getroot()
    board = pcb.BOARD()
    board.SetCopperLayerCount(22)
    board.GetDesignSettings().SetBoardThickness(pcb.FromMM(1.6))
    board.GetDesignSettings().m_MinClearance = pcb.FromMM(0.12)
    outline(board)
    components, pads, nets = load_components(board, xml)
    report = signal_pairs(board, pads, nets)
    construction = {"footprints": len(components), "net_count": len(nets),
                    "signal_pairs": len(report)}
    if not signals_only:
        from route_power import route_power
        from route_sideband import route_sideband

        construction["power"] = route_power(board, components, pads, nets)
        print("Power routing complete", flush=True)
        construction["sideband"] = route_sideband(board, components, pads, nets)
        print("Sideband routing complete", flush=True)
    label(board, "PEX88096 / 12 x E1.S / Gen4 layout", ((LEFT + RIGHT) / 2, 13.5), 1.8)
    for slot in range(1, 13):
        x, y = slot_origin(slot)
        label(board, f"E1.S {slot:02d}", (x - 1, y - 6.5))
    board.BuildConnectivity()
    project = ROOT / f"{PROJECT}.kicad_pro"
    settings = json.loads(project.read_text(encoding="utf-8"))
    try:
        if not pcb.SaveBoard(str(ROOT / f"{PROJECT}.kicad_pcb"), board):
            raise RuntimeError("PCB save failed")
    finally:
        settings["board"]["design_settings"]["rules"].update(
            min_clearance=0.12, min_through_hole_diameter=VIA_DRILL,
            min_track_width=0.12, min_via_diameter=VIA_DIAMETER,
        )
        settings["net_settings"]["classes"][0].update(
            clearance=0.12, diff_pair_gap=SIGNAL_GAP, diff_pair_via_gap=SIGNAL_GAP,
            diff_pair_width=SIGNAL_WIDTH,
        )
        project.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (ROOT / "PAIR_GEOMETRY.csv").open("w", encoding="utf-8", newline="") as file:
        w = csv.DictWriter(file, fieldnames=report[0])
        w.writeheader()
        w.writerows(report)
    construction["tracks_and_vias"] = len(list(board.GetTracks()))
    (ROOT / "LAYOUT_BUILD.json").write_text(json.dumps(construction, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
    print({key: value for key, value in construction.items() if key not in {"power", "sideband"}})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--signals-only", action="store_true", help="Build an intermediate signal-routing board")
    build(parser.parse_args().signals_only)
