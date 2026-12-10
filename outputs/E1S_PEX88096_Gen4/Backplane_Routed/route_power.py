"""Add the backplane's split 12 V distribution and its return planes."""

from collections import defaultdict
import math

import pcbnew as pcb


CLEARANCE = 0.16
ZONE_EDGE_GAP = 0.50
GROUND_LAYERS = tuple(getattr(pcb, f"In{i}_Cu") for i in range(1, 22, 2))


def point(position):
    return pcb.ToMM(position.x), pcb.ToMM(position.y)


def coord(x, y):
    return pcb.VECTOR2I(pcb.FromMM(x), pcb.FromMM(y))


def bounds(box):
    return (*point(box.GetOrigin()), *point(box.GetEnd()))


def rectangle(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def margin(points, amount):
    xs, ys = zip(*points)
    return min(xs) - amount, min(ys) - amount, max(xs) + amount, max(ys) + amount


def polygon_zone(board, net, layer, vertices, priority=0, min_width=0.20):
    zone = pcb.ZONE(board)
    zone.SetLayer(layer)
    zone.SetNet(net)
    zone.SetAssignedPriority(priority)
    zone.SetPadConnection(pcb.ZONE_CONNECTION_FULL)
    zone.SetLocalClearance(pcb.FromMM(CLEARANCE))
    zone.SetMinThickness(pcb.FromMM(min_width))
    zone.SetIslandRemovalMode(pcb.ISLAND_REMOVAL_MODE_ALWAYS)
    outline = zone.Outline()
    outline.NewOutline()
    for x, y in vertices:
        outline.Append(pcb.FromMM(x), pcb.FromMM(y))
    board.Add(zone)
    return zone


def area_contains(area, xy, extra=0):
    x, y = xy
    return area[0] - extra <= x <= area[2] + extra and area[1] - extra <= y <= area[3] + extra


def segment_hits_box(a, b, area):
    """Clip a segment against an axis-aligned box."""
    near, far = 0.0, 1.0
    for i in range(2):
        delta = b[i] - a[i]
        if abs(delta) < 1e-9:
            if not area[i] <= a[i] <= area[i + 2]:
                return False
            continue
        q0, q1 = sorted(((area[i] - a[i]) / delta, (area[i + 2] - a[i]) / delta))
        near, far = max(near, q0), min(far, q1)
        if near > far:
            return False
    return True


def segment_point_distance(a, b, center):
    vector = b[0] - a[0], b[1] - a[1]
    squared_length = vector[0] ** 2 + vector[1] ** 2
    if not squared_length:
        return math.dist(a, center)
    projection = ((center[0] - a[0]) * vector[0] + (center[1] - a[1]) * vector[1]) / squared_length
    t = max(0.0, min(1.0, projection))
    return math.dist(center, (a[0] + t * vector[0], a[1] + t * vector[1]))


def add_track(board, net, start, end, width):
    if start == end:
        return
    track = pcb.PCB_TRACK(board)
    track.SetLayer(pcb.F_Cu)
    track.SetNet(net)
    track.SetWidth(pcb.FromMM(width))
    track.SetStart(coord(*start))
    track.SetEnd(coord(*end))
    board.Add(track)


class Clearances:
    """Local lookup of foreign pads, through vias and existing routes."""

    def __init__(self, all_pads, tracks, edge_limits):
        self.grid = defaultdict(list)
        self.edge_limits = edge_limits
        self.vias = []
        for pad in all_pads:
            attribute = pad.GetAttribute()
            layer = None if attribute in (pcb.PAD_ATTRIB_PTH, pcb.PAD_ATTRIB_NPTH) else pad.GetLayer()
            if layer is not None and not pad.GetLayerSet().Contains(pcb.F_Cu):
                continue
            self.index(pad.GetNetCode(), layer, bounds(pad.GetBoundingBox()))
        for track in tracks:
            if isinstance(track, pcb.PCB_VIA):
                position = point(track.GetPosition())
                diameter = pcb.ToMM(track.GetWidth(pcb.F_Cu))
                self.vias.append((track.GetNetCode(), position, diameter))
                self.index(track.GetNetCode(), None, bounds(track.GetBoundingBox()),
                           (position, position, diameter / 2))
            else:
                a, b = point(track.GetStart()), point(track.GetEnd())
                radius = pcb.ToMM(track.GetWidth()) / 2
                self.index(track.GetNetCode(), track.GetLayer(), bounds(track.GetBoundingBox()), (a, b, radius))

    @staticmethod
    def cells(area):
        for x in range(math.floor(area[0] / 3), math.floor(area[2] / 3) + 1):
            for y in range(math.floor(area[1] / 3), math.floor(area[3] / 3) + 1):
                yield x, y

    def index(self, net, layer, box, segment=None):
        for cell in self.cells(box):
            self.grid[cell].append((net, layer, box, segment))

    def disk_clear(self, center, radius, net, clearance=CLEARANCE, via_in_pad=False):
        area = margin([center], radius + clearance)
        if not area_contains(self.edge_limits, area[:2]) or not area_contains(self.edge_limits, area[2:]):
            return False
        for existing_net, other, diameter in self.vias:
            # Even collinear same-net drills need an intact copper annulus.
            if math.dist(center, other) < radius + diameter / 2 + (0.08 if net == existing_net else clearance):
                return False
        x, y = center
        checked = set()
        for cell in self.cells(area):
            for obstacle in self.grid[cell]:
                if obstacle in checked:
                    continue
                checked.add(obstacle)
                if obstacle[3] is not None:
                    if obstacle[0] == net:
                        continue
                    a, b, trace_radius = obstacle[3]
                    if segment_point_distance(a, b, center) < radius + clearance + trace_radius:
                        return False
                    continue
                if via_in_pad and obstacle[0] == net:
                    continue
                x0, y0, x1, y1 = obstacle[2]
                extra = 0.0 if obstacle[0] == net else clearance
                if math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1)) < radius + extra:
                    return False
        return True

    def top_path_clear(self, a, b, width, net):
        radius = width / 2 + CLEARANCE
        checked = set()
        for cell in self.cells(margin((a, b), radius)):
            for obstacle in self.grid[cell]:
                code, layer, (x0, y0, x1, y1), _ = obstacle
                if code == net or layer not in (None, pcb.F_Cu) or obstacle in checked:
                    continue
                checked.add(obstacle)
                if segment_hits_box(a, b, (x0 - radius, y0 - radius, x1 + radius, y1 + radius)):
                    return False
        return True

    def add_via(self, board, net, xy, drill, diameter, filled=False):
        via = pcb.PCB_VIA(board)
        via.SetViaType(pcb.VIATYPE_THROUGH)
        via.SetLayerPair(pcb.F_Cu, pcb.B_Cu)
        via.SetPosition(coord(*xy))
        via.SetNet(net)
        via.SetWidth(pcb.FromMM(diameter))
        via.SetDrill(pcb.FromMM(drill))
        if filled:
            via.SetPrimaryDrillFilledFlag(True)
            via.SetPrimaryDrillCappedFlag(True)
        board.Add(via)
        code = net.GetNetCode()
        self.vias.append((code, xy, diameter))
        self.index(code, None, margin([xy], diameter / 2), (xy, xy, diameter / 2))

    def track(self, board, net, a, b, width):
        add_track(board, net, a, b, width)
        self.index(net.GetNetCode(), pcb.F_Cu, margin((a, b), width / 2), (a, b, width / 2))


