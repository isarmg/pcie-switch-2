"""Route the source-evidenced TCP0 Thunderbolt chain on the compact candidate."""

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import shutil

import pcbnew as pcb

from audit_pcie import Connectivity, node
import route_host as host
import route_pcie as pcie


HERE = Path(__file__).resolve().parent
PLACEMENT = HERE / "work" / "HOST_MERGED.json"
BACK = pcb.B_Cu
INNER = (pcb.In24_Cu, pcb.In26_Cu, pcb.In28_Cu, pcb.In22_Cu, pcb.In20_Cu,
         pcb.In18_Cu, pcb.In16_Cu, pcb.In14_Cu, pcb.In12_Cu, pcb.In10_Cu,
         pcb.In8_Cu, pcb.In6_Cu, pcb.In4_Cu, pcb.In2_Cu)
SECTIONS = ("CPU_C", "C_RT", "RT_R", "R_C", "C_PORT")


def pad_for_net(footprint, source):
    target = host.net_name(source)
    pad, = [pad for pad in footprint.Pads() if pad.GetNetname() == target]
    return pad


def pair_plan(board, placement, manifest):
    parts = {f.GetReference(): f for f in board.GetFootprints()}
    balls = {ref: host.pad_set(parts[ref]) for ref in ("U9001", "U9011", "J402")}
    pairs = defaultdict(dict)
    for path in manifest["source_hs_paths"]:
        port, lane, signal, cpu_terminal, cpu_net, internal, rt_cpu_net, rt_cpu_terminal, \
            rt_port_terminal, rt_port_net, resistor, inter_net, external, connector_net, \
            connector_terminal = path
        if port != 0:
            raise ValueError("The compact board contains one original host TCP0 path")
        icap, res, ocap = (parts[placement["added"][ref]["board_reference"]]
                           for ref in (internal, resistor, external))
        edges = [
            (balls["U9001"][cpu_terminal.split(".")[1]], pad_for_net(icap, cpu_net)),
            (pad_for_net(icap, rt_cpu_net), balls["U9011"][rt_cpu_terminal.split(".")[1]]),
            (balls["U9011"][rt_port_terminal.split(".")[1]], pad_for_net(res, rt_port_net)),
            (pad_for_net(res, inter_net), pad_for_net(ocap, inter_net)),
            (pad_for_net(ocap, connector_net), balls["J402"][connector_terminal.split(".")[1]]),
        ]
        for key, (a, b) in zip(SECTIONS, edges):
            if a.GetNetCode() <= 0 or a.GetNetCode() != b.GetNetCode():
                raise ValueError(f"Source net does not match {pcie.endpoint(a)} and {pcie.endpoint(b)}")
            pairs[f"{signal[:2]}{lane}_{key}"][signal[-1]] = (a, b)
    if len(pairs) != 20 or any(set(pair) != {"P", "N"} for pair in pairs.values()):
        raise ValueError("Expected four pairs on each side of retimer and 20 pair sections")
    return {section: (value["P"], value["N"]) for section, value in pairs.items()}


def verify(board, pairs):
    graphs = defaultdict(Connectivity)
    layers = (pcb.F_Cu, *[getattr(pcb, f"In{i}_Cu") for i in range(1, 31)], BACK)
    for item in board.GetTracks():
        graph = graphs[item.GetNetCode()]
        if isinstance(item, pcb.PCB_VIA):
            nodes = [node(layer, item.GetPosition()) for layer in layers if item.IsOnLayer(layer)]
            for endpoint in nodes[1:]:
                graph.join(nodes[0], endpoint)
        else:
            graph.join(node(item.GetLayer(), item.GetStart()), node(item.GetLayer(), item.GetEnd()))
    return {
        name: {polarity: graphs[a.GetNetCode()].find(node(BACK, a.GetPosition())) ==
                         graphs[b.GetNetCode()].find(node(BACK, b.GetPosition()))
               for polarity, (a, b) in zip(("P", "N"), (positive, negative))}
        for name, (positive, negative) in pairs.items()
    }


