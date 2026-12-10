"""Place PCIe escapes and route the mapped pairs on the compact motherboard."""

from collections import defaultdict
from itertools import permutations
import math
from pathlib import Path

import pcbnew as p

import build_compact as compact


geometry = compact.reference.sideband
LAYERS = tuple(getattr(p, f"In{i}_Cu") for i in range(2, 29, 2))
FACES = (p.F_Cu, p.B_Cu)
TRANSITION = {p.F_Cu: p.In1_Cu, p.B_Cu: p.In30_Cu}
REPAIR_LAYER = p.In5_Cu
CORE = (p.In1_Cu, *LAYERS, REPAIR_LAYER, p.In30_Cu)
WIDTH = .10
CLEARANCE = .082
DRILL = .15
DIAMETER = .30
LASER_DRILL = .10
LASER_LAND = .20
PAIR_AXIS_DISTANCE = .235


def endpoint(pad):
    return (pad.GetParentFootprint().GetReference(), pad.GetNumber())


def configure_geometry(board):
    geometry.ROUTING_LAYERS = (*FACES, *CORE)
    geometry.WIDTH = WIDTH
    geometry.CLEARANCE = CLEARANCE
    geometry.HOLE_CLEARANCE = .105
    geometry.TOP = p.F_Cu
    pads = {(f.GetReference(), str(i)): [pad] for f in board.GetFootprints()
            for i, pad in enumerate(f.Pads())}
    return geometry.Copper(board, pads)


def offset(point, delta, length):
    return tuple(round(v + d * length, 6) for v, d in zip(point, delta))


def unit(a, b):
    d = math.dist(a, b)
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d) if d else (1, 0)


def center(a, b):
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def orthogonal(a):
    return -a[1], a[0]