def perimeter_candidates(area, radius, depth):
    x0, y0, x1, y1 = area
    nx, ny = 2 * max(1, math.ceil((x1 - x0) / 0.76)), 2 * max(1, math.ceil((y1 - y0) / 0.76))
    for i in range(nx + 1):
        x = x0 + (x1 - x0) * i / nx
        yield (x, y0 - radius - depth), (x, y0)
        yield (x, y1 + radius + depth), (x, y1)
    for i in range(ny + 1):
        y = y0 + (y1 - y0) * i / ny
        yield (x0 - radius - depth, y), (x0, y)
        yield (x1 + radius + depth, y), (x1, y)


def tap(board, clearances, pad, allowed, number, drill, diameter, width):
    """Escape a surface pad to its assigned plane, avoiding via-in-pad."""
    net = pad.GetNet()
    code = pad.GetNetCode()
    center = point(pad.GetPosition())
    x0, y0, x1, y1 = bounds(pad.GetBoundingBox())
    radius = diameter / 2
    actual = 0
    candidates = []
    for distance in (0.06, 0.24, 0.47, 0.75, 1.10, 1.55):
        for via_point, contact in perimeter_candidates((x0, y0, x1, y1), radius, distance):
            candidates.append((math.dist(center, via_point), via_point, contact))
    for _, via_point, contact in sorted(candidates):
        if allowed is not None and not area_contains(allowed, via_point, -radius):
            continue
        if not clearances.disk_clear(via_point, radius, code):
            continue
        # Keep the trace endpoint owned by the pad while checking the exposed span.
        if not clearances.top_path_clear(contact, via_point, width, code):
            continue
        anchor = (0.38 * center[0] + 0.62 * contact[0], 0.38 * center[1] + 0.62 * contact[1])
        clearances.track(board, net, anchor, via_point, width)
        clearances.add_via(board, net, via_point, drill, diameter)
        actual += 1
        if actual == number:
            break
    return actual


