"""Rebuild the compact single-row E1.S board from the native RevW layout."""

import argparse
import json
from pathlib import Path
import shutil
import sys

import pcbnew as p

from lane_scope import apply_lane_scope


HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent / "Integrated_258V_Mainboard"
sys.path.insert(0, str(REFERENCE))
import build_mainboard as reference


NAME = "E1S_12_100x40"
WIDTH, HEIGHT = 100, 40
SLOT_X = range(6, 95, 8)
SLOT_Y = 21.54
vec = reference.vec


def move_original(board, names, old, x, y, angle, value=None):
    footprint = p.FOOTPRINT(old)
    board.Add(footprint)
    footprint.SetOrientationDegrees(angle)
    footprint.SetPosition(vec(x, y))
    footprint.Reference().SetVisible(False)
    footprint.Value().SetVisible(False)
    if value:
        footprint.SetValue(value)
    for pad, old_pad in zip(footprint.Pads(), old.Pads()):
        net = old_pad.GetNetname().replace("{slash}", "/")
        pad.SetNet(reference.ensure_net(board, names, net) if net else None)
    return footprint


def add_model(footprint, name):
    model = p.FP_3DMODEL()
    model.m_Filename = "${KIPRJMOD}/models/" + name
    footprint.Models().push_back(model)


def outline(board):
    edge = p.PCB_SHAPE(board)
    edge.SetShape(p.SHAPE_T_RECT)
    edge.SetLayer(p.Edge_Cuts)
    edge.SetStart(vec(0, 0))
    edge.SetEnd(vec(WIDTH, HEIGHT))
    edge.SetWidth(p.FromMM(.05))
    board.Add(edge)


def add_top_cap(board, ref, library, x, y):
    capacitor = p.FootprintLoad(str(library), "C_0402_1005Metric")
    capacitor.SetFPID(p.LIB_ID("Local", "C_0402_1005Metric"))
    capacitor.SetReference(ref)
    capacitor.SetValue("100 nF")
    capacitor.SetPosition(vec(x, y))
    capacitor.Reference().SetVisible(False)
    capacitor.Value().SetVisible(False)
    board.Add(capacitor)
    return reference.pad_map(capacitor)


