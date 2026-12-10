"""Independently verify pad-to-pad copper continuity after a KiCad round trip."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

import pcbnew as p

from route_pcie import endpoint, planned_pairs


class Connectivity:
    def __init__(self):
        self.parents = {}

    def find(self, node):
        self.parents.setdefault(node, node)
        root = node
        while self.parents[root] != root:
            root = self.parents[root]
        while self.parents[node] != root:
            rest = self.parents[node]
            self.parents[node] = root
            node = rest
        return root

    def join(self, first, second):
        self.parents[self.find(first)] = self.find(second)


def node(layer, point):
    # The existing board generator rounded some joins down by one KiCad unit.
    return layer, round(point.x / 10), round(point.y / 10)


def audit(board, data_dir=Path(__file__).resolve().parent):
    copper_nets = defaultdict(Connectivity)
    layers = (p.F_Cu, *[getattr(p, f"In{i}_Cu") for i in range(1, board.GetCopperLayerCount() - 1)], p.B_Cu)
    segment_count = 0
    vias = defaultdict(int)
    for item in board.GetTracks():
        code = item.GetNetCode()
        if isinstance(item, p.PCB_VIA):
            vias[item.GetViaType()] += 1
            position = item.GetPosition()
            connected = [node(layer, position) for layer in layers if item.IsOnLayer(layer)]
            for other in connected[1:]:
                copper_nets[code].join(connected[0], other)
        else:
            segment_count += 1
            layer = item.GetLayer()
            copper_nets[code].join(node(layer, item.GetStart()), node(layer, item.GetEnd()))

    results = {}
    for name, pads in planned_pairs(board, data_dir).items():
        report = {}
        for polarity, (start, end) in pads.items():
            code = start.GetNetCode()
            root = copper_nets[code].find
            starts = [root(node(layer, start.GetPosition())) for layer in layers if start.IsOnLayer(layer)]
            ends = [root(node(layer, end.GetPosition())) for layer in layers if end.IsOnLayer(layer)]
            report[polarity] = {"closed": bool(code and code == end.GetNetCode() and set(starts) & set(ends)),
                                "net": start.GetNetname(), "pad_from": endpoint(start), "pad_to": endpoint(end)}
        results[name] = report
    edge = [g for g in board.GetDrawings() if g.GetLayer() == p.Edge_Cuts][0]
    outline = [p.ToMM(edge.GetEnd().x - edge.GetStart().x), p.ToMM(edge.GetEnd().y - edge.GetStart().y)]
    opens = [label for label, poles in results.items() if not all(detail["closed"] for detail in poles.values())]
    return {"outline_mm": outline, "track_segments": segment_count, "via_kinds": dict(vias),
            "upstream_closed_pair_sections": sum(k.startswith("UP_") and k not in opens for k in results),
            "upstream_total_pair_sections": sum(k.startswith("UP_") for k in results),
            "downstream_closed_pair_sections": sum(not k.startswith("UP_") and k not in opens for k in results),
            "downstream_total_pair_sections": sum(not k.startswith("UP_") for k in results),
            "unclosed_pair_sections": opens, "pcie_pairs": results}


def audit_slot_power(board):
    """Check each fuse input and all six connector contacts against filled native copper."""
    board.BuildConnectivity()
    native = board.GetConnectivity()
    parts = {f.GetReference(): {pad.GetNumber(): pad for pad in f.Pads()} for f in board.GetFootprints()}

    def neighbors(pad):
        return {endpoint(other) for other in native.GetConnectedItems(pad)
                if isinstance(other, p.PAD) and other.GetNetCode() == pad.GetNetCode()}

    report = []
    for slot in range(1, 13):
        connector = f"J{slot}"
        fuse = f"U{slot + 10}"
        if fuse not in parts:
            report.append({"slot": connector, "efuse": fuse, "missing_circuit": True})
            continue
        source = "J101" if parts[fuse]["5"].GetNetname() == "/VBANK_A" else "J102"
        bank = (source, "1") in neighbors(parts[fuse]["5"])
        links = neighbors(parts[fuse]["6"])
        pins = [f"B{i}" for i in range(1, 7) if (connector, f"B{i}") in links]
        report.append({"slot": connector, "efuse": fuse, "bank_connected_to_input": bank,
                       "connected_slot_12v_contacts": pins, "input_to_all_6_contacts": bank and len(pins) == 6})
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = audit(p.LoadBoard(str(args.board.resolve())))
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "pcie_pairs"}, ensure_ascii=False))
