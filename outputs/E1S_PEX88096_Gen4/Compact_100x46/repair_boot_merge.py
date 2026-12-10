"""Close the remaining boot nets on a separate combined 100 x 46 board."""

import argparse
import json
import math
from pathlib import Path
import shutil

import route_boot as boot


def landing_choices(copper, pad, toward):
    start = boot.host.router.xy(pad.GetPosition())
    end = boot.host.router.xy(toward.GetPosition())
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    code = pad.GetNetCode()
    points = [start]
    for distance in (.3, .45, .6, .8, 1.05, 1.35, 1.7):
        for step in (0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7, -7, 8):
            dx = math.cos(angle + step * math.pi / 8)
            dy = math.sin(angle + step * math.pi / 8)
            points.append(boot.pcie.offset(start, (dx, dy), distance))
    return [point for point in points
            if copper.clear_obstacles("holes", code, point, point, .305)
            and all(copper.clear(layer, code, point, point, boot.pcie.LASER_LAND / 2)
                    for layer in (boot.BACK, boot.pcb.In30_Cu))
            and boot.host.router.path_clear(copper, boot.BACK, code, [start, point])][:12]


def offset_transition(board, a, b):
    with boot.host.back_settings(.084, .105):
        copper = boot.pcie.configure_geometry(board)
        starts, stops = landing_choices(copper, a, b), landing_choices(copper, b, a)
        net = a.GetNet()
        shell = boot.pcb.In30_Cu
        options = [(first, last) for first in starts for last in stops]
        for first, last in options:
            trace = next((line for line in boot.pcie.geometry_options(first, last)
                          if boot.host.router.path_clear(copper, shell, a.GetNetCode(), line)), None)
            if trace:
                break
        else:
            for first, last in options[:24]:
                boot.host.router.GRID = .20
                trace = boot.pcie.single_grid(copper, shell, net, first, last)
                if trace:
                    break
            else:
                return False
        for pad, point in ((a, first), (b, last)):
            boot.pcie.add_via(board, net, point, boot.pcb.VIATYPE_MICROVIA,
                              (shell, boot.BACK), boot.pcie.LASER_LAND, boot.pcie.LASER_DRILL)
            center = boot.host.router.xy(pad.GetPosition())
            if center != point:
                boot.host.router.add_path(board, copper, net, boot.BACK, [center, point])
        boot.host.router.add_path(board, copper, net, shell, trace)
        return True


def core_launch_choices(copper, pad, other):
    target = boot.host.router.xy(other.GetPosition())
    code = pad.GetNetCode()
    options = []
    for laser in landing_choices(copper, pad, other):
        facing = math.atan2(target[1] - laser[1], target[0] - laser[0])
        for distance in (.42, .55, .73, .92, 1.15, 1.45, 1.8, 2.25, 2.8):
            good = []
            for step in (0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7, -7, 8):
                angle = facing + step * math.pi / 8
                core = boot.pcie.offset(laser, (math.cos(angle), math.sin(angle)), distance)
                if (copper.clear_obstacles("holes", code, core, core, .33)
                        and all(copper.clear(layer, code, core, core, boot.pcie.DIAMETER / 2)
                                for layer in boot.pcie.CORE)
                        and boot.host.router.path_clear(copper, boot.pcb.In30_Cu, code, [laser, core])):
                    good.append((laser, core))
            if good:
                options.extend(good[:4])
    return options


def alternate_core(board, a, b):
    with boot.host.back_settings(.084, .105):
        copper = boot.pcie.configure_geometry(board)
        starts, ends = core_launch_choices(copper, a, b), core_launch_choices(copper, b, a)
        net = a.GetNet()
        shell = boot.pcb.In30_Cu
        options = [(left, right) for left in starts for right in ends]
        options.sort(key=lambda pair: math.dist(*(item[1] for item in pair)))
        layers = (boot.pcb.In22_Cu, boot.pcb.In24_Cu, boot.pcb.In20_Cu, boot.pcb.In18_Cu,
                  boot.pcb.In28_Cu, boot.pcb.In26_Cu)
        for layer in layers:
            for first, last in options[:180]:
                start, stop = first[1], last[1]
                trace = next((line for line in boot.pcie.geometry_options(start, stop)
                              if boot.host.router.path_clear(copper, layer, a.GetNetCode(), line)), None)
                if not trace:
                    continue
                for pad, (laser, core) in ((a, first), (b, last)):
                    boot.pcie.add_via(board, net, laser, boot.pcb.VIATYPE_MICROVIA,
                                      (shell, boot.BACK), boot.pcie.LASER_LAND, boot.pcie.LASER_DRILL)
                    boot.pcie.add_via(board, net, core, boot.pcb.VIATYPE_BURIED,
                                      (boot.pcb.In1_Cu, shell), boot.pcie.DIAMETER, boot.pcie.DRILL)
                    center = boot.host.router.xy(pad.GetPosition())
                    if center != laser:
                        boot.host.router.add_path(board, copper, net, boot.BACK, [center, laser])
                    boot.host.router.add_path(board, copper, net, shell, [laser, core])
                boot.host.router.add_path(board, copper, net, layer, trace)
                return board.GetLayerName(layer)
    return None


