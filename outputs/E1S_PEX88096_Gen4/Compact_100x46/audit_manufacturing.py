"""Report native layout metrics needed before a PCB fabrication release."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

import pcbnew as pcb

from resize_compact import OUT
from build_routed import write_report
import route_pcie as pcie
from route_host import EVIDENCE
from route_host_hs import pair_plan


PCIE_SCREEN_MM = .127


def summarize_pairs(board, groups):
    lengths = defaultdict(float)
    layers = defaultdict(set)
    for item in board.GetTracks():
        if not isinstance(item, pcb.PCB_VIA):
            lengths[item.GetNetCode()] += pcb.ToMM(item.GetLength())
            layers[item.GetNetCode()].add(board.GetLayerName(item.GetLayer()))
    rows = []
    for label, pairs in groups.items():
        positive, negative = (first.GetNetCode() for first, _ in pairs)
        p_mm, n_mm = lengths[positive], lengths[negative]
        rows.append({"pair": label, "P_copper_mm": round(p_mm, 4), "N_copper_mm": round(n_mm, 4),
                     "xy_delta_mm": round(abs(p_mm - n_mm), 4),
                     "P_layers": sorted(layers[positive]), "N_layers": sorted(layers[negative])})
    return sorted(rows, key=lambda row: -row["xy_delta_mm"])


def drill_inventory(board):
    plated = Counter()
    number_by_layer = defaultdict(set)
    laser_points = set()
    drilled_core_points = set()
    for item in board.GetTracks():
        if not isinstance(item, pcb.PCB_VIA):
            continue
        key = board.GetLayerName(item.TopLayer()), board.GetLayerName(item.BottomLayer())
        kind = {pcb.VIATYPE_THROUGH: "through", pcb.VIATYPE_MICROVIA: "laser",
                pcb.VIATYPE_BLIND: "blind", pcb.VIATYPE_BURIED: "buried"}[item.GetViaType()]
        drill = pcb.ToMM(item.GetDrillValue())
        pad = pcb.ToMM(item.GetWidth(item.TopLayer()))
        plated[(*key, kind, drill, pad)] += 1
        number_by_layer[kind].add(key)
        point = pcie.geometry.xy(item.GetPosition())
        if kind == "laser":
            laser_points.add(point)
        elif kind in {"buried", "through"}:
            drilled_core_points.add(point)
    return {"lasers_coincident_with_mechanical_drills": len(laser_points & drilled_core_points),
            "distinct_spans": {kind: len(keys) for kind, keys in number_by_layer.items()},
            "via_definitions": [{"top": t, "bottom": b, "type": k, "drill_mm": d, "land_mm": w, "count": c}
                                for (t, b, k, d, w), c in sorted(plated.items())]}


def inspect(path, drc_path, root=OUT):
    board = pcb.LoadBoard(str(path))
    status = json.loads((root / "ROUTING_STATUS.json").read_text(encoding="utf-8"))
    mapped = pcie.planned_pairs(board, root)
    pairs = summarize_pairs(board, {key: (row["P"], row["N"]) for key, row in mapped.items()
                                    if not key.startswith("UP_REFCLK")})
    source = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    usb = summarize_pairs(board, pair_plan(board, status["host_support"], source))
    drc = json.loads(drc_path.read_text(encoding="utf-8-sig")) if drc_path else None
    zones = Counter((board.GetLayerName(zone.GetLayer()), zone.GetNetname()) for zone in board.Zones())
    text = path.read_text(encoding="utf-8-sig")
    return {"board": path.name, "board_has_physical_stackup": bool(re.search(r"(?m)^\s*\(stackup\b", text)),
            "board_finish_thickness_mm_in_kicad": pcb.ToMM(board.GetDesignSettings().GetBoardThickness()),
            "copper_layers": board.GetCopperLayerCount(), "main_schematic_present": path.with_suffix(".kicad_sch").is_file(),
            "plane_shapes": [{"layer": layer, "net": net, "count": count} for (layer, net), count in sorted(zones.items())],
            "drill_inventory": drill_inventory(board),
            "pcie_trace_lengths": {"screen_mm": PCIE_SCREEN_MM, "count": len(pairs),
                                   "over_screen": sum(row["xy_delta_mm"] > PCIE_SCREEN_MM for row in pairs),
                                   "max_xy_delta_mm": pairs[0]["xy_delta_mm"], "rows": pairs},
            "usb4_trace_lengths": {"count": len(usb), "max_xy_delta_mm": usb[0]["xy_delta_mm"], "rows": usb},
            "drc": {"violations_by_type": dict(Counter(item["type"] for item in drc["violations"])),
                    "reported_unconnected": len(drc["unconnected_items"])} if drc is not None else None,
            "length_scope": "Sum of XY copper per net, excluding via barrels and dielectric propagation delay"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--drc", type=Path)
    args = parser.parse_args()
    data = inspect(args.board.resolve(), args.drc)
    write_report(args.output, data)
    print(json.dumps({key: {k: v for k, v in data[key].items() if k != "rows"}
                      for key in ("pcie_trace_lengths", "usb4_trace_lengths")}, ensure_ascii=False))