def octilinear(a, b):
    """Yield the two single-corner 45-degree paths, shortest first."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    diag = min(abs(dx), abs(dy))
    diagonal = (math.copysign(diag, dx), math.copysign(diag, dy))
    for bend in ((a[0] + diagonal[0], a[1] + diagonal[1]),
                 (b[0] - diagonal[0], b[1] - diagonal[1])):
        yield geometry.compact_line([a, bend, b])


def launch(board, copper, pad, facing):
    net = pad.GetNet()
    code = net.GetNetCode()
    pad_xy = geometry.xy(pad.GetPosition())
    face = next(layer for layer in FACES if pad.IsOnLayer(layer))
    transition = TRANSITION[face]
    if not all(copper.clear(layer, code, pad_xy, pad_xy, LASER_LAND / 2) for layer in (face, transition)):
        return None
    phi = math.atan2(facing[1], facing[0])
    directions = [tuple((math.cos(phi + i * math.pi / 8), math.sin(phi + i * math.pi / 8)))
                  for i in (0, -1, 1, -2, 2, -3, 3, -4, 4, -5, 5, -6, 6, -7, 7, 8)]
    candidates = [pad_xy]
    for distance in (.32, .41, .53, .68, .85, 1.04, 1.24, 1.44, 1.67, 1.92):
        candidates.extend(offset(pad_xy, direction, distance) for direction in directions)
    for at in candidates:
        if not all(copper.clear(layer, code, at, at, DIAMETER / 2) for layer in CORE):
            continue
        if not copper.clear_obstacles("holes", code, at, at, DRILL / 2 + .107):
            continue
        if not copper.clear(transition, code, pad_xy, at, WIDTH / 2):
            continue
        laser_layers = (face, transition) if face == p.F_Cu else (transition, face)
        add_via(board, net, pad_xy, p.VIATYPE_MICROVIA, laser_layers, LASER_LAND, LASER_DRILL)
        copper.trace([face, transition], code, pad_xy, pad_xy, LASER_LAND / 2)
        add_via(board, net, at, p.VIATYPE_BURIED, (p.In1_Cu, p.In30_Cu), DIAMETER, DRILL)
        copper.trace([*CORE, "through"], code, at, at, DIAMETER / 2)
        copper.trace(["holes"], -1, at, at, DRILL / 2)
        geometry.add_path(board, copper, net, transition, [pad_xy, at])
        return at, math.dist(pad_xy, at)
    return None


def add_via(board, net, point, kind, layer_pair, diameter, drill):
    via = p.PCB_VIA(board)
    via.SetViaType(kind)
    via.SetLayerPair(*layer_pair)
    via.SetPosition(geometry.vector(point))
    via.SetWidth(p.FromMM(diameter))
    via.SetDrill(p.FromMM(drill))
    via.SetNet(net)
    via.SetPrimaryDrillFilledFlag(True)
    via.SetPrimaryDrillCappedFlag(True)
    board.Add(via)


def geometry_options(a, b):
    yield [a, b]
    yield from octilinear(a, b)
    for dx, dy in ((0, 1), (1, 0)):
        axis = 0 if dx else 1
        for cut in (.28, .52, .72, .16, .85):
            anchor = a[axis] + (b[axis] - a[axis]) * cut
            c = (anchor, a[1]) if dx else (a[0], anchor)
            d = (anchor, b[1]) if dx else (b[0], anchor)
            yield geometry.compact_line([a, c, d, b])
    amid = center(a, b)
    cross = orthogonal(unit(a, b))
    for distance in (1, -1, 2, -2, 4, -4, 7, -7, 10, -10):
        bend = offset(amid, cross, distance)
        yield [a, bend, b]


def offset_route(spine, side):
    normals = [orthogonal(unit(a, b)) for a, b in zip(spine, spine[1:])]
    delta = side * PAIR_AXIS_DISTANCE / 2
    path = [offset(spine[0], normals[0], delta)]
    for point, a, b in zip(spine[1:-1], normals, normals[1:]):
        correction = 1 + a[0] * b[0] + a[1] * b[1]
        if correction < .25:
            return []
        path.append(offset(point, (a[0] + b[0], a[1] + b[1]), delta / correction))
    return [*path, offset(spine[-1], normals[-1], delta)]


def mutual_clear(first, second):
    return all(geometry.segment_distance(a, b, c, d) >= WIDTH + CLEARANCE - 1e-6
               for a, b in zip(first, first[1:]) for c, d in zip(second, second[1:]))


def coupled_options(a, b):
    """Pair paths share a geometric spine, with each launch neck checked independently."""
    ac, bc = center(*a), center(*b)
    facing = unit(ac, bc)
    launch_side = unit(a[1], a[0])
    receive_side = unit(b[1], b[0])
    for left in (1, -1):
        begin = (left * launch_side[1], -left * launch_side[0])
        end = (left * receive_side[1], -left * receive_side[0])
        for length in (.65, 1.10, 1.80, 2.7):
            start_neck = offset(ac, begin, length)
            finish_neck = offset(bc, end, -length)
            for interior in geometry_options(offset(start_neck, begin, .45), offset(finish_neck, end, -.45)):
                spine = geometry.compact_line([start_neck, *interior, finish_neck])
                pos, neg = offset_route(spine, left), offset_route(spine, -left)
                if pos and neg:
                    yield (geometry.compact_line([a[0], *pos, b[0]]),
                           geometry.compact_line([a[1], *neg, b[1]]))
    aimings = [facing, (1, 0), (-1, 0), (0, 1), (0, -1)]
    for approach, departure in ((facing, facing), *permutations(aimings, 2)):
        for length in (1.35, 2.6, 4.2):
            start = offset(ac, approach, length)
            end = offset(bc, departure, -length)
            for path in geometry_options(start, end):
                for polarity in (1, -1):
                    pos = offset_route(path, polarity)
                    neg = offset_route(path, -polarity)
                    if pos and neg:
                        yield (geometry.compact_line([a[0], *pos, b[0]]),
                               geometry.compact_line([a[1], *neg, b[1]]))


def clear(copper, layer, net, path):
    return geometry.path_clear(copper, layer, net.GetNetCode(), path)


def add_routes(board, copper, layer, nets, paths, launches):
    for net, path in zip(nets, paths):
        geometry.add_path(board, copper, net, layer, path)
    return {"layer": board.GetLayerName(layer), "P_mm": round(geometry.length(paths[0]) + sum(launches[0]), 4),
            "N_mm": round(geometry.length(paths[1]) + sum(launches[1]), 4)}


def copper_pair(board, copper, a, b, nets, layers, necks):
    for ordinal, paths in enumerate(coupled_options(a, b)):
        if ordinal >= 270:
            break
        if not mutual_clear(*paths):
            continue
        for layer in layers:
            if all(clear(copper, layer, net, path) for net, path in zip(nets, paths)):
                result = add_routes(board, copper, layer, nets, paths, necks)
                return {**result, "mode": "coupled_spine"}
    return None


def same_layer_pair(board, copper, a, b, nets, layers, necks):
    """Keep both conductors on one layer when independently escaping dense fields."""
    candidates = [list(geometry_options(start, end)) for start, end in zip(a, b)]
    for layer in layers:
        p_paths = [path for path in candidates[0] if clear(copper, layer, nets[0], path)]
        if not p_paths:
            continue
        n_paths = [path for path in candidates[1] if clear(copper, layer, nets[1], path)]
        options = [(abs(geometry.length(pos) + sum(necks[0]) - geometry.length(neg) - sum(necks[1])), pos, neg)
                   for pos in p_paths for neg in n_paths if mutual_clear(pos, neg)]
        if options:
            _, pos, neg = min(options, key=lambda item: item[0])
            result = add_routes(board, copper, layer, nets, (pos, neg), necks)
            return {**result, "mode": "unconstrained_geometry"}
    return None


def grid_anchors(copper, layer, code, point):
    gx, gy = geometry.integer(point)
    candidates = [(x, y) for x in range(gx - 2, gx + 3) for y in range(gy - 2, gy + 3)]
    candidates.sort(key=lambda cell: math.dist(point, geometry.precise(cell)))
    valid = {}
    for cell in candidates:
        xy = geometry.precise(cell)
        if copper.clear(layer, code, point, xy, WIDTH / 2):
            valid[cell] = [point, xy]
        if len(valid) >= 5:
            break
    return valid


def single_grid(copper, layer, net, start, finish):
    code = net.GetNetCode()
    starts = grid_anchors(copper, layer, code, start)
    goals = grid_anchors(copper, layer, code, finish)
    if not starts or not goals:
        return None
    points = geometry.grid_route(copper, layer, code, starts, goals)
    if points:
        path = [start, *[geometry.precise(cell) for cell in points], finish]
        return geometry.simplified(copper, layer, code, path)
    return None


def grid_pair(board, copper, a, b, nets, layers, necks, *, grid=.30, layer_limit=5):
    """Fallback after aligned spines and simple shared-layer doglegs fail."""
    geometry.GRID = grid
    for layer in layers[:layer_limit]:
        for first in (0, 1):
            last = 1 - first
            path = single_grid(copper, layer, nets[first], a[first], b[first])
            if path is None:
                continue
            old_count = len(copper.items)
            touched = set()
            try:
                for start, end in zip(path, path[1:]):
                    touched.update(copper.bins(geometry.bounds(start, end, WIDTH / 2)))
                    copper.trace([layer], nets[first].GetNetCode(), start, end, WIDTH / 2)
                other = single_grid(copper, layer, nets[last], a[last], b[last])
            finally:
                rolled_back = range(old_count, len(copper.items))
                for bucket in touched:
                    copper.maps[layer][bucket].difference_update(rolled_back)
                del copper.items[old_count:]
            if other is None:
                continue
            paths = (path, other) if first == 0 else (other, path)
            result = add_routes(board, copper, layer, nets, paths, necks)
            return {**result, "mode": "unconstrained_grid"}
    return None


def edge_pair(board, copper, a, b, nets, layers, necks):
    """Test a common open edge corridor if direct trunks are obstructed."""
    lo, hi = copper.outline[1], copper.outline[3]
    nearby = (lo + .85, hi - .85, lo + 1.16, hi - 1.16, lo + 1.42, hi - 1.42)
    rows = sorted(nearby, key=lambda y: sum(abs(p[1] - y) for p in (*a, *b)))
    shifts = (0, -.50, .50, -1, 1, -2, 2, -3, 3)
    for row in rows:
        for sign in (1, -1):
            corridor = (row - sign * PAIR_AXIS_DISTANCE / 2, row + sign * PAIR_AXIS_DISTANCE / 2)
            for layer in layers:
                paths = []
                for src, dest, y, net in zip(a, b, corridor, nets):
                    options = []
                    for shift in shifts:
                        begin = (src[0] + shift, y)
                        if not clear(copper, layer, net, (src, begin)):
                            continue
                        for nudge in shifts:
                            finish = (dest[0] + nudge, y)
                            path = [src, begin, finish, dest]
                            if clear(copper, layer, net, path):
                                options.append(path)
                            if len(options) == 8:
                                break
                        if len(options) == 8:
                            break
                    if not options:
                        break
                    paths.append(options)
                if len(paths) != 2:
                    continue
                for pos in paths[0]:
                    for neg in paths[1]:
                        if mutual_clear(pos, neg):
                            result = add_routes(board, copper, layer, nets, (pos, neg), necks)
                            return {**result, "mode": "edge_corridor"}
    return None


def planned_pairs(board, data_dir):
    parts = {f.GetReference(): compact.reference.pad_map(f) for f in board.GetFootprints()}
    pex, cpu = parts["U9002"], parts["U9001"]
    grouped = defaultdict(dict)
    for row in compact.reference.read_csv(data_dir / "UPSTREAM_X4.csv"):
        label = f"UP_X4_{row['lane']}_{row['direction_at_cpu']}"
        host = cpu[row["cpu_ball"]]
        switch = pex[row["pex_ball"]]
        tx, rx = (host, switch) if row["direction_at_cpu"] == "TX" else (switch, host)
        cap = parts[row["series_cap"]]
        pol = row["polarity"]
        grouped[label + "_TX"][pol] = (tx, cap["1"])
        grouped[label + "_RX"][pol] = (cap["2"], rx)
    if "U9901" not in parts:
        host_clocks = {pad.GetNetname(): pad for pad in cpu.values() if pad.GetNetname().startswith("/UPSTREAM/REFCLK_")}
        for pol, ball in (("P", "AB1"), ("N", "AB2")):
            switch = pex[ball]
            grouped["UP_REFCLK"][pol] = (host_clocks[switch.GetNetname()], switch)
    for row in compact.reference.read_csv(data_dir / "E1S_LANE_MAP.csv"):
        label = f"S{int(row['slot_position_left_to_right']):02d}_{row['lane']}_SW_{row['switch_direction']}"
        switch = pex[row["switch_ball"]]
        slot = parts[row["slot_reference"]][row["slot_pin"]]
        pol = row["polarity"]
        if row["series_capacitor"]:
            cap = parts[row["series_capacitor"]]
            grouped[label + "_TX"][pol] = (switch, cap["1"])
            grouped[label + "_RX"][pol] = (cap["2"], slot)
        else:
            grouped[label][pol] = (slot, switch)
    return grouped


def route_pcie(board, data_dir=Path(__file__).resolve().parent, *, grid_fallback=True):
    copper = configure_geometry(board)
    pairs = planned_pairs(board, data_dir)
    assert len(pairs) == 161
    report = {}
    staged = {}
    # Reserve the dense laser and core launches before laying any long trunks.
    for name, polarities in pairs.items():
        pads = (polarities["P"], polarities["N"])
        for first, last in pads:
            if not first.GetNetCode() or first.GetNetCode() != last.GetNetCode():
                raise RuntimeError(f"{name}: unexpected net at {endpoint(first)} and {endpoint(last)}")
        launch_points = []
        for first, last in pads:
            direction = unit(geometry.xy(first.GetPosition()), geometry.xy(last.GetPosition()))
            launch_points.append((launch(board, copper, first, direction),
                                  launch(board, copper, last, (-direction[0], -direction[1]))))
        if not all(start and end for start, end in launch_points):
            failures = [f"{endpoint(pad)[0]}.{endpoint(pad)[1]}"
                        for pin_pair, points in zip(pads, launch_points)
                        for pad, point in zip(pin_pair, points) if point is None]
            report[name] = {"status": "blocked_escape", "pads": failures}
            continue
        a = tuple(item[0][0] for item in launch_points)
        b = tuple(item[1][0] for item in launch_points)
        necks = tuple(tuple(value[1] for value in item) for item in launch_points)
        nets = tuple(first.GetNet() for first, _ in pads)
        staged[name] = (a, b, necks, nets)
    print(f"PCIe pair escapes: {len(staged)}/{len(pairs)}", flush=True)
    layer_cursor = 0
    blocked = []
    for index, (name, (a, b, necks, nets)) in enumerate(staged.items(), 1):
        choices = LAYERS[layer_cursor:] + LAYERS[:layer_cursor]
        result = copper_pair(board, copper, a, b, nets, choices, necks)
        if result is None:
            result = same_layer_pair(board, copper, a, b, nets, choices, necks)
        if result:
            report[name] = {"status": "closed", **result,
                            "xy_skew_mm": round(abs(result["P_mm"] - result["N_mm"]), 4)}
            layer_cursor = (layer_cursor + 1) % len(LAYERS)
        else:
            report[name] = {"status": "blocked_trunk"}
            blocked.append(name)
        if index % 16 == 0:
            print(f"PCIe trunks attempted: {index}/{len(staged)}", flush=True)
    if grid_fallback:
        print(f"PCIe grid fallback for {len(blocked)} pairs", flush=True)
        for index, name in enumerate(blocked, 1):
            a, b, necks, nets = staged[name]
            choices = LAYERS[layer_cursor:] + LAYERS[:layer_cursor]
            result = grid_pair(board, copper, a, b, nets, choices, necks)
            if result:
                report[name] = {"status": "closed", **result,
                                "xy_skew_mm": round(abs(result["P_mm"] - result["N_mm"]), 4)}
                layer_cursor = (layer_cursor + 1) % len(LAYERS)
            if index % 8 == 0:
                print(f"PCIe grid pairs attempted: {index}/{len(blocked)}", flush=True)
    return report


def continue_pcie(board, report, data_dir=Path(__file__).resolve().parent, *, record=None, fine=False, reserve_only=False):
    """Resolve open trunk routes from the fanout already present on the board."""
    copper = configure_geometry(board)
    pairs = planned_pairs(board, data_dir)
    buried = defaultdict(set)
    necks = defaultdict(dict)
    for item in board.GetTracks():
        code = item.GetNetCode()
        if isinstance(item, p.PCB_VIA):
            if item.GetViaType() == p.VIATYPE_BURIED:
                buried[code].add(geometry.xy(item.GetPosition()))
        elif item.GetLayer() in TRANSITION.values():
            a, b = geometry.xy(item.GetStart()), geometry.xy(item.GetEnd())
            necks[code][a] = b
            necks[code][b] = a

    def access(pad):
        origin = geometry.xy(pad.GetPosition())
        code = pad.GetNetCode()
        for point in buried[code]:
            if math.dist(origin, point) <= .000003:
                return point, 0
        for start, end in necks[code].items():
            if math.dist(origin, start) <= .000003 and end in buried[code]:
                return end, math.dist(origin, end)
        raise RuntimeError(f"No existing core escape at {endpoint(pad)}")

    blocked = [name for name, status in report.items() if status["status"] == "blocked_trunk"]
    layer_cursor = 0
    for index, name in enumerate(blocked, 1):
        pins = (pairs[name]["P"], pairs[name]["N"])
        p_in, p_out = (access(pad) for pad in pins[0])
        n_in, n_out = (access(pad) for pad in pins[1])
        starts, ends = (p_in[0], n_in[0]), (p_out[0], n_out[0])
        lengths = ((p_in[1], p_out[1]), (n_in[1], n_out[1]))
        nets = tuple(pair[0].GetNet() for pair in pins)
        choices = LAYERS[layer_cursor:] + LAYERS[:layer_cursor]
        routed = None
        if reserve_only:
            choices = (REPAIR_LAYER,)
            routed = copper_pair(board, copper, starts, ends, nets, choices, lengths)
            if not routed:
                routed = grid_pair(board, copper, starts, ends, nets, choices, lengths, grid=.15)
        elif fine:
            routed = edge_pair(board, copper, starts, ends, nets, choices, lengths)
            if not routed:
                routed = grid_pair(board, copper, starts, ends, nets, choices, lengths, grid=.15, layer_limit=14)
        else:
            routed = grid_pair(board, copper, starts, ends, nets, choices, lengths)
        if routed:
            report[name] = {"status": "closed", **routed,
                            "xy_skew_mm": round(abs(routed["P_mm"] - routed["N_mm"]), 4)}
            layer_cursor = (layer_cursor + 1) % len(LAYERS)
        if index % 8 == 0:
            print(f"PCIe open trunks tried: {index}/{len(blocked)}", flush=True)
            if record:
                record(board, report)
    return report
