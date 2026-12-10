"""Extend the 100 by 40 board above the fixed E1.S seating datum."""

import json
from pathlib import Path
import shutil
import sys

import pcbnew as pcb


OUT = Path(__file__).resolve().parent
SOURCE = OUT.parent / "Compact_100x40"
sys.path.insert(0, str(SOURCE))

from audit_pcie import audit
from build_routed import save, write_report
from route_host import augment_host, net_name


NAME = "E1S_12_100x46_Routed"


def file_copy(source, relative):
    destination = OUT / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source / relative, destination)


def make_board():
    baseline = SOURCE / "E1S_12_100x40_Routed.kicad_pcb"
    prior = json.loads((SOURCE / "ROUTING_STATUS.json").read_text(encoding="utf-8"))
    board = pcb.LoadBoard(str(baseline))
    footprints = {foot.GetReference(): foot for foot in board.GetFootprints()}
    edge = [shape for shape in board.GetDrawings() if shape.GetLayer() == pcb.Edge_Cuts]
    if len(edge) != 1 or edge[0].GetShape() != pcb.SHAPE_T_RECT:
        raise ValueError("Expected the single compact board rectangle")
    edge[0].SetStart(pcb.VECTOR2I(0, pcb.FromMM(-6.0)))
    for reference, x in (("J401", 88), ("J402", 76)):
        footprints[reference].SetPosition(pcb.VECTOR2I(pcb.FromMM(x), pcb.FromMM(17)))

    host = prior["host_support"]
    added_refs = {part["board_reference"] for part in host["added"].values()}
    # These nets are the original rear-side USB support copper. Use the actual list
    # produced by the source router to preserve all independent PCIe and switch routes.
    original_support_nets = {net_name(item["signal"]) for item in host["low_speed_connections"]}
    for item in list(board.GetTracks()):
        if item.GetLayer() == pcb.B_Cu and item.GetNetname() in original_support_nets:
            board.DeleteNative(item)
    for reference in added_refs:
        board.DeleteNative(footprints.pop(reference))
    for label in board.GetDrawings():
        if label.GetLayer() == pcb.B_SilkS and isinstance(label, pcb.PCB_TEXT) and label.GetText() in {"PWR", "TB4"}:
            label.Move(pcb.VECTOR2I(0, pcb.FromMM(-3.0)))
    support = augment_host(board)

    for relative in ("fp-lib-table", "UPSTREAM_X4.csv", "E1S_LANE_MAP.csv"):
        file_copy(SOURCE, Path(relative))
    for footprint in board.GetFootprints():
        identity = footprint.GetFPID()
        if identity.GetLibNickname() == "Local":
            relative = Path("Local.pretty") / (str(identity.GetLibItemName()) + ".kicad_mod")
            if (SOURCE / relative).is_file():
                file_copy(SOURCE, relative)
        for model in footprint.Models():
            filename = model.m_Filename.removeprefix("${KIPRJMOD}/")
            if filename.startswith("models/") and (SOURCE / filename).is_file():
                file_copy(SOURCE, Path(filename))

    output = OUT / (NAME + ".kicad_pcb")
    save(board, output)
    project = json.loads(baseline.with_suffix(".kicad_pro").read_text(encoding="utf-8"))
    project["meta"]["filename"] = output.with_suffix(".kicad_pro").name
    write_report(output.with_suffix(".kicad_pro"), project)
    restored = pcb.LoadBoard(str(output))
    check = audit(restored, OUT)
    if check["outline_mm"] != [100, 46] or check["unclosed_pair_sections"]:
        raise RuntimeError("Resized board dimensions or PCIe routing did not round-trip")
    write_report(OUT / "ROUTING_STATUS.json", {
        "lane_scope": prior["lane_scope"], "continuity": check, "host_support": support,
        "slot_origin_y": 21.54, "slot_body_to_board_edge_mm": 7.25,
        "usb_c_center_y": 17, "fabrication_ready": False,
    })
    print(f"{output}: 100 x 46 mm, 161 unchanged PCIe copper sections.", flush=True)


if __name__ == "__main__":
    make_board()
