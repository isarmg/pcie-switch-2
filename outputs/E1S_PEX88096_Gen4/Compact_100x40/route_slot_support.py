"""Transfer verified RevW slot supplies to the compact PCB and route its rail access."""

from collections import defaultdict
import math
from pathlib import Path
import re
import sys

import pcbnew as pcb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Backplane_Routed"))
import route_sideband as clearance
from route_power import polygon_zone, rectangle


F, B = pcb.F_Cu, pcb.B_Cu
BOARD_EDGE = 0.45
LOCAL = re.compile(r"^/(?:S([0-9]+)_PWR_.+|P12_SLOT([0-9]+))$")
SLOT_LAYERS = (8, 9, 11, 12, 5, 15, 17, 18, 20, 21, 23, 24)
FULL_SLOT_PLANES = frozenset(f"/P12_SLOT{slot:02d}" for slot in (1, 4, 5, 8))


def xy(point):
    return pcb.ToMM(point.x), pcb.ToMM(point.y)


def vec(point):
    return pcb.VECTOR2I(*(int(pcb.FromMM(round(x, 6))) for x in point))


def name(net):
    return str(net).replace("{slash}", "/")


def rect_box(box):
    return (pcb.ToMM(box.GetLeft()), pcb.ToMM(box.GetTop()),
            pcb.ToMM(box.GetRight()), pcb.ToMM(box.GetBottom()))


def footprint_box(footprint):
    return rect_box(footprint.GetBoundingBox(False, False))


def pad_face(pad):
    if pad.IsOnLayer(B) and not pad.IsOnLayer(F):
        return B
    return F


def inner_board_bounds(board):
    left, top, right, bottom = rect_box(board.GetBoardEdgesBoundingBox())
    return left + BOARD_EDGE, top + BOARD_EDGE, right - BOARD_EDGE, bottom - BOARD_EDGE


def layout_limits(board):
    left, top, right, bottom = inner_board_bounds(board)
    spaces = {
        F: ((left, top, right, 8.60),),
        B: ((44.45, top, 73.2, 5.99), (44.45, 34.0, 73.2, bottom), (74.1, 32.0, right, bottom)),
    }
    clock_front = (45.0, top, 60.0, 6.5) if top < -1.0 else (49.5, top, 57.5, 8.6)
    reserved = {F: ((25.95, 0.0, 40.05, 7.1), clock_front),
                B: () if top < -1.0 else ((91.0, 23.5, 99.0, 29.5),)}
    return spaces, reserved


def enclosed(boxes):
    return (min(box[0] for box in boxes), min(box[1] for box in boxes),
            max(box[2] for box in boxes), max(box[3] for box in boxes))


def inner(number):
    return getattr(pcb, f"In{number}_Cu")


COPPER_LAYERS = (F, *(inner(number) for number in range(1, 31)), B)


def layer_span(a, b):
    lo, hi = sorted((COPPER_LAYERS.index(a), COPPER_LAYERS.index(b)))
    return COPPER_LAYERS[lo:hi + 1]


def nets_of(board):
    return {name(net.GetNetname()): net for net in board.GetNetInfo().NetsByNetcode().values()
            if net.GetNetCode()}


def ensure_net(board, nets, netname):
    if netname not in nets:
        nets[netname] = pcb.NETINFO_ITEM(board, netname)
        board.Add(nets[netname])
    return nets[netname]


def collide(a, b, spacing=.12):
    return (a[0] < b[2] + spacing and a[2] > b[0] - spacing
            and a[1] < b[3] + spacing and a[3] > b[1] - spacing)


def rotator(origin, target, angle, flip):
    sine, cosine = math.sin(math.radians(angle)), math.cos(math.radians(angle))

    def transform(point):
        dx, dy = point[0] - origin[0], point[1] - origin[1]
        if flip:
            dx = -dx
        return target[0] + dx * cosine + dy * sine, target[1] - dx * sine + dy * cosine
    return transform


def moved_bounds(box, transform):
    points = [transform((x, y)) for x in (box[0], box[2]) for y in (box[1], box[3])]
    return (min(p[0] for p in points), min(p[1] for p in points),
            max(p[0] for p in points), max(p[1] for p in points))


class ExistingCopper:
    """Screen mounted pads against the caller's routed signal copper."""

    def __init__(self, board):
        self.index = defaultdict(list)
        for item in board.GetTracks():
            if isinstance(item, pcb.PCB_VIA):
                layer_sides = [face for face in (F, B) if item.IsOnLayer(face)]
                if not layer_sides:
                    continue
                a = b = xy(item.GetPosition())
                radius = pcb.ToMM(item.GetWidth(item.TopLayer())) / 2
            else:
                layer_sides = [item.GetLayer()] if item.GetLayer() in (F, B) else []
                if not layer_sides:
                    continue
                a, b = xy(item.GetStart()), xy(item.GetEnd())
                radius = pcb.ToMM(item.GetWidth()) / 2
            record = (a, b, radius + .078)
            occupied = clearance.bounds(a, b, record[2])
            for face in layer_sides:
                for cell in clearance.Copper.bins(occupied):
                    self.index[face, cell].append(record)

    def intersects(self, side, pad):
        for cell in clearance.Copper.bins(pad):
            for a, b, extent in self.index.get((side, cell), ()):
                expanded = (pad[0] - extent, pad[1] - extent, pad[2] + extent, pad[3] + extent)
                if clearance.touches_box(a, b, expanded):
                    return True
        return False