def move_reset_resistor(board, a, b):
    resistor = b.GetParentFootprint()
    original = resistor.GetPosition()
    xy = boot.host.router.xy
    pad_locations = {xy(p.GetPosition()) for p in resistor.Pads()}
    for track in board.GetTracks():
        if track.IsOnLayer(boot.BACK) and pad_locations & {xy(track.GetStart()), xy(track.GetEnd())}:
            return None

    anchor = xy(a.GetPosition())
    positions = [(x / 4, y / 4) for x in range(226, 247) for y in range(-14, 12)]
    positions.sort(key=lambda p: math.dist(p, anchor))
    others = [boot.box(f) for f in board.GetFootprints()
              if f.GetLayer() == boot.BACK and f.GetReference() != resistor.GetReference()]
    with boot.host.back_settings(.084, .105):
        for center in positions:
            resistor.SetPosition(boot.host.router.vector(center))
            l, t, r, low = boot.box(resistor)
            if any(l - .15 < x2 and x1 < r + .15 and t - .15 < y2 and y1 < low + .15
                   for x1, y1, x2, y2 in others):
                continue
            copper = boot.pcie.configure_geometry(board)
            clearance = all(copper.clear(boot.BACK, pad.GetNetCode(), xy(pad.GetPosition()),
                                         xy(pad.GetPosition()), .31) for pad in resistor.Pads())
            if not clearance:
                continue
            start, stop = xy(a.GetPosition()), xy(b.GetPosition())
            trace = next((line for line in boot.pcie.geometry_options(start, stop)
                          if boot.host.router.path_clear(copper, boot.BACK, a.GetNetCode(), line)), None)
            if trace:
                boot.host.router.add_path(board, copper, a.GetNet(), boot.BACK, trace)
                return center
    resistor.SetPosition(original)
    return None


def repair(board, report, priority=()):
    count = boot.remove_affected_fill(board)
    lookup = {f.GetReference(): boot.host.pad_set(f) for f in board.GetFootprints()}
    attempts = []
    order = dict(zip(priority, range(len(priority))))
    pending = sorted(report["native_net_copper_islands"].items(),
                     key=lambda item: order.get(item[0], len(order)))
    for signal, islands in pending:
        if islands == 1:
            continue
        pairs = report["required_groups"][signal]
        if len(pairs) != 2:
            continue
        a, b = (lookup[ref][pin] for ref, pin in pairs)
        layer = None
        with boot.host.back_settings(.084, .105):
            copper = boot.pcie.configure_geometry(board)
            for grid in (.22, .16, .12):
                boot.host.router.GRID = grid
                start, stop = (boot.host.router.xy(p.GetPosition()) for p in (a, b))
                points = boot.pcie.single_grid(copper, boot.BACK, a.GetNet(), start, stop)
                if points:
                    boot.host.router.add_path(board, copper, a.GetNet(), boot.BACK, points)
                    layer = "B.Cu"
                    break
        if not layer and boot.route_same_transition(board, a, b):
            layer = "In30.Cu"
        if not layer and offset_transition(board, a, b):
            layer = "In30.Cu"
        if not layer:
            with boot.host.back_settings(.084, .105):
                copper = boot.pcie.configure_geometry(board)
                layer = boot.hdi(board, copper, a, b, {}, allow_dogbone=True)
        if not layer and signal == "N59024024":
            layer = alternate_core(board, a, b)
            if not layer:
                center = move_reset_resistor(board, a, b)
                if center:
                    report["placed"]["R2831"]["center_mm"] = center
                    layer = "B.Cu"
        print(signal, layer, flush=True)
        if layer:
            route = {"signal": signal, "from": pairs[0], "to": pairs[1], "layer": layer}
            attempts.append(route)
    boot.refill(board, count)
    return {**report, "new_connections": [*report["new_connections"], *attempts],
            "targeted_merge_repair": [*report.get("targeted_merge_repair", []), *attempts]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--priority", nargs="*", default=("N59024024",))
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve() or args.output.name.startswith("E1S_12_100x"):
        parser.error("Supply a separate working PCB filename")
    board = boot.pcb.LoadBoard(str(args.source))
    source_report = json.loads(args.source.with_suffix(".boot.json").read_text(encoding="utf-8"))
    result = repair(board, source_report, args.priority)
    if not boot.pcb.SaveBoard(str(args.output), board):
        raise RuntimeError("KiCad failed to save repaired board")
    if args.source.with_suffix(".kicad_pro").exists():
        shutil.copy2(args.source.with_suffix(".kicad_pro"), args.output.with_suffix(".kicad_pro"))
    result["native_net_copper_islands"] = boot.verify(boot.pcb.LoadBoard(str(args.output)), result)
    args.output.with_suffix(".boot.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
