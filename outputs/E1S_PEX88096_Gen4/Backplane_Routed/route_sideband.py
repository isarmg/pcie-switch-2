"""Route the slower I/O and slot controls around existing pads and PCIe routes."""

from collections import defaultdict
from heapq import heappop, heappush
from itertools import count
import math

import pcbnew as pcb


TOP = pcb.F_Cu
INNER = pcb.In18_Cu
ROUTING_LAYERS = (TOP, INNER, pcb.In20_Cu)
CLEARANCE = 0.125
HOLE_CLEARANCE = 0.255
WIDTH = 0.13
VIA = 0.45
DRILL = 0.20
GRID = 0.35
BIN = 3.0
EPS = 1e-6
SIDEBAND = (
    "AIC_DET_N", "AIC_RESET_N", "SW_RESET_N", "SLOT_PERST_N", "SLOT_PRSNT_N",
    "SLOT_PWRDIS", "SLOT_SMRST_N",
)
LOCAL = (
    "AUX_PG", "AUX_SS",
    "BANK_A_SENSE", "BANK_A_OK", "BANK_A_ENABLE",
    "BANK_B_SENSE", "BANK_B_OK", "BANK_B_CT", "BANK_B_ENABLE",
    "SLOT_UVLO", "EN_FAST_K", "SLOT_FAULT_N", "ILM", "OVLO", "DVDT", "V12_SENSE", "RESET_CT",
)
OPTIONAL = ("SLOT_CLKREQ_N", "AIC_SCL", "AIC_SDA", "SLOT_SCL", "SLOT_SDA")
DIRECTIONS = [(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if (x, y) != (0, 0)]
HARNESS_KEEPOUTS = (
    (11.125, -15.35, 12.125, -9.65),
    (10.345, -9.65, 12.125, -6.25),
)


def mm(value):
    return pcb.ToMM(value)


def xy(point):
    return round(mm(point.x), 6), round(mm(point.y), 6)


def vector(point):
    return pcb.VECTOR2I(*(round(a * pcb.FromMM(1)) for a in point))


def bounds(a, b, margin=0.0):
    return (min(a[0], b[0]) - margin, min(a[1], b[1]) - margin,
            max(a[0], b[0]) + margin, max(a[1], b[1]) + margin)


def segment_to_point(a, b, p):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return math.dist(a, p)
    u = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length_sq
    t = max(0.0, min(1.0, u))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def cross(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def touches_box(a, b, box):
    """Conservative segment-vs-rectangle test with clipped parameter interval."""
    lo, hi = 0.0, 1.0
    for axis in (0, 1):
        start, delta = a[axis], b[axis] - a[axis]
        low, high = box[axis], box[axis + 2]
        if abs(delta) <= EPS:
            if not low <= start <= high:
                return False
            continue
        u, v = sorted(((low - start) / delta, (high - start) / delta))
        lo, hi = max(lo, u), min(hi, v)
        if lo > hi:
            return False
    return True


def segment_distance(a, b, c, d):
    if (touches_box(a, b, bounds(c, d))
            and touches_box(c, d, bounds(a, b))
            and cross(a, b, c) * cross(a, b, d) <= 0
            and cross(c, d, a) * cross(c, d, b) <= 0):
        return 0.0
    return min(segment_to_point(a, b, c), segment_to_point(a, b, d),
               segment_to_point(c, d, a), segment_to_point(c, d, b))


class Copper:
    def __init__(self, board, pads):
        edges = board.GetBoardEdgesBoundingBox()
        self.outline = (mm(edges.GetLeft()), mm(edges.GetTop()), mm(edges.GetRight()), mm(edges.GetBottom()))
        self.maps = {layer: defaultdict(set) for layer in
                     (*ROUTING_LAYERS, "through", "holes", "npth", "smd")}
        self.items = []
        for group in pads.values():
            for pad in group:
                attrs = pad.GetAttribute()
                net = pad.GetNetCode()
                box = pad.GetBoundingBox()
                extent = (mm(box.GetLeft()), mm(box.GetTop()), mm(box.GetRight()), mm(box.GetBottom()))
                if attrs == pcb.PAD_ATTRIB_NPTH:
                    net = -1
                layers = ["through", *(layer for layer in ROUTING_LAYERS
                           if pad.IsOnLayer(layer) or attrs in (pcb.PAD_ATTRIB_NPTH, pcb.PAD_ATTRIB_PTH))]
                self.insert(layers, extent, net, None)
                if attrs in (pcb.PAD_ATTRIB_NPTH, pcb.PAD_ATTRIB_PTH):
                    x, y = xy(pad.GetPosition())
                    dx, dy = xy(pad.GetDrillSize())
                    if round(pad.GetOrientationDegrees()) % 180 == 90:
                        dx, dy = dy, dx
                    hole_box = x - dx / 2, y - dy / 2, x + dx / 2, y + dy / 2
                    hole_layers = ["holes", "npth"] if attrs == pcb.PAD_ATTRIB_NPTH else ["holes"]
                    self.insert(hole_layers, hole_box, -1, None)
                else:
                    self.insert(["smd"], extent, -1, None)
        for footprint in board.GetFootprints():
            if footprint.GetFPID().GetLibItemName() == "U10A474250T":
                self.harness_keepout(footprint)
        for track in board.GetTracks():
            if isinstance(track, pcb.PCB_VIA):
                point = xy(track.GetPosition())
                plated = [layer for layer in ROUTING_LAYERS if track.IsOnLayer(layer)]
                self.trace([*plated, "through"], track.GetNetCode(), point, point,
                           mm(track.GetWidth(track.TopLayer())) / 2)
                self.trace(["holes"], -1, point, point, mm(track.GetDrillValue()) / 2)
            else:
                layer = track.GetLayer()
                indexes = ["through", layer] if layer in ROUTING_LAYERS else ["through"]
                self.trace(indexes, track.GetNetCode(), xy(track.GetStart()), xy(track.GetEnd()), mm(track.GetWidth()) / 2)

    def harness_keepout(self, footprint):
        """Respect the four Amphenol copper keepouts around the retention posts."""
        x0, y0 = xy(footprint.GetPosition())
        angle = math.radians(footprint.GetOrientationDegrees())
        cosine, sine = math.cos(angle), math.sin(angle)
        for left, top, right, bottom in HARNESS_KEEPOUTS:
            for side in (-1, 1):
                corners = [(x0 + side * x * cosine + y * sine, y0 - side * x * sine + y * cosine)
                           for x in (left, right) for y in (top, bottom)]
                xs, ys = zip(*corners)
                box = min(xs), min(ys), max(xs), max(ys)
                self.insert([*ROUTING_LAYERS, "through"], box, -1, None)

    @staticmethod
    def bins(extent):
        left, top, right, bottom = [math.floor(v / BIN) for v in extent]
        return ((x, y) for x in range(left, right + 1) for y in range(top, bottom + 1))

    def insert(self, layers, extent, net, line):
        index = len(self.items)
        self.items.append((extent, net, line))
        bins = tuple(self.bins(extent))
        for layer in layers:
            for cell in bins:
                self.maps[layer][cell].add(index)

    def trace(self, layers, net, a, b, radius):
        self.insert(layers, bounds(a, b, radius), net, (a, b, radius))

    def clear(self, layer, code, a, b, added_radius):
        edge_margin = 0.53 + added_radius
        edges = self.outline
        for x, y in (a, b):
            if not (edges[0] + edge_margin <= x <= edges[2] - edge_margin
                    and edges[1] + edge_margin <= y <= edges[3] - edge_margin):
                return False
        if layer in (*ROUTING_LAYERS, "through") and not self.clear_obstacles(
                "npth", code, a, b, added_radius + HOLE_CLEARANCE):
            return False
        return self.clear_obstacles(layer, code, a, b, added_radius + CLEARANCE)

    def clear_obstacles(self, layer, code, a, b, margin):
        total = set()
        for cell in self.bins(bounds(a, b, margin)):
            total.update(self.maps[layer].get(cell, ()))
        for extent, other, line in (self.items[i] for i in total):
            if other == code and code > 0:
                continue
            padded = (extent[0] - margin, extent[1] - margin, extent[2] + margin, extent[3] + margin)
            if not touches_box(a, b, padded):
                continue
            if line is None:
                return False
            c, d, width = line
            if segment_distance(a, b, c, d) < margin + width - EPS:
                return False
        return True


def path_clear(copper, layer, code, points):
    return all(copper.clear(layer, code, a, b, WIDTH / 2) for a, b in zip(points, points[1:]))


def paths(a, b):
    x1, y1 = a
    x2, y2 = b
    return ([a, b], [a, (x1, y2), b], [a, (x2, y1), b])


def length(points):
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def integer(point):
    return tuple(round(a / GRID) for a in point)


def precise(point):
    return tuple(round(a * GRID, 6) for a in point)


def local_routes(copper, code, origin, targets, max_routes=1):
    size = 0.105
    queue = []
    previous = {(0, 0): None}
    best = {(0, 0): 0.0}
    visit = count()
    results = {}

    def as_xy(node):
        return origin[0] + size * node[0], origin[1] + size * node[1]

    goals = defaultdict(list)
    for key, point in targets.items():
        sx, sy = (round((u - v) / size) for u, v in zip(point, origin))
        if copper.clear(TOP, code, as_xy((sx, sy)), point, WIDTH / 2):
            goals[sx, sy].append(key)
    if not goals:
        return results
    x1 = min(0, *(x for x, _ in goals)) - 22
    y1 = min(0, *(y for _, y in goals)) - 22
    x2 = max(0, *(x for x, _ in goals)) + 22
    y2 = max(0, *(y for _, y in goals)) + 22

    def estimate(node):
        return 1.2 * min(math.dist(node, goal) for goal in goals)

    heappush(queue, (estimate((0, 0)), next(visit), 0.0, (0, 0)))
    expanded = 0
    checked = {}
    while queue and goals and len(results) < max_routes:
        _, _, cost, node = heappop(queue)
        if cost > best[node] + EPS:
            continue
        if node in goals:
            points = [node]
            while previous[points[-1]] is not None:
                points.append(previous[points[-1]])
            routed = [as_xy(p) for p in reversed(points)]
            for key in goals.pop(node):
                results[key] = compact_line(routed + [targets[key]])
            if not goals or len(results) >= max_routes:
                break
        expanded += 1
        if expanded > 2700:
            break
        a = as_xy(node)
        for dx, dy in DIRECTIONS:
            nxt = node[0] + dx, node[1] + dy
            if not (x1 <= nxt[0] <= x2 and y1 <= nxt[1] <= y2):
                continue
            cost_next = cost + (1.4 if dx and dy else 1.0)
            if cost_next >= best.get(nxt, math.inf) - EPS:
                continue
            b = as_xy(nxt)
            allowed = checked.get(nxt)
            if allowed is None:
                allowed = copper.clear(TOP, code, b, b, WIDTH / 2)
                checked[nxt] = allowed
            if not allowed or not copper.clear(TOP, code, a, b, WIDTH / 2):
                continue
            best[nxt] = cost_next
            previous[nxt] = node
            heappush(queue, (cost_next + estimate(nxt), next(visit), cost_next, nxt))
    return results


def compact_line(points):
    result = []
    for point in points:
        if result and math.dist(result[-1], point) <= EPS:
            continue
        if len(result) >= 2 and abs(cross(result[-2], result[-1], point)) < EPS:
            result[-1] = point
        else:
            result.append(point)
    return result


def escape(copper, code, pad, target):
    origin = xy(pad.GetPosition())
    bbox = pad.GetBoundingBox()
    pad_box = mm(bbox.GetLeft()), mm(bbox.GetTop()), mm(bbox.GetRight()), mm(bbox.GetBottom())
    results = {}
    via_sites = {}

    def available(cell):
        px, py = precise(cell)
        h = 0.27
        if pad_box[0] - h < px < pad_box[2] + h and pad_box[1] - h < py < pad_box[3] + h:
            return False
        point = px, py
        return (copper.clear("through", code, point, point, VIA / 2)
                and copper.clear("holes", -1, point, point, DRILL / 2 + (0.25 - CLEARANCE))
                and copper.clear("smd", -1, point, point, VIA / 2))

    for step in (0.9, 1.35, 1.8, 2.25, 3.0):
        for dx, dy in DIRECTIONS:
            cell = integer((origin[0] + step * dx, origin[1] + step * dy))
            point = precise(cell)
            if cell in results:
                continue
            if not available(cell):
                continue
            via_sites[cell] = point
            for option in sorted(paths(origin, point), key=length):
                if path_clear(copper, TOP, code, option):
                    results[cell] = option
                    break
    if not results and via_sites:
        results = local_routes(copper, code, origin, via_sites, max_routes=5)
    if not results:
        column, row = integer(origin)
        alternatives = [(column + i, row + j) for i in range(-10, 11) for j in range(-10, 11)]
        alternatives.sort(key=lambda cell: math.dist(origin, precise(cell)) + .2 * math.dist(target, precise(cell)))
        extra = {}
        for cell in alternatives:
            if cell not in via_sites and available(cell):
                extra[cell] = precise(cell)
                if len(extra) >= 40:
                    break
        if extra:
            results = local_routes(copper, code, origin, extra, max_routes=5)
    nearby = sorted(results, key=lambda p: length(results[p]) + 0.20 * math.dist(precise(p), target))
    return {p: results[p] for p in nearby[:10]}


def grid_route(copper, layer, code, starts, goals):
    goal_points = tuple(precise(p) for p in goals)
    seq = count()
    queue = []
    previous = {}
    best = {}
    x1 = min(p[0] for p in (*starts, *goals)) - 32
    y1 = min(p[1] for p in (*starts, *goals)) - 32
    x2 = max(p[0] for p in (*starts, *goals)) + 32
    y2 = max(p[1] for p in (*starts, *goals)) + 32
    points_open = {}

    def estimate(cell):
        point = precise(cell)
        # Weight the distance slightly to prefer straight paths and constrain search.
        return 1.15 * min(math.dist(point, goal) for goal in goal_points)

    for start, trace in starts.items():
        cost = length(trace)
        best[start] = cost
        previous[start] = None
        heappush(queue, (cost + estimate(start), next(seq), cost, start))
    expanded = 0
    while queue:
        _, _, cost, at = heappop(queue)
        if cost > best[at] + EPS:
            continue
        if at in goals:
            path = [at]
            while previous[path[-1]] is not None:
                path.append(previous[path[-1]])
            return list(reversed(path))
        expanded += 1
        if expanded > 10000:
            return None
        a = precise(at)
        for dx, dy in DIRECTIONS:
            nxt = at[0] + dx, at[1] + dy
            if not (x1 <= nxt[0] <= x2 and y1 <= nxt[1] <= y2):
                continue
            new_cost = cost + (GRID if dx == 0 or dy == 0 else GRID * math.sqrt(2))
            if new_cost >= best.get(nxt, math.inf) - EPS:
                continue
            b = precise(nxt)
            allowed = points_open.get(nxt)
            if allowed is None:
                allowed = copper.clear(layer, code, b, b, WIDTH / 2)
                points_open[nxt] = allowed
            if not allowed or not copper.clear(layer, code, a, b, WIDTH / 2):
                continue
            previous[nxt] = at
            best[nxt] = new_cost
            heappush(queue, (new_cost + estimate(nxt), next(seq), new_cost, nxt))
    return None


def simplified(copper, layer, code, points):
    """Collapse grid routes to clear line segments without touching other copper."""
    result = [points[0]]
    i = 0
    while i < len(points) - 1:
        j = len(points) - 1
        while j > i + 1 and not copper.clear(layer, code, points[i], points[j], WIDTH / 2):
            j -= 1
        result.append(points[j])
        i = j
    return result


def add_path(board, copper, net, layer, points):
    code = net.GetNetCode()
    for a, b in zip(points, points[1:]):
        if math.dist(a, b) <= EPS:
            continue
        item = pcb.PCB_TRACK(board)
        item.SetLayer(layer)
        item.SetWidth(pcb.FromMM(WIDTH))
        item.SetNet(net)
        item.SetStart(vector(a))
        item.SetEnd(vector(b))
        board.Add(item)
        copper.trace([layer, "through"], code, a, b, WIDTH / 2)


def add_via(board, copper, net, point):
    item = pcb.PCB_VIA(board)
    item.SetViaType(pcb.VIATYPE_THROUGH)
    item.SetPosition(vector(point))
    item.SetWidth(pcb.FromMM(VIA))
    item.SetDrill(pcb.FromMM(DRILL))
    item.SetLayerPair(TOP, pcb.B_Cu)
    item.SetNet(net)
    board.Add(item)
    copper.trace([*ROUTING_LAYERS, "through"], net.GetNetCode(), point, point, VIA / 2)
    copper.trace(["holes"], -1, point, point, DRILL / 2)


def connect(board, copper, net, first, second):
    a, b = xy(first.GetPosition()), xy(second.GetPosition())
    code = net.GetNetCode()
    for option in sorted(paths(a, b), key=length):
        if path_clear(copper, TOP, code, option):
            add_path(board, copper, net, TOP, option)
            return 0
    if math.dist(a, b) < 9.0:
        local = local_routes(copper, code, a, {b: b})
        if b in local and path_clear(copper, TOP, code, local[b]):
            add_path(board, copper, net, TOP, local[b])
            return 0
    starts, goals = escape(copper, code, first, b), escape(copper, code, second, a)
    if not starts or not goals:
        return None
    choices = sorted(((length(xs) + length(ys) + math.dist(precise(s), precise(t)), s, t)
                      for s, xs in starts.items() for t, ys in goals.items()))
    for layer in ROUTING_LAYERS[1:]:
        direct = next(((s, t) for _, s, t in choices
                       if (s == t or math.dist(precise(s), precise(t)) >= DRILL + 0.25)
                       and copper.clear(layer, code, precise(s), precise(t), WIDTH / 2)), None)
        route = list(direct) if direct else grid_route(copper, layer, code, starts, goals)
        if route and (route[0] == route[-1]
                      or math.dist(precise(route[0]), precise(route[-1])) >= DRILL + 0.25):
            break
    else:
        return None
    alane, blane = precise(route[0]), precise(route[-1])
    add_path(board, copper, net, TOP, starts[route[0]])
    add_path(board, copper, net, TOP, goals[route[-1]])
    add_via(board, copper, net, alane)
    if alane != blane:
        add_via(board, copper, net, blane)
        add_path(board, copper, net, layer, simplified(copper, layer, code, [precise(p) for p in route]))
    return 1 if alane == blane else 2


def routes_for_net(board, copper, net, endpoints):
    representatives = list(range(len(endpoints)))
    points = [xy(p.GetPosition()) for p in endpoints]
    vias = 0
    connections = 0
    choices = sorted((math.dist(points[i], points[j]), i, j)
                     for i in range(len(points)) for j in range(i + 1, len(points)))
    for _, i, j in choices:
        first, second = representatives[i], representatives[j]
        if first == second:
            continue
        result = connect(board, copper, net, endpoints[i], endpoints[j])
        if result is None:
            continue
        representatives = [first if member == second else member for member in representatives]
        vias += result
        connections += 1
        if connections == len(points) - 1:
            break
    return connections, len(points) - 1 - connections, vias


def route_sideband(board, components, pads, nets):
    """Connect each selected sideband net and return explicit failure metrics."""
    assert board.GetCopperLayerCount() >= 22, "In20.Cu requires at least 22 copper layers"
    copper = Copper(board, pads)
    pads_by_code = defaultdict(list)
    for (ref, _), pad_items in pads.items():
        for pad in pad_items:
            if pad.GetNetCode() > 0:
                pads_by_code[pad.GetNetCode()].append((ref, pad))
    by_name = {name: i for i, name in enumerate(SIDEBAND + LOCAL + OPTIONAL)}

    def position(item):
        suffix = item[0].rsplit("/", 1)[-1]
        role = suffix[4:] if suffix.startswith("S") and suffix[1:3].isdigit() else suffix
        if role == "ILM" and "/Slot_03/" in item[0]:
            # Reserve the short U301-to-R305 launch before UVLO wraps around U301.
            return by_name["SLOT_UVLO"] - 0.5, item[0]
        return by_name.get(role, math.inf), item[0]

    completed = []
    incomplete = []
    added_edges = 0
    vias = 0
    for name, net in sorted(nets.items(), key=position):
        order, _ = position((name, net))
        endpoints = pads_by_code.get(net.GetNetCode(), [])
        if order == math.inf or len(endpoints) < 2:
            continue
        endpoints.sort(key=lambda item: (not item[0].startswith("JH"), item[0]))
        connected, unconnected, new_vias = routes_for_net(board, copper, net, [pad for _, pad in endpoints])
        added_edges += connected
        vias += new_vias
        if unconnected:
            incomplete.append({"net": name, "remaining_pads": unconnected})
        else:
            completed.append(name)
    return {"complete_nets": completed, "incomplete_nets": incomplete,
            "connections_added": added_edges, "vias_added": vias}