def regulator_switch_node(board, clearances, pads, net):
    inputs = [pads["U1", str(pin)][0] for pin in (1, 2, 3)]
    coil = pads["L1", "1"][0]
    centers = [point(pad.GetPosition()) for pad in inputs]
    out_x, out_y = point(coil.GetPosition())
    _, y0 = centers[0]
    if centers[0][0] > out_x:
        return False
    paths = [((x, y), (out_x, y), 0.20) for x, y in centers]
    paths.append(((out_x, y0), (out_x, out_y), 0.60))
    if not all(clearances.top_path_clear(a, b, width, net.GetNetCode()) for a, b, width in paths):
        return False
    for a, b, width in paths:
        clearances.track(board, net, a, b, width)
    return True


def filled_transfers(board, clearances, pad, allowed, count):
    """Reserve filled and capped .45/.20 through vias in power pads."""
    net = pad.GetNet()
    x, y = point(pad.GetPosition())
    pin = pad.GetNumber()
    if pin == "17":
        via_centers = [(x + dx, y + dy) for dx in (-0.41, 0.41) for dy in (-0.41, 0.41)]
    elif pin == "5":
        via_centers = [(x, y + dy) for dy in (-0.90, 0.90, 0.0, -0.60, 0.60)]
    elif pin == "6":
        via_centers = [(x, y + dy) for dy in (-0.30, 0.30, 0.0, -0.60, 0.60, -0.90, 0.90)]
    else:
        y0, y1 = bounds(pad.GetBoundingBox())[1::2]
        via_centers = [(x, candidate_y) for candidate_y in (y, y0 + 0.20, y1 - 0.20)]
    placed = 0
    for xy in via_centers:
        if allowed is not None and not area_contains(allowed, xy, -0.225):
            continue
        if clearances.disk_clear(xy, 0.225, net.GetNetCode(), clearance=0.12, via_in_pad=True):
            clearances.add_via(board, net, xy, 0.20, 0.45, filled=True)
            placed += 1
            if placed == count:
                break
    return placed