def map_downstream(board, names, slot_list, switch, library):
    rows = []
    for row in reference.read_csv(REFERENCE / "PEX88096_DIRECT_LANES.csv"):
        slot_number = int(row["slot"])
        if slot_number == 0:
            continue
        lane = int(row["lane"])
        polarity = row["polarity"]
        from_switch = row["switch_direction"] == "TX"
        slot = slot_list[slot_number - 1]
        pin = ("B" if from_switch else "A") + str(17 + 3 * lane + (polarity == "P"))
        port = reference.pad_map(slot)[pin]
        pex_pad = switch[row["switch_ball"]]
        signal = port.GetNetname()
        series_ref = ""
        if from_switch:
            series_ref = f"C{2000 + (slot_number - 1) * 8 + 2 * lane + (polarity == 'N') + 1}"
            offset = -3 + (2 * (lane % 2) + (polarity == "N")) * 2
            part = add_top_cap(board, series_ref, library, SLOT_X[slot_number - 1] + offset,
                               35.4 + (lane // 2) * 2.1)
            side = reference.ensure_net(board, names, f"/PEX/S{slot_number:02d}_TX{lane}_{polarity}")
            part["1"].SetNet(side)
            part["2"].SetNet(port.GetNet())
            pex_pad.SetNet(side)
        else:
            pex_pad.SetNet(port.GetNet())
        rows.append({"slot_position_left_to_right": slot_number, "slot_reference": slot.GetReference(),
                     "lane": lane, "switch_direction": row["switch_direction"], "polarity": polarity,
                     "switch_ball": row["switch_ball"], "slot_pin": pin, "slot_net": signal,
                     "series_capacitor": series_ref})
    reference.emit_csv(HERE / "E1S_LANE_MAP.csv", rows)
    return len(rows)


def map_upstream(board, names, host, switch, cpu_source, switch_pins, library):
    rows = []
    for lane in cpu_source["pcie_gen4_x4"]["lanes"]:
        index = lane["lane"]
        for tx_from_cpu, direction, peer in ((True, "tx", "RX"), (False, "rx", "TX")):
            for polarity in ("p", "n"):
                host_pin = lane[direction][polarity]["ball"]
                pex_pin = switch_pins[f"S0_{peer}{index}{polarity.upper()}"]
                ordinal = index * 4 + (not tx_from_cpu) * 2 + (polarity == "n")
                capacitor = p.FootprintLoad(str(library), "C_0402_1005Metric")
                capacitor.SetFPID(p.LIB_ID("Local", "C_0402_1005Metric"))
                cap_ref = f"C{9001 + ordinal}"
                capacitor.SetReference(cap_ref)
                capacitor.SetValue("220 nF" if tx_from_cpu else "100 nF")
                board.Add(capacitor)
                capacitor.Flip(vec(0, 0), p.FLIP_DIRECTION_LEFT_RIGHT)
                capacitor.SetOrientationDegrees(90)
                capacitor.SetPosition(vec(44.85, 2.1 + ordinal * 2.35))
                capacitor.Reference().SetVisible(False)
                capacitor.Value().SetVisible(False)
                pads = reference.pad_map(capacitor)
                tx, rx = (host[host_pin], switch[pex_pin]) if tx_from_cpu else (switch[pex_pin], host[host_pin])
                name = f"/UPSTREAM/CPU_{direction.upper()}{index}_{polarity.upper()}"
                tx_net = reference.ensure_net(board, names, name + "_TX")
                rx_net = reference.ensure_net(board, names, name + "_RX")
                tx.SetNet(tx_net)
                pads["1"].SetNet(tx_net)
                rx.SetNet(rx_net)
                pads["2"].SetNet(rx_net)
                rows.append({"lane": index, "direction_at_cpu": direction.upper(), "polarity": polarity.upper(),
                             "cpu_ball": host_pin, "pex_ball": pex_pin, "series_cap": cap_ref})
    for polarity, ball in (("p", "AB1"), ("n", "AB2")):
        cpu_ball = cpu_source["pcie_gen4_x4"]["refclk"][polarity]["ball"]
        net = reference.ensure_net(board, names, "/UPSTREAM/REFCLK_" + polarity.upper())
        host[cpu_ball].SetNet(net)
        switch[ball].SetNet(net)
    reference.emit_csv(HERE / "UPSTREAM_X4.csv", rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revw_pcb", type=Path)
    source_file = parser.parse_args().revw_pcb.resolve()
    source = p.LoadBoard(str(source_file))
    old = {f.GetReference(): f for f in source.GetFootprints()}
    library = HERE / "Local.pretty"
    library.mkdir(exist_ok=True)
    model_dir = HERE / "models"
    model_dir.mkdir(exist_ok=True)
    local_parts = ("Samtec_HSEC6-028-01-S-DV-WT", "USB_C_24P_Vertical_SMT_Shell_7p46_CUSTOM_DRAFT",
                   "C_0402_1005Metric", "WireSolder_2x_8x5_P12")
    for name in local_parts:
        shutil.copy2(source_file.parent / "Local.pretty" / (name + ".kicad_mod"), library)
    for model in ("HSEC6_envelope.step", "C_0402_1005Metric.step", "USB_SMT_Base.step",
                  "USB_SMT_Frame_End.step", "USB_SMT_Frame_Side.step", "USB_SMT_Tongue.step"):
        shutil.copy2(source_file.parent / "models" / model, model_dir)

    board = p.BOARD()
    board.SetCopperLayerCount(32)
    board.GetDesignSettings().SetBoardThickness(source.GetDesignSettings().GetBoardThickness())
    outline(board)
    names = {}
    reference.ensure_net(board, names, "/GND")
    # Keep the physical sequence and original 58-pad SMT land patterns.
    source_slots = sorted((old[f"J{i}"] for i in range(1, 13)), key=lambda f: f.GetPosition().x)
    slots = [move_original(board, names, orig, x, SLOT_Y, 90) for x, orig in zip(SLOT_X, source_slots)]
    move_original(board, names, old["J401"], 88, 20, 90, "Custom isolated 12 V input / dual detect")
    tbt = move_original(board, names, old["J402"], 76, 20, 90, "Native Thunderbolt 4 / vertical SMT envelope")
    for pad in tbt.Pads():
        pad.SetNet(names["/GND"] if pad.GetNumber() == "SH" else None)
    usb_rows = reference.read_csv(REFERENCE / "TB4_INTERFACE.pins.csv")
    reference.attach_original_pins(board, names, tbt, [row for row in usb_rows if row["reference"] == "J1301"], "CPU")
    for source_ref, part, ref, x, y in (
        ("U1101", "JHL9040R_FCCSP105", "U9011", 78, 8),
        ("U4601", "SN2205023BAREPR_VQFN52", "U9012", 86, 5.2),
    ):
        footprint = reference.add_footprint(board, "USB", part, ref, part, x, y)
        reference.attach_original_pins(board, names, footprint,
                                       [row for row in usb_rows if row["reference"] == source_ref], "CPU")

    cpu_source = json.loads((REFERENCE / "CPU_MAP.json").read_text(encoding="utf-8"))
    cpu_lib, cpu_part = cpu_source["footprint_id"].split(":", 1)
    pex_part = next((REFERENCE / "Host.pretty").glob("Broadcom_PEX88096_*.kicad_mod")).stem
    processor = reference.add_footprint(board, cpu_lib, cpu_part, "U9001", "Intel Core Ultra 7 258V", 59.5, 20)
    switch_chip = reference.add_footprint(board, "Host", pex_part, "U9002", "Broadcom PEX88096", 22.5, 20, 90)
    add_model(processor, "Intel_258V_32GB_envelope.step")
    add_model(switch_chip, "PEX88096_envelope.step")
    cpu, switch = reference.pad_map(processor), reference.pad_map(switch_chip)
    switch_source = reference.read_csv(HERE.parent / "PEX88096_AIC" / "U2_ballout.csv")
    switch_pins = {item["pcb_net"]: item["ball"] for item in switch_source if item["pcb_net"]}
    reference.apply_bga_nets(board, names, cpu, switch, cpu_source, switch_source)
    map_upstream(board, names, cpu, switch, cpu_source, switch_pins, library)
    downstream = map_downstream(board, names, slots, switch, library)
    apply_lane_scope(board)

    # Preserve a separate, high-current cable termination option from RevW.
    move_original(board, names, old["J101"], 13, 4.1, 0)
    move_original(board, names, old["J102"], 70, 4.1, 0)
    reference.reverse_label(board, "PWR", (88, 26.2), 1.1)
    reference.reverse_label(board, "TB4", (76, 26.2), 1.1)
    for index, x in enumerate(SLOT_X, 1):
        label = p.PCB_TEXT(board)
        label.SetText(str(index))
        label.SetLayer(p.F_SilkS)
        label.SetPosition(vec(x, 7.8))
        label.SetTextSize(vec(1.1, 1.1))
        label.SetTextThickness(p.FromMM(.15))
        board.Add(label)

    pcb_file = HERE / (NAME + ".kicad_pcb")
    if not p.SaveBoard(str(pcb_file), board):
        raise RuntimeError(f"Could not save {pcb_file}")
    table = ['(fp_lib_table (version 7)']
    for name, path in (("Local", "Local.pretty"), ("Host", "../Integrated_258V_Mainboard/Host.pretty"),
                       ("USB", "../Integrated_258V_Mainboard/USB.pretty")):
        table.append(f'  (lib (name "{name}")(type "KiCad")(uri "${{KIPRJMOD}}/{path}")(options "")(descr ""))')
    (HERE / "fp-lib-table").write_text("\n".join([*table, ")", ""]), encoding="utf8")
    project = json.loads(source_file.with_suffix(".kicad_pro").read_text(encoding="utf-8-sig"))
    project["meta"]["filename"] = NAME + ".kicad_pro"
    project["sheets"] = []
    (HERE / (NAME + ".kicad_pro")).write_text(json.dumps(project, indent=2) + "\n", encoding="utf8")
    print(f"Saved {WIDTH}x{HEIGHT} mm PCB with {len(slots)} SMT sockets and {downstream} mapped data conductors.")


if __name__ == "__main__":
    main()