def try_surface(board, copper, pads):
    nets = tuple(a.GetNet() for a, _ in pads)
    starts = tuple(host.router.xy(a.GetPosition()) for a, _ in pads)
    ends = tuple(host.router.xy(b.GetPosition()) for _, b in pads)
    if max(math.dist(a, b) for a, b in zip(starts, ends)) > 15:
        return None
    lengths = ((0, 0), (0, 0))
    result = pcie.copper_pair(board, copper, starts, ends, nets, (BACK,), lengths)
    return result or pcie.same_layer_pair(board, copper, starts, ends, nets, (BACK,), lengths)


def rollback(board, original):
    for track in list(board.GetTracks()):
        if host.route_item_id(track) not in original:
            board.DeleteNative(track)


class OffsetLanding:
    def __init__(self, pad, position):
        self.pad = pad
        self.position = host.router.vector(position)

    def GetPosition(self):
        return self.position

    def GetNetCode(self):
        return self.pad.GetNetCode()

    def GetNet(self):
        return self.pad.GetNet()


def escape(board, copper, start, end):
    direct = host.staggered_launch(pcie, board, copper, start, end)
    if direct:
        return direct
    origin, target = (host.router.xy(pad.GetPosition()) for pad in (start, end))
    heading = math.atan2(target[1] - origin[1], target[0] - origin[0])
    rotations = (0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7, -7, 8)
    for length in (.23, .31, .43, .56, .71, .9, 1.12, 1.35, 1.65, 1.95):
        for rotation in rotations:
            angle = heading + rotation * math.pi / 8
            landing = pcie.offset(origin, (math.cos(angle), math.sin(angle)), length)
            if not host.router.path_clear(copper, BACK, start.GetNetCode(), [origin, landing]):
                continue
            shifted = OffsetLanding(start, landing)
            result = host.staggered_launch(pcie, board, copper, shifted, end)
            if result:
                host.router.add_path(board, copper, start.GetNet(), BACK, [origin, landing])
                return result[0], length + result[1]
    return None


def try_inner(board, copper, pads, layers, reverse):
    snapshot = {host.route_item_id(item) for item in board.GetTracks()}
    assignments = {}
    for index in ((1, 0) if reverse else (0, 1)):
        a, b = pads[index]
        for start, end in ((a, b), (b, a)):
            launch = escape(board, copper, start, end)
            if launch is None:
                rollback(board, snapshot)
                return {"status": "blocked_escape", "endpoint": pcie.endpoint(start)}, False
            assignments[pcie.endpoint(start)] = launch

    a, b = (tuple(assignments[pcie.endpoint(pair[i])][0] for pair in pads) for i in (0, 1))
    necks = tuple(tuple(assignments[pcie.endpoint(pad)][1] for pad in pair) for pair in pads)
    nets = tuple(first.GetNet() for first, _ in pads)
    routed = pcie.copper_pair(board, copper, a, b, nets, layers, necks)
    if routed is None:
        routed = pcie.same_layer_pair(board, copper, a, b, nets, layers, necks)
    if routed is None:
        routed = pcie.grid_pair(board, copper, a, b, nets, layers, necks, layer_limit=len(layers))
    if routed is None:
        routed = pcie.edge_pair(board, copper, a, b, nets, layers, necks)
    if routed is None:
        rollback(board, snapshot)
        return {"status": "blocked_trunk"}, False
    return {"status": "routed", **routed}, True


