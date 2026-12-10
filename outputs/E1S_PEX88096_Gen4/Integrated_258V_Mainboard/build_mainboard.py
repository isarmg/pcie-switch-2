"""Integrate the 258V and PEX88096 on the same PCB as the twelve E1.S slots."""

import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import re
import sys

import pcbnew as p


HERE = Path(__file__).resolve().parent
BASE = HERE.parent
BACKPLANE = BASE / "Backplane_Routed"
PROJECT = "Integrated_258V_Mainboard"
STOCK = Path("C:/Program Files/KiCad/10.0/share/kicad/footprints")
sys.path.insert(0, str(BACKPLANE))
import route_backplane as common
import route_sideband as sideband


F, B = p.F_Cu, p.B_Cu
XMIN, XMAX, YMIN, YMAX = 10, 350, -82, 132
USB_CENTERS = (338.0, 322.0)
SIGNAL_LAYERS = tuple(getattr(p, f"In{i}_Cu") for i in range(2, 23, 2))
vec, xy = common.vector, common.xy


def read_csv(source):
    with source.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def ensure_net(board, names, name):
    if name not in names:
        names[name] = p.NETINFO_ITEM(board, name)
        board.Add(names[name])
    return names[name]


def add_footprint(board, library, name, ref, value, x, y, angle=0):
    location = HERE / f"{library}.pretty"
    if not location.exists():
        location = STOCK / f"{library}.pretty"
    item = p.FootprintLoad(str(location), name)
    if item is None:
        raise RuntimeError(f"Cannot load {library}:{name}")
    item.SetFPID(p.LIB_ID(library, name))
    item.SetReference(ref)
    item.SetValue(value)
    board.Add(item)
    item.Flip(vec(0, 0), p.FLIP_DIRECTION_LEFT_RIGHT)
    item.SetOrientationDegrees(angle)
    item.SetPosition(vec(x, y))
    item.Value().SetVisible(False)
    item.Reference().SetVisible(False)
    return item


def pad_map(footprint):
    return {q.GetNumber(): q for q in footprint.Pads()}


def reverse_label(board, text, center, size=1.55):
    label = p.PCB_TEXT(board)
    label.SetText(text)
    label.SetLayer(p.B_SilkS)
    label.SetMirrored(True)
    label.SetPosition(vec(*center))
    label.SetTextSize(vec(size, size))
    label.SetTextThickness(p.FromMM(.19))
    board.Add(label)


def enclose(board):
    for drawing in list(board.GetDrawings()):
        if drawing.GetLayer() == p.Edge_Cuts:
            board.Remove(drawing)
        elif isinstance(drawing, p.PCB_TEXT) and "Gen4 layout" in drawing.GetText():
            drawing.SetText("INTEGRATED 258V / PEX88096 / 12 x E1.S")
    corners = [(XMIN, YMIN)]
    for x in sorted(USB_CENTERS):
        corners += [(x - 4.7, YMIN), (x - 4.7, YMIN + 5.48),
                    (x + 4.7, YMIN + 5.48), (x + 4.7, YMIN)]
    corners += [(XMAX, YMIN), (XMAX, YMAX), (XMIN, YMAX)]
    for a, b in zip(corners, corners[1:] + corners[:1]):
        edge = p.PCB_SHAPE(board)
        edge.SetShape(p.SHAPE_T_SEGMENT)
        edge.SetLayer(p.Edge_Cuts)
        edge.SetWidth(p.FromMM(.05))
        edge.SetStart(vec(*a))
        edge.SetEnd(vec(*b))
        board.Add(edge)


def pcb_records(text):
    """Read top-level records of KiCad's indented native board format."""
    nodes = list(re.finditer(r"(?m)^\t\(([a-z_][a-z_0-9]*)\b", text))
    tail = text.rfind("\n)")
    for first, last in zip(nodes, [*nodes[1:], None]):
        yield first.group(1), text[first.start():last.start() if last else tail].rstrip()