def candidate_group(parts, occupied, wanted_x, existing_copper, spaces):
    source_side = parts[0].GetLayer()
    if any(part.GetLayer() != source_side for part in parts):
        return None
    original = [footprint_box(part) for part in parts]
    conductive_pads = [rect_box(pad.GetBoundingBox()) for part in parts for pad in part.Pads()
                       if pad.IsOnLayer(source_side)]
    bounds = enclosed(original)
    origin = ((bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2)
    selected = None
    score_limit = math.inf
    for side, regions in spaces.items():
        flip = side != source_side
        for angle in (0, 180, 90, 270):
            local = rotator(origin, (0, 0), angle, flip)
            blocks = [moved_bounds(box, local) for box in original]
            surface_pads = [moved_bounds(box, local) for box in conductive_pads]
            left, top, right, bottom = enclosed(blocks)
            for x0, y0, x1, y1 in regions:
                x_steps = sorted(range(math.ceil((x0 - left) * 4), math.floor((x1 - right) * 4) + 1),
                                 key=lambda step: abs(step / 4 - wanted_x))
                y_steps = range(math.ceil((y0 - top) * 4), math.floor((y1 - bottom) * 4) + 1)
                nearby = [box for box in occupied[side] if collide(box, (x0, y0, x1, y1))]
                for iy in y_steps:
                    y = iy / 4
                    for ix in x_steps:
                        x = ix / 4
                        score = abs(x - wanted_x) + (7 if side == B else 0) + .03 * y
                        if score >= score_limit:
                            break
                        now = [(a + x, b + y, c + x, d + y) for a, b, c, d in blocks]
                        if any(collide(part, other) for other in nearby for part in now):
                            continue
                        if any(existing_copper.intersects(side, (a + x, b + y, c + x, d + y))
                               for a, b, c, d in surface_pads):
                            continue
                        score_limit = score
                        selected = side, angle, rotator(origin, (x, y), angle, flip), now
    return selected


def transferred_footprint(board, nets, old, transform, side, angle):
    new = pcb.FOOTPRINT(old)
    new.Reference().SetVisible(False)
    new.Value().SetVisible(False)
    if side != new.GetLayer():
        new.Flip(new.GetPosition(), pcb.FLIP_DIRECTION_LEFT_RIGHT)
    new.SetOrientationDegrees(new.GetOrientationDegrees() + angle)
    new.SetPosition(vec(transform(xy(old.GetPosition()))))
    for pad, source in zip(new.Pads(), old.Pads()):
        net_name = name(source.GetNetname())
        if net_name:
            pad.SetNet(ensure_net(board, nets, net_name))
    board.Add(new)
    return new


def put_group(board, nets, parts, occupied, wanted_x, existing_copper, spaces):
    placement = candidate_group(parts, occupied, wanted_x, existing_copper, spaces)
    if placement is None:
        return None, []
    side, angle, transform, _ = placement
    placed = [transferred_footprint(board, nets, item, transform, side, angle) for item in parts]
    actual = [footprint_box(fp) for fp in placed]
    if any(fp.GetLayer() != side for fp in placed):
        raise RuntimeError("A power cell was placed on the wrong board face")
    if any(collide(box, other, .075) for box in actual for other in occupied[side]):
        for fp in placed:
            board.Delete(fp)
        return None, []
    if any(existing_copper.intersects(side, rect_box(pad.GetBoundingBox()))
           for fp in placed for pad in fp.Pads() if pad.IsOnLayer(side)):
        for fp in placed:
            board.Delete(fp)
        return None, []
    occupied[side].extend(actual)
    return (side, transform, parts[0].GetLayer()), placed


def source_blocks(source):
    groups = defaultdict(list)
    aux = []
    regulator = {"U31", "L31", "C311", "C312", "C313", "C314", "C315"}
    for footprint in source.GetFootprints():
        ref = footprint.GetReference()
        net_names = {name(pad.GetNetname()) for pad in footprint.Pads()}
        if ref in regulator or (ref.startswith("R") and "/AUX_PG" in net_names):
            aux.append(footprint)
        if re.fullmatch(r"J(?:[1-9]|1[0-2])", ref):
            continue
        matches = [LOCAL.fullmatch(net) for net in net_names]
        member = {int(m[1] or m[2]) for m in matches if m}
        if member:
            if len(member) != 1:
                raise ValueError(f"Mixed slot membership on {ref}")
            groups[member.pop()].append(footprint)
    if set(groups) != set(range(1, 13)) or any(len(parts) != 8 for parts in groups.values()):
        raise ValueError("Source slot eFuse groups differ from verified RevW")
    return groups, aux


def copper_settings():
    clearance.CLEARANCE = .080
    clearance.WIDTH = .10
    clearance.VIA = .23
    clearance.DRILL = .10
    clearance.GRID = .23
    clearance.ROUTING_LAYERS = COPPER_LAYERS


class LayerAwareCopper(clearance.Copper):
    """Separate short-side vias from copper and drills on the opposite surface."""

    def __init__(self, board, pads):
        class WithoutVias:
            GetBoardEdgesBoundingBox = board.GetBoardEdgesBoundingBox

            @staticmethod
            def GetFootprints():
                return board.GetFootprints()

            @staticmethod
            def GetTracks():
                return (track for track in board.GetTracks() if not isinstance(track, pcb.PCB_VIA))

        super().__init__(WithoutVias(), pads)
        for surface in (F, B):
            self.maps[f"surface-{surface}"] = defaultdict(set)
        for layer in COPPER_LAYERS:
            self.maps[f"drill-{layer}"] = defaultdict(set)
        for group in pads.values():
            for pad in group:
                if pad.GetAttribute() in (pcb.PAD_ATTRIB_NPTH, pcb.PAD_ATTRIB_PTH):
                    continue
                layers = [f"surface-{side}" for side in (F, B) if pad.IsOnLayer(side)]
                self.insert(layers, rect_box(pad.GetBoundingBox()), -1, None)
        for track in board.GetTracks():
            if isinstance(track, pcb.PCB_VIA):
                self.index_via(track)

    def index_via(self, via):
        span = layer_span(via.TopLayer(), via.BottomLayer())
        at = xy(via.GetPosition())
        radius = pcb.ToMM(via.GetWidth(via.TopLayer())) / 2
        drill = pcb.ToMM(via.GetDrillValue()) / 2
        self.trace([*span, "through"], via.GetNetCode(), at, at, radius)
        self.trace([f"drill-{lay}" for lay in span], -1, at, at, drill)


def group_tracks(board, source, nets, copper, layouts, aux_layout):
    """Copy only complete original top analog routes within a transplanted eFuse cell."""
    copied = defaultdict(int)
    for track in source.GetTracks():
        netname = name(track.GetNetname())
        tag = LOCAL.fullmatch(netname)
        if isinstance(track, pcb.PCB_VIA):
            continue
        placed = aux_layout if netname == "/BUCK_SW" else (
            layouts.get(int(tag[1])) if tag and tag[1] is not None else None)
        if placed is None:
            continue
        side, transform, source_side = placed
        if track.GetLayer() != source_side:
            continue
        start, end = (transform(xy(pt)) for pt in (track.GetStart(), track.GetEnd()))
        width = pcb.ToMM(track.GetWidth())
        net = nets[netname]
        if copper.clear(side, net.GetNetCode(), start, end, width / 2):
            new = pcb.PCB_TRACK(board)
            new.SetLayer(side)
            new.SetWidth(track.GetWidth())
            new.SetNet(net)
            new.SetStart(vec(start))
            new.SetEnd(vec(end))
            board.Add(new)
            copper.trace([side, "through"], net.GetNetCode(), start, end, width / 2)
            copied[netname] += 1
    return copied


def add_drilled_via(board, copper, net, position, width, drill, layer, plane, filled=False):
    via = pcb.PCB_VIA(board)
    via.SetPosition(vec(position))
    span = layer_span(layer, plane)
    if F in span and B in span:
        kind = pcb.VIATYPE_THROUGH
    elif any(face in span for face in (F, B)):
        kind = pcb.VIATYPE_MICROVIA if len(span) == 2 else pcb.VIATYPE_BLIND
    else:
        kind = pcb.VIATYPE_BURIED
    via.SetViaType(kind)
    via.SetLayerPair(span[0], span[-1])
    via.SetWidth(pcb.FromMM(width))
    via.SetDrill(pcb.FromMM(drill))
    via.SetNet(net)
    if filled:
        via.SetPrimaryDrillFilledFlag(True)
        via.SetPrimaryDrillCappedFlag(True)
    board.Add(via)
    copper.index_via(via)


def place_via(board, copper, pad, position, width, drill, plane, filled=False):
    net = pad.GetNet()
    layer = pad_face(pad)
    add_drilled_via(board, copper, net, position, width, drill, layer, plane, filled)
    if not filled:
        clearance.add_path(board, copper, net, layer, [xy(pad.GetPosition()), position])


def via_clear(copper, code, point, width, drill, side, plane, filled):
    hole = drill / 2 + .25 - clearance.CLEARANCE
    return (copper.clear("holes", -1, point, point, hole)
            and (filled or copper.clear(f"surface-{side}", -1, point, point, width / 2))
            and all(copper.clear(layer, code, point, point, width / 2)
                    and copper.clear(f"drill-{layer}", -1, point, point, hole)
                    for layer in layer_span(side, plane)))


def stitch_returns(board, copper, net):
    """Tie the two surface return planes at distributed clear sites."""
    left, top, right, bottom = inner_board_bounds(board)
    count = 0
    for preferred_x in (3, 10, 18, 27, 34, 42, 64, 71, 78, 85, 92, 97):
        done = False
        for y in (top + .7, bottom - .7, top + 1.4, bottom - 1.4):
            for offset in (0, -.6, .6, -1.2, 1.2, -1.8, 1.8):
                x = preferred_x + offset
                if not left <= x <= right:
                    continue
                at = x, y
                if (via_clear(copper, net.GetNetCode(), at, .45, .20, F, B, False)
                        and copper.clear(f"surface-{B}", -1, at, at, .225)):
                    add_drilled_via(board, copper, net, at, .45, .20, F, B)
                    count += 1
                    done = True
                    break
            if done:
                break
    return count


def staged_transfer(board, copper, pad, plane):
    """Offset the buried power transfer from the surface land when the stack is crowded."""
    face = pad_face(pad)
    entry = inner(1 if face == F else 30)
    if entry == plane:
        return False
    origin = xy(pad.GetPosition())
    box = rect_box(pad.GetBoundingBox())
    net = pad.GetNet()
    code = net.GetNetCode()
    sites = [(origin[0] + x, origin[1] + y) for x, y in
             ((0, 0), (.22, 0), (-.22, 0), (0, .22), (0, -.22), (.44, 0), (-.44, 0), (0, .44), (0, -.44))]
    sites.extend((origin[0] + r * math.cos(angle), origin[1] + r * math.sin(angle))
                 for r in (.48, .75, 1.0) for angle in (0, math.pi / 2, math.pi, 1.5 * math.pi))
    for site in sites:
        in_pad = (box[0] + .10 <= site[0] <= box[2] - .10
                  and box[1] + .10 <= site[1] <= box[3] - .10)
        if not via_clear(copper, code, site, .20, .10, face, entry, in_pad):
            continue
        if not in_pad and not copper.clear(face, code, origin, site, .05):
            continue
        for radius in (.60, .9, 1.25, 1.65, 2.10, 2.60, 3.25, 4.2, 5.0):
            for degrees in range(0, 360, 30):
                angle = math.radians(degrees)
                landing = site[0] + radius * math.cos(angle), site[1] + radius * math.sin(angle)
                if not copper.clear(entry, code, site, landing, .05):
                    continue
                if not via_clear(copper, code, landing, .34, .15, entry, plane, True):
                    continue
                place_via(board, copper, pad, site, .20, .10, entry, in_pad)
                add_drilled_via(board, copper, net, landing, .34, .15, entry, plane)
                clearance.add_path(board, copper, net, entry, [site, landing])
                return True
    return False


def transfer_to_plane(board, copper, footprint, pad, plane):
    pos = xy(pad.GetPosition())
    layer, netcode = pad_face(pad), pad.GetNetCode()
    original = footprint.GetReference()
    power_pad = float(pcb.ToMM(pad.GetSize().x)) * float(pcb.ToMM(pad.GetSize().y))
    supplied = original in {"J101", "J102"}
    slot_rail = original.startswith("J") and name(pad.GetNetname()).startswith("/P12_SLOT")
    target = 6 if supplied else 2 if original.startswith("U") and pad.GetNumber() in {"5", "6"} else 1
    width, drill = (.45, .20) if supplied else (.23, .10)
    if (re.fullmatch(r"U(?:1[1-9]|2[0-2])", original)
            and pad.GetNumber() == "8" and name(pad.GetNetname()) == "/GND"
            and min(pcb.ToMM(pad.GetSize().x), pcb.ToMM(pad.GetSize().y)) >= .20
            and via_clear(copper, netcode, pos, .20, .10, layer, plane, True)):
        place_via(board, copper, pad, pos, .20, .10, plane, True)
        return 1, 1
    if slot_rail or (power_pad > .45 and (supplied or original.startswith("U"))):
        tried = 0
        steps = (0, .40, -.40, .80, -.80, 1.20, -1.20)
        box = rect_box(pad.GetBoundingBox())
        for dx, dy in sorted(((a, b) for a in steps for b in steps), key=lambda pair: math.hypot(*pair)):
            at = pos[0] + dx, pos[1] + dy
            if not (box[0] + width / 2 <= at[0] <= box[2] - width / 2
                    and box[1] + width / 2 <= at[1] <= box[3] - width / 2):
                continue
            if via_clear(copper, netcode, at, width, drill, layer, plane, True):
                place_via(board, copper, pad, at, width, drill, plane, True)
                tried += 1
                if tried == target:
                    return tried, target
        if tried:
            return tried, target
    for radius in (.44, .60, .80, 1.00, 1.25, 1.55, 1.90, 2.40, 3.0):
        for angle in range(0, 360, 22):
            r = math.radians(angle)
            at = pos[0] + radius * math.cos(r), pos[1] + radius * math.sin(r)
            if (via_clear(copper, netcode, at, width, drill, layer, plane, False)
                    and copper.clear(layer, netcode, pos, at, .05)):
                place_via(board, copper, pad, at, width, drill, plane)
                return 1, target
    if staged_transfer(board, copper, pad, plane):
        return 1, target
    return 0, target


def uid(item):
    return item.m_Uuid.AsString()


def local_escape(copper, pad, layer):
    pos = xy(pad.GetPosition())
    code = pad.GetNetCode()
    face = pad_face(pad)
    box = rect_box(pad.GetBoundingBox())
    points = [(pos[0], pos[1])]
    for radius in (.28, .44, .63, .85, 1.15, 1.5):
        points.extend((pos[0] + radius * math.cos(angle), pos[1] + radius * math.sin(angle))
                      for angle in (math.radians(20 * i) for i in range(18)))
    viable = []
    for point in points:
        x, y = point
        in_pad = (box[0] + .10 <= x <= box[2] - .10 and box[1] + .10 <= y <= box[3] - .10)
        if not via_clear(copper, code, point, .20, .10, face, layer, in_pad):
            continue
        if in_pad or copper.clear(face, code, pos, point, .05):
            viable.append((point, in_pad))
        if len(viable) >= 20:
            break
    return viable


def route_local_pair(board, copper, first, second):
    face = pad_face(first)
    if face != pad_face(second):
        return False
    net = first.GetNet()
    code = net.GetNetCode()
    a, b = xy(first.GetPosition()), xy(second.GetPosition())
    for route in sorted(clearance.paths(a, b), key=clearance.length):
        if clearance.path_clear(copper, face, code, route):
            clearance.add_path(board, copper, net, face, route)
            return True
    clearance.TOP = face
    local = clearance.local_routes(copper, code, a, {b: b})
    if b in local and clearance.path_clear(copper, face, code, local[b]):
        clearance.add_path(board, copper, net, face, local[b])
        return True
    depth = (1, 2, 4) if face == F else (30, 28, 26)
    for routing_layer in map(inner, depth):
        starts = local_escape(copper, first, routing_layer)
        ends = local_escape(copper, second, routing_layer)
        for _, x, x_pad, y, y_pad in sorted(
                (math.dist(a, x) + math.dist(x, y) + math.dist(y, b), x, x_pad, y, y_pad)
                for x, x_pad in starts for y, y_pad in ends if math.dist(x, y) >= .35):
            route = next((path for path in clearance.paths(x, y)
                          if clearance.path_clear(copper, routing_layer, code, path)), None)
            if route is not None:
                place_via(board, copper, first, x, .20, .10, routing_layer, x_pad)
                place_via(board, copper, second, y, .20, .10, routing_layer, y_pad)
                clearance.add_path(board, copper, net, routing_layer, route)
                return True
    return False


def close_control_nets(board, copper, groups):
    board.BuildConnectivity()
    graph = board.GetConnectivity()
    opens = {}
    for netname, pads in groups.items():
        nodes = {uid(pad): pad for pad in pads}
        borders = {key: key for key in nodes}
        for key, pad in nodes.items():
            borders[key] = min((key, *(uid(item) for item in graph.GetConnectedItems(pad)
                                      if uid(item) in nodes)))
        pairs = sorted((math.dist(xy(a.GetPosition()), xy(b.GetPosition())), first, second)
                       for first, a in nodes.items() for second, b in nodes.items() if first < second)
        for _, a, b in pairs:
            first, second = borders[a], borders[b]
            if first != second and route_local_pair(board, copper, nodes[a], nodes[b]):
                borders = {key: first if border == second else border for key, border in borders.items()}
            if len(set(borders.values())) == 1:
                break
        if len(set(borders.values())) > 1:
            opens[netname] = len(set(borders.values())) - 1
    return opens


def bridge_fuse_returns(board, copper, parts, net):
    """Bridge the edge islands at the two interrupted surface return pours."""
    grounds = [via for via in board.GetTracks()
               if isinstance(via, pcb.PCB_VIA) and via.GetNetCode() == net.GetNetCode()]
    through = [xy(via.GetPosition()) for via in grounds if via.GetViaType() == pcb.VIATYPE_THROUGH]
    attempts = []
    for fuse in (fp for fp in parts if fp.GetReference() in {"U11", "U18"}):
        pad = next(pad for pad in fuse.Pads() if pad.GetNumber() == "8")
        origin, face = xy(pad.GetPosition()), pad_face(pad)
        plane = inner(1 if face == F else 30)
        local = [xy(via.GetPosition()) for via in grounds
                 if via.IsOnLayer(face) and via.IsOnLayer(plane)
                 and math.dist(xy(via.GetPosition()), origin) < 1.30]
        choices = sorted((math.dist(site, target), site, target)
                         for site in local for target in through
                         if .25 < math.dist(site, target) < 12.0)
        failed = True
        for _, site, target in choices:
            for route in sorted(clearance.paths(site, target), key=clearance.length):
                if all(copper.clear(plane, net.GetNetCode(), a, b, .09) for a, b in zip(route, route[1:])):
                    saved_width = clearance.WIDTH
                    clearance.WIDTH = .18
                    try:
                        clearance.add_path(board, copper, net, plane, route)
                    finally:
                        clearance.WIDTH = saved_width
                    failed = False
                    break
            if not failed:
                break
        if failed:
            lower_plane = inner(7 if face == F else 25)
            sites = sorted((math.dist(origin, site), site) for site in local)
            for _, start in sites:
                done = False
                for radius in (.52, .67, .85, 1.05, 1.35, 1.7, 2.10):
                    for degrees in range(0, 360, 20):
                        angle = math.radians(degrees)
                        site = start[0] + radius * math.cos(angle), start[1] + radius * math.sin(angle)
                        if (copper.clear(plane, net.GetNetCode(), start, site, .05)
                                and via_clear(copper, net.GetNetCode(), site, .34, .15,
                                              plane, lower_plane, True)):
                            add_drilled_via(board, copper, net, site, .34, .15, plane, lower_plane)
                            clearance.add_path(board, copper, net, plane, [start, site])
                            failed = False
                            done = True
                            break
                    if done:
                        break
                if done:
                    break
        attempts.append((fuse.GetReference(), not failed))
    return attempts


def prune_control_stubs(board):
    """Trim leaves of local control routes copied partially from the source PCB."""
    tracks = defaultdict(list)
    pads = defaultdict(list)
    for item in board.GetTracks():
        tag = LOCAL.fullmatch(name(item.GetNetname()))
        if tag and tag[1] is not None:
            tracks[item.GetNetCode()].append(item)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetCode() in tracks:
                pads[pad.GetNetCode()].append(pad)
    count = 0
    for code, copper in tracks.items():
        by_id = {uid(item): item for item in copper}
        lands = pads[code]
        while True:
            stub = None
            for identity, track in by_id.items():
                if isinstance(track, pcb.PCB_VIA):
                    continue
                layer = track.GetLayer()
                neighbors = [item for key, item in by_id.items() if key != identity and item.IsOnLayer(layer)]
                neighbors.extend(pad for pad in lands if pad.IsOnLayer(layer))
                if any(not any(item.HitTest(point) for item in neighbors)
                       for point in (track.GetStart(), track.GetEnd())):
                    stub = identity
                    break
            if stub is None:
                break
            board.Delete(by_id.pop(stub))
            count += 1
    return count


def connect_row(board, copper, footprint, terminals, width):
    by_pad = {str(pad.GetNumber()): pad for pad in footprint.Pads()}
    copper_pads = [by_pad[terminal] for terminal in terminals]
    net = copper_pads[0].GetNet()
    if any(pad.GetNetCode() != net.GetNetCode() for pad in copper_pads):
        raise ValueError(f"Different nets in expected common row on {footprint.GetReference()}")
    layer = footprint.GetLayer()
    points = [xy(pad.GetPosition()) for pad in copper_pads]
    output = 0
    for a, b in zip(points, points[1:]):
        if copper.clear(layer, net.GetNetCode(), a, b, width / 2):
            item = pcb.PCB_TRACK(board)
            item.SetLayer(layer)
            item.SetNet(net)
            item.SetWidth(pcb.FromMM(width))
            item.SetStart(vec(a))
            item.SetEnd(vec(b))
            board.Add(item)
            copper.trace([layer, "through"], net.GetNetCode(), a, b, width / 2)
            output += 1
    return output


def add_zones(board, nets, rails, nodes):
    edge = inner_board_bounds(board)
    for plane in (1, 7, 13, 19, 25, 30):
        polygon_zone(board, nets["/GND"], inner(plane), rectangle(*edge), min_width=.22)
    for net, layer in rails.items():
        if net not in nodes:
            continue
        if net in FULL_SLOT_PLANES:
            # Allow these feeds to skirt existing signal launches and layer transitions.
            polygon_zone(board, nets[net], layer, rectangle(*edge), min_width=.40)
            continue
        points = [xy(pad.GetPosition()) for _, pad in nodes[net]]
        radius = 3.3 if net.startswith("/P12_SLOT") else 4.0
        x0 = max(edge[0], min(pt[0] for pt in points) - radius)
        y0 = max(edge[1], min(pt[1] for pt in points) - radius)
        x1 = min(edge[2], max(pt[0] for pt in points) + radius)
        y1 = min(edge[3], max(pt[1] for pt in points) + radius)
        polygon_zone(board, nets[net], layer, rectangle(x0, y0, x1, y1), min_width=.40)


def net_pads(board):
    return {(fp.GetReference(), str(pad.GetNumber()), j): [pad] for fp in board.GetFootprints()
            for j, pad in enumerate(fp.Pads())}


def audit_filled(board):
    """Measure native connected copper after the caller refills the final board."""
    board.BuildConnectivity()
    graph = board.GetConnectivity()
    parts = {fp.GetReference(): fp for fp in board.GetFootprints()}

    def terminal(ref, nr):
        return next(pad for pad in parts[ref].Pads() if pad.GetNumber() == nr)

    def pads_on(ref, net):
        return [pad for pad in parts[ref].Pads() if name(pad.GetNetname()) == net]

    def component(pad):
        return {uid(pad), *(uid(item) for item in graph.GetConnectedItems(pad))}

    banks = {f"/VBANK_{letter}": component(pads_on(ref, f"/VBANK_{letter}")[0])
             for letter, ref in (("A", "J101"), ("B", "J102"))}
    ground = component(pads_on("J101", "/GND")[0])
    aux_rail = component(terminal("L31", "2"))
    aux_switch = component(terminal("L31", "1"))

    def count_connections(pads, cluster):
        return sum(uid(pad) in cluster for pad in pads), len(pads)

    slots = {}
    for slot in range(1, 13):
        socket, fuse = f"J{slot}", f"U{slot + 10}"
        fuse_in = terminal(fuse, "5")
        fuse_out = component(terminal(fuse, "6"))
        slots[slot] = {
            "input_12v": uid(fuse_in) in banks[name(fuse_in.GetNetname())],
            "protected_12v": count_connections([terminal(socket, f"B{p}") for p in range(1, 7)], fuse_out),
            "aux_3v3": uid(terminal(socket, "B11")) in aux_rail,
            "slot_ground": count_connections(pads_on(socket, "/GND"), ground),
            "efuse_ground": count_connections(pads_on(fuse, "/GND"), ground),
        }
    controls = defaultdict(list)
    support_ground_open = []
    support_refs = {"L31", "U31", "C311", "C312", "C313", "C314", "C315"}
    support_refs.update(f"C{102 + 3 * index}" for index in range(12))
    for part in parts.values():
        ref = part.GetReference()
        local = {name(pad.GetNetname()) for pad in part.Pads()}
        power_control = ref in support_refs or "/AUX_PG" in local or any(LOCAL.fullmatch(net) for net in local)
        if not power_control or ref.startswith("J"):
            continue
        support_ground_open.extend((ref, str(pad.GetNumber())) for pad in pads_on(ref, "/GND")
                                   if uid(pad) not in ground)
        for pad in part.Pads():
            net = name(pad.GetNetname())
            tag = LOCAL.fullmatch(net)
            if (tag and tag[1] is not None) or net in {"/BUCK_SW", "/BUCK_SS", "/AUX_PG"}:
                controls[net].append(pad)
    unjoined_controls = [net for net, pads in sorted(controls.items())
                         if not {uid(pad) for pad in pads}.issubset(component(pads[0]))]
    return {"slots": slots, "upstream_ground": count_connections(pads_on("J102", "/GND"), ground),
            "aux_buck_switch": count_connections(pads_on("U31", "/BUCK_SW"), aux_switch),
            "aux_buck_input": count_connections(pads_on("U31", "/VBANK_A"), banks["/VBANK_A"]),
            "analog_nets_disconnected": unjoined_controls, "support_ground_disconnected": support_ground_open}


def apply(board, revw_path):
    """Add the 12 protected E1.S feeds. Do not save or change the caller's project."""
    source = pcb.LoadBoard(str(revw_path))
    nets = nets_of(board)
    existing = {fp.GetReference(): fp for fp in board.GetFootprints()}
    existing_copper = ExistingCopper(board)
    spaces, reserved = layout_limits(board)
    occupied = defaultdict(list)
    for fp in existing.values():
        side = fp.GetLayer()
        occupied[side].append(footprint_box(fp))
        if side in (F, B):
            for pad in fp.Pads():
                if pad.GetAttribute() in (pcb.PAD_ATTRIB_PTH, pcb.PAD_ATTRIB_NPTH):
                    occupied[B if side == F else F].append(rect_box(pad.GetBoundingBox()))
    for side, regions in reserved.items():
        occupied[side].extend(regions)
    blocks, aux = source_blocks(source)
    source_refs = {fp.GetReference(): fp for fp in source.GetFootprints()}
    all_placed = []
    placed, missing, layouts = [], [], {}
    aux_pair = [part for part in aux if part.GetReference() in {"L31", "U31"}]
    aux_layout, aux_components = put_group(board, nets, aux_pair, occupied, 94.5, existing_copper, spaces)
    for slot in sorted(blocks, key=lambda n: (-len(blocks[n]), -max(footprint_box(fp)[3] for fp in blocks[n]), n)):
        wanted = xy(existing[f"J{slot}"].GetPosition())[0]
        layout, components = put_group(board, nets, blocks[slot], occupied, wanted, existing_copper, spaces)
        if layout:
            layouts[slot] = layout
            placed.append(slot)
        else:
            for old in blocks[slot]:
                _, transfer = put_group(board, nets, [old], occupied, wanted, existing_copper, spaces)
                components.extend(transfer)
            if len(components) == 8:
                placed.append(slot)
            else:
                missing.extend(old.GetReference() for old in blocks[slot]
                               if old.GetReference() not in {f.GetReference() for f in components})
        all_placed.extend(components)

    for slot in range(1, 13):
        bypass_ref = f"C{102 + (slot - 1) * 3}"
        bypass = source_refs.get(bypass_ref, source_refs["C102"])
        fuse = next((fp for fp in all_placed if fp.GetReference() == f"U{slot + 10}"), None)
        wanted_x = xy(fuse.GetPosition())[0] if fuse else xy(existing[f"J{slot}"].GetPosition())[0]
        _, pieces = put_group(board, nets, [bypass], occupied, wanted_x, existing_copper, spaces)
        all_placed.extend(pieces)
        if pieces:
            pieces[0].SetReference(bypass_ref)
            if fuse:
                supply = next(pad.GetNet() for pad in fuse.Pads() if pad.GetNumber() == "5")
                next(pad for pad in pieces[0].Pads() if pad.GetNumber() == "1").SetNet(supply)
        else:
            missing.append(bypass_ref)

    already_here = {fp.GetReference() for fp in aux_components}
    for part in sorted((item for item in aux if item.GetReference() not in already_here),
                       key=lambda f: -(footprint_box(f)[2] - footprint_box(f)[0])
                       * (footprint_box(f)[3] - footprint_box(f)[1])):
        _, components = put_group(board, nets, [part], occupied, 82.0, existing_copper, spaces)
        aux_components.extend(components)
        if not components:
            missing.append(part.GetReference())
    all_placed.extend(aux_components)

    # The high-current cable feeds are independently fused outside the PCB.
    for letter, ref in (("A", "J101"), ("B", "J102")):
        for pad in existing[ref].Pads():
            if name(pad.GetNetname()) == f"/VIN_{letter}":
                pad.SetNet(ensure_net(board, nets, f"/VBANK_{letter}"))
    for fp in aux_components:
        for pad in fp.Pads():
            if name(pad.GetNetname()) == "/AUX_12V_PROTECTED":
                pad.SetNet(ensure_net(board, nets, "/VBANK_A"))
    rails = {"/VBANK_A": inner(27), "/VBANK_B": inner(29), "/P3V3_AUX": inner(3)}
    rails.update({f"/P12_SLOT{i:02d}": inner(n) for i, n in enumerate(SLOT_LAYERS, 1)})
    power_nodes = defaultdict(list)
    ports = [existing[f"J{slot}"] for slot in range(1, 13)]
    for fp in (*all_placed, *ports, existing["J101"], existing["J102"]):
        for pad in fp.Pads():
            netname = name(pad.GetNetname())
            if netname == "/GND" or netname in rails:
                power_nodes[netname].append((fp, pad))
    add_zones(board, nets, rails, power_nodes)
    backup = {key: getattr(clearance, key) for key in
              ("CLEARANCE", "WIDTH", "VIA", "DRILL", "GRID", "ROUTING_LAYERS", "TOP", "INNER")}
    try:
        copper_settings()
        copper = LayerAwareCopper(board, net_pads(board))
        for side, regions in reserved.items():
            for region in regions:
                copper.insert((side, f"surface-{side}"), region, -1, None)
        analog_copper = group_tracks(board, source, nets, copper, layouts, aux_layout)
        slot_rail_links = sum(connect_row(board, copper, port, [f"B{x}" for x in range(1, 7)], .22)
                              for port in ports)
        buck = next((fp for fp in aux_components if fp.GetReference() == "U31"), None)
        if buck:
            connect_row(board, copper, buck, ["1", "2", "3"], .18)
        return_vias = stitch_returns(board, copper, nets["/GND"])
        via_totals = return_vias
        power_open = []
        priorities = sorted(power_nodes, key=lambda name: (not name.startswith("/P12_SLOT"), name == "/GND", name))
        for netname in priorities:
            pads = power_nodes[netname]
            for owner, pad in sorted(pads, key=lambda item: not item[0].GetReference().startswith("J")):
                plane = rails.get(netname) or inner(1 if pad_face(pad) == F else 30)
                actual, expected = transfer_to_plane(board, copper, owner, pad, plane)
                via_totals += actual
                if actual < expected:
                    power_open.append((owner.GetReference(), str(pad.GetNumber()), netname, actual, expected))

        local_nets = defaultdict(list)
        for fp in all_placed:
            for pad in fp.Pads():
                netname = name(pad.GetNetname())
                group = LOCAL.fullmatch(netname)
                if (group and group[1] is not None) or netname in {"/BUCK_SW", "/BUCK_SS", "/AUX_PG"}:
                    local_nets[netname].append(pad)
        local_open = close_control_nets(board, copper, local_nets)
        fuse_return_bridges = bridge_fuse_returns(board, copper, all_placed, nets["/GND"])
    finally:
        for key, value in backup.items():
            setattr(clearance, key, value)
    return {
        "slot_power": {
            "efuse_circuit_slots_placed": sorted(placed),
            "efuse_circuits_transplanted_as_blocks": sorted(layouts),
            "aux_regulator_parts_placed": sorted(fp.GetReference() for fp in aux_components),
            "unplaced_support_parts": missing,
            "copied_electrical_control_tracks": sum(analog_copper.values()),
            "local_slot_12v_finger_links": slot_rail_links,
            "power_vias_added": via_totals,
            "surface_return_plane_stitches": return_vias,
            "fuse_ground_bridge_attempts": fuse_return_bridges,
            "incomplete_power_launches": power_open,
            "incomplete_routed_local_nets": local_open,
            "two_independently_fused_external_12v_inputs": True,
            "slot_continuous_power_budget_w": 25,
            "connector_supported_slots": 12,
            "usb_c_input_isolated_from_banks": True,
            "slot_active_refclk_reset_presence": "requires integration and connector-specific clock/reset sources",
            "copper_thermal_and_manufacturing_qualified": False,
        }
    }