def route_host_hs(board, *, placement=PLACEMENT, source=host.EVIDENCE):
    if any(zone.IsFilled() for zone in board.Zones()):
        raise ValueError("Complete routing before zone fill")
    placed = json.loads(placement.read_text(encoding="utf-8"))
    evidence = json.loads(source.read_text(encoding="utf-8"))
    pairs = pair_plan(board, placed, evidence)
    present = verify(board, pairs)
    result = {}
    with host.back_settings(.082, .105):
        copper = pcie.configure_geometry(board)
        remaining = []
        for name, pads in pairs.items():
            if all(present[name].values()):
                result[name] = {"status": "existing"}
                continue
            direct = try_surface(board, copper, pads)
            if direct:
                result[name] = {"status": "routed", **direct}
            else:
                remaining.append(name)
        print(f"TCP0 surface: {len(result)}/{len(pairs)} sections", flush=True)
        for index, name in enumerate(remaining):
            pivot = index % len(INNER)
            layers = INNER[pivot:] + INNER[:pivot]
            for reverse in (False, True):
                candidate, routed = try_inner(board, copper, pairs[name], layers, reverse)
                if routed:
                    break
                copper = pcie.configure_geometry(board)
            result[name] = candidate
            print(f"TCP0 {name}: {candidate['status']}", flush=True)
    return result


def relocate_host_passives(board, positions, *, placement=PLACEMENT, source=host.EVIDENCE):
    """Clear only affected chain sections in a candidate before relocating their parts."""
    placed = json.loads(placement.read_text(encoding="utf-8"))
    evidence = json.loads(source.read_text(encoding="utf-8"))
    pairs = pair_plan(board, placed, evidence)
    selected = {
        label: pins for label, pins in pairs.items()
        if any(pcie.endpoint(pad)[0] in positions for pair in pins for pad in pair)
    }
    nets = {start.GetNetCode() for pins in selected.values() for start, _ in pins}
    if len(nets) != 2 * len(selected):
        raise ValueError("Passives share an unexpected high-speed routing net")
    for trace in list(board.GetTracks()):
        if trace.GetNetCode() in nets:
            board.DeleteNative(trace)
    parts = {f.GetReference(): f for f in board.GetFootprints()}
    for reference, point in positions.items():
        parts[reference].SetPosition(host.router.vector(point))
    return sorted(selected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--placement", type=Path, default=PLACEMENT)
    parser.add_argument("--extend", action="store_true", help="Apply verified USB2 and control pre-routing")
    parser.add_argument("--regulator-keepout", action="store_true",
                        help="Move two TCP0 resistors to free the PEX regulator mechanical envelope")
    args = parser.parse_args()
    if args.candidate.resolve() == args.board.resolve() or args.candidate.name.startswith("E1S_12_100x"):
        parser.error("Choose a distinct, non-canonical candidate filename")
    board = pcb.LoadBoard(str(args.board))
    extension = host.extend_host(board, placement=args.placement) if args.extend else {}
    relocated = []
    if args.regulator_keepout:
        relocated = relocate_host_passives(board, {"R9369": (84.8, 29.15), "R9374": (84.8, 30.15)},
                                          placement=args.placement)
    progress = route_host_hs(board, placement=args.placement)
    if not pcb.SaveBoard(str(args.candidate), board):
        raise RuntimeError("Failed to save the TCP0 candidate")
    if args.board.with_suffix(".kicad_pro").exists():
        shutil.copy2(args.board.with_suffix(".kicad_pro"), args.candidate.with_suffix(".kicad_pro"))
    saved = pcb.LoadBoard(str(args.candidate))
    pairs = pair_plan(saved, json.loads(args.placement.read_text(encoding="utf-8")),
                      json.loads(host.EVIDENCE.read_text(encoding="utf-8")))
    continuity = verify(saved, pairs)
    for name, status in progress.items():
        if status["status"] in ("routed", "existing") and not all(continuity[name].values()):
            raise RuntimeError(f"Native copper round trip failed for {name}")
    data = {"usb2_extension": extension, "progress": progress, "continuity": continuity,
            "rerouted_for_regulator_keepout": relocated,
            "closed_pair_sections": sum(all(poles.values()) for poles in continuity.values()),
            "total_pair_sections": len(pairs), "signal_integrity_validated": False}
    args.candidate.with_suffix(".host-routing.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"TCP0: {data['closed_pair_sections']}/{len(pairs)} pair sections verified after native reload", flush=True)


if __name__ == "__main__":
    main()