def slot_copper(source, map_rows):
    """Preserve actual SSD-side copper and clip the original cable launch pads."""
    records = list(pcb_records(source))
    vias = defaultdict(list)
    net_name = re.compile(r'\(net "([^"]+)"\)')
    for kind, raw in records:
        if kind != "via":
            continue
        name = net_name.search(raw)
        point = re.search(r"\(at ([-.0-9]+) ([-.0-9]+)\)", raw)
        if name and point:
            vias[name.group(1)].append(tuple(map(float, point.groups())))
    by_suffix = {name.rsplit("/", 1)[-1]: name for name in vias}
    groups = {key: i + 1 for i, key in enumerate(("CN1", "CN3", "CN2", "CN4", "CN5", "CN7"))}
    launches = {}
    for row in map_rows:
        if row["switch_direction"] not in {"RX", "TX"}:
            continue
        name = by_suffix[row["backplane_net"]]
        point = min(vias[name], key=lambda q: q[1])
        if point[1] > 35:
            raise ValueError(f"Original launch via missing on {name}")
        launches[f"JH{groups[row['source']]}", row["backplane_contact"]] = (name, point)
    active = {name for name, _ in launches.values()}
    preserved = []
    for kind, raw in records:
        if kind == "footprint" and re.search(r'\(property "Reference" "JH[1-6]"', raw):
            continue
        if kind.startswith("gr_") and '(layer "Edge.Cuts")' in raw:
            continue
        if kind == "segment" and '(layer "F.Cu")' in raw:
            name = net_name.search(raw)
            ends = re.findall(r"\((?:start|end) [-.0-9]+ ([-.0-9]+)\)", raw)
            if name and ends and min(map(float, ends)) < 34.001 and name.group(1) in active:
                continue
        if kind == "gr_text" and "Gen4 layout" in raw:
            raw = raw.replace("PEX88096 / 12 x E1.S / Gen4 layout", "INTEGRATED 258V / PEX88096 / 12 x E1.S")
        preserved.append((kind, raw))
    return preserved, launches


def emit_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def apply_bga_nets(board, names, cpu, switch, cpu_map, switch_rows):
    for pin, row in cpu_map["ball_map"].items():
        source = row["source_net"]
        if source in {"GND", "VSS"}:
            cpu[pin].SetNet(names["/GND"])
        elif source and source != "---":
            cpu[pin].SetNet(ensure_net(board, names, "/CPU/" + source))
    for row in switch_rows:
        source = row["pcb_net"]
        if source == "GND":
            switch[row["ball"]].SetNet(names["/GND"])
        elif source:
            switch[row["ball"]].SetNet(ensure_net(board, names, "/PEX/" + source))


def cap(board, ref, value, point):
    return pad_map(add_footprint(board, "Capacitor_SMD", "C_0402_1005Metric", ref, value, *point))


def make_uplink(board, names, cpu, switch, mapping, switch_pins):
    endpoints, table = [], []
    for lane in mapping["pcie_gen4_x4"]["lanes"]:
        index = lane["lane"]
        for direction, opposite, x, start_layer in (("tx", "RX", 217, 0), ("rx", "TX", 184, 4)):
            for polarity, dy in (("p", -.72), ("n", .72)):
                cpu_pin = lane[direction][polarity]["ball"]
                pex_pin = switch_pins[f"S0_{opposite}{index}{polarity.upper()}"]
                host, fabric = cpu[cpu_pin], switch[pex_pin]
                tx, rx = (host, fabric) if direction == "tx" else (fabric, host)
                reference = f"C{9000 + (0 if direction == 'tx' else 8) + index * 2 + (1 if polarity == 'p' else 2)}"
                parts = cap(board, reference, "220 nF" if direction == "tx" else "100 nF",
                            (x, -65 + 5.8 * index + dy))
                label = f"/UPSTREAM/HOST_{direction.upper()}{index}_{polarity.upper()}"
                entrance = ensure_net(board, names, label + "_TX")
                exit = ensure_net(board, names, label + "_RX")
                tx.SetNet(entrance)
                parts["1"].SetNet(entrance)
                parts["2"].SetNet(exit)
                rx.SetNet(exit)
                choice = {("rx", 1): 9, ("tx", 2): 10}.get((direction, index), start_layer + index)
                layer = SIGNAL_LAYERS[choice]
                endpoints.extend([(entrance, tx, parts["1"], layer), (exit, parts["2"], rx, layer)])
                table.append({"lane": index, "host_direction": direction.upper(), "polarity": polarity.upper(),
                              "258V_ball": cpu_pin, "PEX88096_ball": pex_pin, "series_cap": reference,
                              "signal_layer": board.GetLayerName(layer)})
    for polarity, ball in (("p", "AB1"), ("n", "AB2")):
        host = cpu[mapping["pcie_gen4_x4"]["refclk"][polarity]["ball"]]
        fabric = switch[ball]
        name = f"/UPSTREAM/REFCLK_{polarity.upper()}"
        net = ensure_net(board, names, name)
        host.SetNet(net)
        fabric.SetNet(net)
        endpoints.append((net, host, fabric, SIGNAL_LAYERS[8]))
    emit_csv(HERE / "UPSTREAM_X4.csv", table)
    return endpoints