def route_power(board, components, pads, nets):
    """Place copper and connect power nets. Caller fills zones and runs DRC."""
    all_pads = [pad for component in components.values() for pad in component.Pads()]
    by_net = defaultdict(list)
    owners = {}
    for (ref, pin), group in pads.items():
        for pad in group:
            if pad.GetNetCode() > 0:
                by_net[pad.GetNetname()].append(pad)
                owners[id(pad)] = (ref, pin)
    x0, y0, x1, y1 = bounds(board.GetBoardEdgesBoundingBox())
    inside = x0 + ZONE_EDGE_GAP, y0 + ZONE_EDGE_GAP, x1 - ZONE_EDGE_GAP, y1 - ZONE_EDGE_GAP
    split = (x0 + x1) / 2
    # The x split is checked against each load instead of inferred from pin names.
    bank_a, bank_b = "/V12_MAIN_A", "/V12_MAIN_B"
    names = {"/GND": None}
    for layer in GROUND_LAYERS:
        polygon_zone(board, nets["/GND"], layer, rectangle(*inside))
    top = min(point(p.GetPosition())[1] for name in (bank_a, bank_b) for p in by_net[name]) - 3.0
    rail_areas = {
        bank_a: (inside[0], top, split - 0.5, inside[3]),
        bank_b: (split + 0.5, top, inside[2], inside[3]),
    }
    for name, area in rail_areas.items():
        if not all(area_contains(area, point(p.GetPosition())) for p in by_net[name]):
            raise ValueError(f"Placement straddles the 12 V bank boundary for {name}")
        polygon_zone(board, nets[name], pcb.B_Cu, rectangle(*area), min_width=0.50)
        names[name] = area

    for name in ("/VIN_A", "/VIN_B"):
        area = margin([point(p.GetPosition()) for p in by_net[name]], 3.0)
        area = area[0], area[1], area[2], min(area[3], inside[3])
        polygon_zone(board, nets[name], pcb.B_Cu, rectangle(*area), priority=2, min_width=0.55)
        names[name] = area

    auxiliary = "/V3V3_AUX"
    aux_top = min(point(p.GetPosition())[1] for p in by_net[auxiliary]) - 2
    names[auxiliary] = inside[0], aux_top, inside[2], inside[3]
    # Existing In16 signal crossovers retain clearance; their adjacent reference
    # planes stay on In15 and In17.
    polygon_zone(board, nets[auxiliary], pcb.In16_Cu, rectangle(*names[auxiliary]))

    slots = sorted(name for name in nets if name.endswith("/V12_SLOT"))
    if len(slots) != 12:
        raise ValueError(f"Expected 12 distinct protected slot rails, got {len(slots)}")
    for name in slots:
        area = margin([point(p.GetPosition()) for p in by_net[name]], 2.0)
        polygon_zone(board, nets[name], pcb.In14_Cu, rectangle(*area), min_width=0.32)
        names[name] = area

    clearances = Clearances(all_pads, list(board.GetTracks()), inside)
    switch_node = regulator_switch_node(board, clearances, pads, nets["/AUX_SW"])
    via_total = 0
    filled_via_total = 0
    missing = []
    connected_grounds = set()
    connector_ground_stitches = 0
    # Establish high-current transfers first so optional logic taps cannot
    # occupy their launch locations.
    for name in ("/VIN_A", "/VIN_B", bank_a, bank_b, *slots, auxiliary, "/GND"):
        for pad in sorted(by_net[name], key=lambda item: (*owners[id(item)], point(item.GetPosition()))):
            if pad.GetAttribute() != pcb.PAD_ATTRIB_SMD:
                continue
            ref, pin = owners[id(pad)]
            if name == "/GND" and ref.startswith("JH") and pin.startswith("B"):
                mate = (ref, "A" + pin[1:])
                if mate in connected_grounds:
                    a, b = point(pads[mate][0].GetPosition()), point(pad.GetPosition())
                    if clearances.top_path_clear(a, b, 0.16, pad.GetNetCode()):
                        clearances.track(board, pad.GetNet(), a, b, 0.16)
                        connector_ground_stitches += 1
                        continue
            if ref in ("F1", "F2"):
                need, drill, diameter, width = 10, 0.35, 0.68, 0.55
            elif (ref.startswith("U") and ref.endswith("01") and pin in ("5", "6")) or (ref == "U1" and pin == "17"):
                need = 4 if pin == "17" else 2
                placed = filled_transfers(board, clearances, pad, names[name], need)
                via_total += placed
                filled_via_total += placed
                if placed < need:
                    missing.append((ref, pin, name, placed, need))
                continue
            elif ref == "L1":
                need, drill, diameter, width = 3, 0.23, 0.46, 0.22
            else:
                need, drill, diameter, width = 1, 0.20, 0.45, 0.13
            placed = tap(board, clearances, pad, names[name], need, drill, diameter, width)
            if placed == 0 and ref.startswith("JH") and name == "/GND":
                placed = filled_transfers(board, clearances, pad, None, 1)
                filled_via_total += placed
            via_total += placed
            if placed > 0 and name == "/GND":
                connected_grounds.add((ref, pin))
            if placed < need:
                missing.append((ref, pin, name, placed, need))
    return {
        "ground_layers": [board.GetLayerName(layer) for layer in GROUND_LAYERS],
        "bank_layer": "B.Cu",
        "aux_layer": "In16.Cu",
        "slot_layer": "In14.Cu",
        "nominal_load_per_bank_a_at_12v": 12.5,
        "root_switch_node": switch_node,
        "power_vias": via_total,
        "filled_and_capped_vias": filled_via_total,
        "connector_ground_stitches": connector_ground_stitches,
        "short_transfers": missing,
    }
