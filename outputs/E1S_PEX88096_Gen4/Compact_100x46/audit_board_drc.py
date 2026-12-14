"""Audit Compact_100x46's archived KiCad DRC and match it to native PCB objects."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

import pcbnew


PINNED_COMMIT = "30278cfd111e8b7651aae46f1d84627f8482980b"
PCB = "E1S_12_100x46_Routed.kicad_pcb"
INPUTS = {
    PCB: "4fbe781bd03c70b836a65da0503e87e500f3563c",
    "E1S_12_100x46_Routed.kicad_pro": "f7742446b8ade20b501eb72bd2bd0634ba9ea38b",
    "DRC.json": "c9e6b33b1c228afb4142efb03cdf461ff1465de3",
    "ROUTING_STATUS.json": "c4cd7b1d87139bb3057c1f990da069d714bd50b2",
    "UPSTREAM_X4.csv": "5ede63ac6a44da58db912603c0448f29c9f6b485",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def provenance(directory):
    for name, expected in INPUTS.items():
        payload = (directory / name).read_bytes()
        actual = hashlib.sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest()
        require(actual == expected, f"Git blob mismatch for {name}: {actual}")
    return {"pinned_commit": PINNED_COMMIT, "git_blobs": INPUTS}


def uid(item):
    return item.m_Uuid.AsString()


def coordinates(obj):
    p = obj.GetPosition()
    return [round(pcbnew.ToMM(v), 6) for v in (p.x, p.y)]


def inspect(directory):
    sources = provenance(directory)
    board = pcbnew.LoadBoard(str(directory / PCB))
    tracks = {uid(t): t for t in board.GetTracks()}
    pads = {(f.GetReference(), str(p.GetNumber())): p
            for f in board.GetFootprints() for p in f.Pads()}
    switch_ground = {uid(p): p for (ref, ball), p in pads.items()
                     if ref == "U9002" and p.GetNetname() == "/GND"}
    objects = tracks | {uid(p): p for p in pads.values()}
    drc = json.loads((directory / "DRC.json").read_text(encoding="utf-8"))
    ground_ids = set()
    other_ids = set()
    ground_types = Counter()
    for edge in drc["unconnected_items"]:
        ids = [i["uuid"] for i in edge["items"]]
        require(len(ids) == len(set(ids)) == 2, f"Unexpected endpoint list: {ids}")
        require(all(i in objects and objects[i].GetNetname() == "/GND" for i in ids),
                f"Unconnected edge doesn't match board /GND items: {ids}")
        require(any(i in switch_ground for i in ids), f"No U9002 ground pad: {ids}")
        for item in edge["items"]:
            if item["uuid"] in switch_ground:
                pos = coordinates(switch_ground[item["uuid"]])
                expected = [item["pos"]["x"], item["pos"]["y"]]
                require(max(abs(a - b) for a, b in zip(pos, expected)) < 2e-6,
                        f"Ground pad coordinate mismatch: {item['uuid']}")
        ground_ids.update(i for i in ids if i in switch_ground)
        other_ids.update(i for i in ids if i not in switch_ground)
        ground_types["pad_to_pad" if all(i in switch_ground for i in ids) else "pad_to_copper"] += 1

    continuity = json.loads((directory / "ROUTING_STATUS.json").read_text(encoding="utf-8"))
    pairs = continuity["continuity"]["pcie_pairs"]
    endpoints = {}
    lanes = {}
    with (directory / "UPSTREAM_X4.csv").open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            lane = int(row["lane"])
            direction, polarity = row["direction_at_cpu"], row["polarity"]
            key = (lane, direction, polarity)
            require(key not in lanes, f"Duplicate lane conductor {key}")
            cpu, pex, cap = ("U9001", row["cpu_ball"]), ("U9002", row["pex_ball"]), row["series_cap"]
            source, sink = (cpu, pex) if direction == "TX" else (pex, cpu)
            sections = []
            for stage, a, b in (("TX", source, (cap, "1")), ("RX", (cap, "2"), sink)):
                label = f"UP_X4_{lane}_{direction}_{stage}"
                entry = pairs[label][polarity]
                require(tuple(entry["pad_from"]) == a and tuple(entry["pad_to"]) == b,
                        f"Pad/CSV mismatch {key}, {stage}")
                net = entry["net"]
                require(pads[a].GetNetname() == pads[b].GetNetname() == net,
                        f"Pad net mismatch {key}, {stage}: {net}")
                require(net not in endpoints, f"Duplicate upstream section net: {net}")
                endpoints[net] = (a, b)
                sections.append({"net": net, "from": a, "to": b, "archive_closed": entry["closed"]})
            lanes[key] = sections
    require(set(lanes) == {(i, d, p) for i in range(4) for d in ("TX", "RX") for p in ("P", "N")},
            "Incomplete upstream lane map")

    co_locations = []
    for v in drc["violations"]:
        if v["type"] != "holes_co_located":
            continue
        vias = [tracks[i["uuid"]] for i in v["items"]]
        require(len(vias) == 2 and all(isinstance(t, pcbnew.PCB_VIA) for t in vias),
                "Expected exactly two vias in each co-location warning")
        a, b = vias
        net = a.GetNetname()
        require(net == b.GetNetname() and net in endpoints and coordinates(a) == coordinates(b),
                f"Co-located DRC objects don't match upstream board geometry: {net}")
        pos = coordinates(a)
        require(all(max(abs(x - y) for x, y in zip(pos, [i["pos"]["x"], i["pos"]["y"]])) < 2e-6
                    for i in v["items"]), f"Co-location coordinate mismatch: {net}")
        co_locations.append({
            "net": net, "xy_mm": pos,
            "section_endpoints": endpoints[net],
            "vias": [{"uuid": uid(t), "via_type": "microvia" if t.IsMicroVia() else "buried" if t.IsBuriedVia() else "other",
                      "layers": [board.GetLayerName(t.TopLayer()), board.GetLayerName(t.BottomLayer())]}
                     for t in vias],
        })

    return {
        "provenance": sources | {"archived_drc_source": drc["source"],
                                  "archived_kicad_version": drc["kicad_version"],
                                  "reader_kicad_version": pcbnew.Version(),
                                  "board_reader": PCB},
        "violations_by_type": dict(Counter(v["type"] for v in drc["violations"])),
        "ground": {
            "board_U9002_ground_pad_count": len(switch_ground),
            "unique_reported_pad_count": len(ground_ids),
            "unique_reported_non_pad_item_count": len(other_ids),
            "unconnected_edges_by_type": dict(ground_types),
            "pads": sorted(({"ball": str(switch_ground[i].GetNumber()), "uuid": i,
                             "xy_mm": coordinates(switch_ground[i])} for i in ground_ids),
                           key=lambda p: p["ball"]),
        },
        "upstream_lanes": [{"lane": lane, "direction_at_cpu": direction, "polarity": polarity,
                            "sections": sections}
                           for (lane, direction, polarity), sections in sorted(lanes.items())],
        "co_located_upstream_drills": sorted(co_locations, key=lambda x: x["net"]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--board-directory", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    print(json.dumps(inspect(args.board_directory), indent=2))