def bind_slots(board, names, switch, mapping, launch):
    groups = {key: i + 1 for i, key in enumerate(("CN1", "CN3", "CN2", "CN4", "CN5", "CN7"))}
    audit = []
    series_index = 0
    endpoints = []
    for row in mapping:
        direction = row["switch_direction"]
        if direction not in {"RX", "TX"}:
            continue
        group = groups[row["source"]]
        contact = row["backplane_contact"]
        netname, point = launch[f"JH{group}", contact]
        ball = switch[row["switch_ball"]]
        old_net = names[netname]
        series = ""
        if direction == "RX":
            ball.SetNet(old_net)
            pex_output = ball
        else:
            series_index += 1
            pair_index, conductor = divmod(series_index - 1, 2)
            column, line = pair_index % 12, pair_index // 12
            series = f"C{9200 + series_index}"
            taps = cap(board, series, "100 nF", (107 + column * 7.0, -18 + line * 4.3 + 1.38 * conductor))
            pre_cap = ensure_net(board, names, "/PEX/AC_TX/" + row["switch_ball"])
            ball.SetNet(pre_cap)
            taps["1"].SetNet(pre_cap)
            taps["2"].SetNet(old_net)
            pex_output = taps["2"]
        audit.append({"e1s_slot": row["slot"], "lane": row["switch_lane"], "switch_direction": direction,
                      "polarity": row["switch_polarity"], "pex_ball": row["switch_ball"],
                      "slot_net": netname, "series_cap": series, "slot_copper_join_x_mm": point[0],
                      "slot_copper_join_y_mm": point[1], "source_polarity_swap": row["receiver_polarity_inverted"]})
        endpoints.append((old_net, pex_output, point, group))
    if len(audit) != 192 or series_index != 96:
        raise RuntimeError(f"Unexpected downstream inventory {len(audit)}, {series_index}")
    emit_csv(HERE / "E1S_DIRECT_CONNECT.csv", audit)
    return endpoints


def attach_original_pins(board, names, footprint, component_rows, prefix):
    pads = pad_map(footprint)
    for row in component_rows:
        key = row["pin"]
        source = row["net"]
        if key not in pads or source in {"", "---"}:
            continue
        net_name = "/GND" if source == "GND" else f"/{prefix}/{source}"
        pads[key].SetNet(ensure_net(board, names, net_name))


def place_usb(board, names):
    locations = []
    library = HERE / "USB.pretty"
    if (library / "Foxconn_UT12123-1110H-7H.kicad_mod").exists():
        rows = read_csv(HERE / "TB4_INTERFACE.pins.csv")
        for number, x in enumerate(USB_CENTERS):
            role = "POWER" if number == 0 else "TB4"
            foot = add_footprint(board, "USB", "Foxconn_UT12123-1110H-7H",
                                 f"J900{number + 1}", f"USB-C {role}", x, YMIN + 5.48, 180)
            source = "J1302" if role == "POWER" else "J1301"
            pins = [row for row in rows if row["reference"] == source and (
                role == "TB4" or row["pin"] in {"A5", "B5"} or row["net"] == "GND" or "VBUS" in row["net"])]
            attach_original_pins(board, names, foot, pins, "CPU")
            locations.append(foot.GetReference())
            reverse_label(board, f"USB-C {role}", (x, YMIN + 11), .9)
        for source, filename, number, part, x, y in (
            ("U1101", "JHL9040R_FCCSP105", "U9011", "JHL9040R", 304, -63),
            ("U4601", "SN2205023BAREPR_VQFN52", "U9012", "SN2205023BAREPR", 326, -57),
        ):
            foot = add_footprint(board, "USB", filename, number, part, x, y)
            attach_original_pins(board, names, foot, [r for r in rows if r["reference"] == source], "CPU")
    return locations


def place_pmic(board, names):
    pmic_source = HERE / "PMIC_MAP.json"
    if not pmic_source.exists():
        return 0, 0
    mapping = json.loads(pmic_source.read_text(encoding="utf-8"))
    sites = ((268, -65), (275, -39), (245, -25), (228, -29))
    library_item = "Renesas_RAA225019_WLCSP108_5x3.7_P0.4mm"
    count = 0
    for index, ((source, data), (x, y)) in enumerate(zip(mapping["devices"].items(), sites), 1):
        name = "RAA225019ERGBM#HA0" if source != "PU8101" else "PU8101 WLCSP108 / P/N TBD"
        footprint = add_footprint(board, "Host", library_item, f"U91{index:02}", name, x, y)
        for ball, net in data["pin_nets"].items():
            if net and net != "---":
                pad_map(footprint)[ball].SetNet(ensure_net(board, names, "/GND" if net == "GND" else "/CPU/" + net))
        reverse_label(board, source, (x, y - 3), 1.0)
        for phase in data["phases"]:
            dx, dy = phase["source_inductor_center_relative_mm"]
            padset = pad_map(add_footprint(board, "Inductor_SMD", "L_0805_2012Metric",
                                          f"L{9101 + count}", phase["source_part"].split("//")[-1],
                                          x - dx, y + dy, 90))
            for terminal, net in ((phase["inductor_lx_pad"], phase["lx_net"]),
                                  (phase["inductor_rail_pad"], phase["rail"])):
                padset[terminal].SetNet(ensure_net(board, names, "/CPU/" + net))
            count += 1
    return len(sites), count


def place_pex_flash(board, names, pex):
    flash = pad_map(add_footprint(board, "Package_SO", "SOIC-8_5.3x5.3mm_P1.27mm",
                                 "U9003", "W25Q32JWSSIQ", 188, -53))
    for n, ball in (("1", "AA35"), ("2", "Y31"), ("3", "P28"), ("5", "Y30"),
                    ("6", "AA32"), ("7", "N28")):
        flash[n].SetNet(pex[ball].GetNet())
    flash["4"].SetNet(names["/GND"])
    flash["8"].SetNet(names["/PEX/P1V8"])
    reverse_label(board, "SBR SPI 1.8 V", (188, -60.3), 1.0)


def plated_launch(board, pad):
    """Filled and capped through-via launch for a provisional inner-layer escape."""
    point = xy(pad.GetPosition())
    via = p.PCB_VIA(board)
    via.SetViaType(p.VIATYPE_THROUGH)
    via.SetLayerPair(F, B)
    via.SetPosition(vec(*point))
    via.SetWidth(p.FromMM(.38))
    via.SetDrill(p.FromMM(.18))
    via.SetNet(pad.GetNet())
    via.SetPrimaryDrillFilledFlag(True)
    via.SetPrimaryDrillCappedFlag(True)
    board.Add(via)
    return point


def try_inner(board, copper, net, layer, a, b):
    code = net.GetNetCode()
    if copper.clear(layer, code, a, b, .065):
        sideband.add_path(board, copper, net, layer, [a, b])
        return True
    grid = sideband.GRID
    endpoints = []
    for origin in (a, b):
        cx, cy = sideband.integer(origin)
        candidates = {}
        for x in range(cx - 2, cx + 3):
            for y in range(cy - 2, cy + 3):
                point = (x * grid, y * grid)
                if copper.clear(layer, code, origin, point, .065):
                    candidates[x, y] = [origin, point]
        endpoints.append(candidates)
    if not all(endpoints):
        return False
    route = sideband.grid_route(copper, layer, code, *endpoints)
    if not route:
        return False
    points = [a, *[sideband.precise(k) for k in route], b]
    sideband.add_path(board, copper, net, layer, sideband.simplified(copper, layer, code, points))
    return True


def route_uplink(board, endpoints):
    """Preserve real P/N connections. Timing and impedance are measured separately."""
    pending = [(net, plated_launch(board, a), plated_launch(board, b), layer)
               for net, a, b, layer in endpoints]
    sideband.ROUTING_LAYERS = (F, B, *SIGNAL_LAYERS)
    sideband.TOP = B
    sideband.WIDTH = .13
    sideband.GRID = .25
    all_pads = {(foot.GetReference(), str(i)): [q] for foot in board.GetFootprints()
                for i, q in enumerate(foot.Pads())}
    copper = sideband.Copper(board, all_pads)
    priorities = {"/UPSTREAM/HOST_RX1_N_RX", "/UPSTREAM/HOST_TX2_P_TX"}
    attempts = {}
    for net, a, b, layer in sorted(pending, key=lambda item: item[0].GetNetname() not in priorities):
        attempts[net.GetNetname()] = try_inner(board, copper, net, layer, a, b)
    sideband.GRID = .12
    for net, a, b, layer in pending:
        if not attempts[net.GetNetname()]:
            attempts[net.GetNetname()] = try_inner(board, copper, net, layer, a, b)
    return attempts


def save(board, preserved):
    project = HERE / f"{PROJECT}.kicad_pro"
    settings = json.loads((BACKPLANE / "Backplane_Routed.kicad_pro").read_text(encoding="utf-8"))
    settings["board"]["design_settings"]["rules"].update(min_via_diameter=.38, min_through_hole_diameter=.18)
    file = HERE / f"{PROJECT}.kicad_pcb"
    if not p.SaveBoard(str(file), board):
        raise RuntimeError("Could not save integrated mainboard")
    wing = list(pcb_records(file.read_text(encoding="utf-8")))
    append = {kind for kind, _ in wing if kind in {"footprint", "via", "segment", "zone"} or kind.startswith("gr_")}
    board_text = "\n".join(raw for _, raw in preserved).replace(
        '(42 "In20.Cu" signal)',
        '(42 "In20.Cu" signal)\n\t\t(44 "In21.Cu" signal)\n\t\t(46 "In22.Cu" signal)', 1,
    )
    wing_text = "\n".join(raw for kind, raw in wing if kind in append)
    wing_text = wing_text.replace('(layer "Rescue")', '(layer "Dwgs.User")')
    file.write_text("(kicad_pcb\n" + board_text + "\n" + wing_text + "\n)\n", encoding="utf-8")
    project.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    table = "\n".join(
        '(lib (name "' + name + '") (type "KiCad") (uri "${KIPRJMOD}/' + path +
        '") (options "") (descr ""))'
        for name, path in (("Host", "Host.pretty"), ("USB", "USB.pretty"),
                           ("E1S_Port", "../Backplane_Routed/E1S_Port.pretty"))
    )
    (HERE / "fp-lib-table").write_text("(fp_lib_table (version 7)\n" + table + "\n)\n", encoding="utf-8")


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--placement-only", action="store_true")
    placement_only = args.parse_args().placement_only
    map_rows = read_csv(BACKPLANE / "HARNESS_SLOT_MAP.csv")
    preserved, launch = slot_copper((BACKPLANE / "Backplane_Routed.kicad_pcb").read_text(encoding="utf-8"), map_rows)
    board = p.BOARD()
    board.SetCopperLayerCount(24)
    names = {}
    ensure_net(board, names, "/GND")
    for name, _ in launch.values():
        ensure_net(board, names, name)
    enclose(board)
    cpu_map = json.loads((HERE / "CPU_MAP.json").read_text(encoding="utf-8"))
    lib, cpu_id = cpu_map["footprint_id"].split(":", 1)
    switch_file = next((HERE / "Host.pretty").glob("*PEX88096*.kicad_mod"))
    cpu_foot = add_footprint(board, lib, cpu_id, "U9001", "Intel Core Ultra 7 258V", 246, -48)
    pex_foot = add_footprint(board, "Host", switch_file.stem, "U9002", "Broadcom PEX88096", 158, -49)
    cpu, pex = pad_map(cpu_foot), pad_map(pex_foot)
    switch_rows = read_csv(BASE / "PEX88096_AIC" / "U2_ballout.csv")
    switch_pins = {item["pcb_net"]: item["ball"] for item in switch_rows if item["pcb_net"]}
    apply_bga_nets(board, names, cpu, pex, cpu_map, switch_rows)
    uplink = make_uplink(board, names, cpu, pex, cpu_map, switch_pins)
    down = bind_slots(board, names, pex, map_rows, launch)
    usb = place_usb(board, names)
    pmic_count, phases = place_pmic(board, names)
    place_pex_flash(board, names, pex)
    reverse_label(board, "INTEL CORE ULTRA 7 258V  /  32 GB LPDDR5X", (246, -68))
    reverse_label(board, "BROADCOM PEX88096  /  GEN4 x4 UPSTREAM", (158, -76))
    reverse_label(board, "12 x E1.S  /  12 V", (75, -23), 1.8)
    report = {"outline_mm": [340, 214], "copper_layers": 24, "cpu_balls": len(cpu), "switch_balls": len(pex),
              "e1s_slots": 12, "usb_c": usb, "cpu_pmic_land_patterns": pmic_count,
              "cpu_phase_inductors": phases, "downstream_conductors_mapped": len(down)}
    if not placement_only:
        report["upstream_copper"] = route_uplink(board, uplink)
    save(board, preserved)
    (HERE / "LAYOUT_STATUS.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "upstream_copper"}), flush=True)


if __name__ == "__main__":
    main()
