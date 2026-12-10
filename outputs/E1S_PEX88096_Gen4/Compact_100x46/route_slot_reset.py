"""Route twelve EDSFF slot supply monitors, reset outputs, and presence testpoints."""

import argparse
from collections import defaultdict
import math
from pathlib import Path
import sys

import pcbnew as p

from route_clock import SOURCE, STOCK, components

if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

from build_routed import write_report
import route_slot_support as power
import route_switch as switch


GND, AUX = "/GND", "/P3V3_AUX"
MR = ("U9703", "4")
F, B = p.F_Cu, p.B_Cu
R0402 = "R_0402_1005Metric"
C0402 = "C_0402_1005Metric"


class Placement:
    def __init__(self, board):
        self.board = board
        self.nets = power.nets_of(board)
        self.copper = power.ExistingCopper(board)
        self.edge = power.inner_board_bounds(board)
        self.occupied = defaultdict(list)
        self.occupied[F].extend(((45., self.edge[1], 60., 6.5), (25.95, 0., 40.05, 7.1)))
        self.occupied[B].append((73., 0., 99.55, 32.))
        for footprint in board.GetFootprints():
            self.occupied[footprint.GetLayer()].append(switch.courtyard(footprint))
            for pad in footprint.Pads():
                if pad.GetAttribute() in (p.PAD_ATTRIB_PTH, p.PAD_ATTRIB_NPTH):
                    box = power.rect_box(pad.GetBoundingBox())
                    self.occupied[F].append(box)
                    self.occupied[B].append(box)

    def sites(self, preferred, side=None):
        left, top, right, bottom = self.edge
        x, y = preferred
        distance_limit = 6.0 if side is not None else 15.0
        sites = []
        for face, y0, y1 in ((F, top, 8.8), (F, 34.3, bottom), (B, top, 6.1), (B, 33.9, bottom)):
            if side is not None and side != face:
                continue
            for i in range(math.ceil(max(left, x-distance_limit)*2.5), math.floor(min(right, x+distance_limit)*2.5)+1):
                for j in range(math.ceil(y0*2.5), math.floor(y1*2.5)+1):
                    pos = i/2.5, j/2.5
                    distance = math.dist(pos, (x, y))
                    if side is not None and distance > distance_limit:
                        continue
                    score = distance if side is not None else abs(x-pos[0]) + .18*abs(y-pos[1]) + (.4 if face == B else 0)
                    sites.append((score, pos, face))
        return sorted(sites)

    def add(self, ref, value, lib, package, pins, preferred, same_face=None):
        source = p.FootprintLoad(str(STOCK / (lib + ".pretty")), package)
        if source is None:
            raise ValueError(f"Missing footprint {lib}:{package}")
        source.SetFPID(p.LIB_ID(lib, package))
        source.SetReference(ref)
        source.SetValue(value)
        source.Reference().SetVisible(False)
        source.Value().SetVisible(False)
        variants = {}
        sites = self.sites(preferred, same_face)
        for face in {site[2] for site in sites}:
            for angle in (0, 90):
                part = p.FOOTPRINT(source)
                part.SetParent(self.board)
                part.SetPosition(power.vec((0,0)))
                if face == B:
                    part.Flip(part.GetPosition(), p.FLIP_DIRECTION_LEFT_RIGHT)
                part.SetOrientationDegrees(angle)
                variants[face,angle] = part, switch.courtyard(part), [
                    power.rect_box(pad.GetBoundingBox()) for pad in part.Pads() if pad.IsOnLayer(face)]
        edge = self.edge
        for _, (x,y), face in sites:
            for angle in (0,90):
                part, (a,b,c,d), pads = variants[face,angle]
                bounds = a+x,b+y,c+x,d+y
                if not (edge[0] <= bounds[0] < bounds[2] <= edge[2] and edge[1] <= bounds[1] < bounds[3] <= edge[3]):
                    continue
                if any(power.collide(bounds, box, .09) for box in self.occupied[face]):
                    continue
                if any(self.copper.intersects(face,(a+x,b+y,c+x,d+y)) for a,b,c,d in pads):
                    continue
                placed = p.FOOTPRINT(part)
                placed.SetPosition(power.vec((x,y)))
                self.board.Add(placed)
                self.occupied[face].append(bounds)
                for pin, pad in switch.pads(placed).items():
                    if pin in pins:
                        pad.SetNet(power.ensure_net(self.board, self.nets, pins[pin]))
                return placed
        return None


def passive(ref, value, a, b):
    lib, fp = ("Capacitor_SMD", C0402) if ref.startswith("C") else ("Resistor_SMD", R0402)
    return ref, value, lib, fp, {"1": a, "2": b}


def slot_refs(i):
    row = 9800 + 6*(i-1)
    return (f"U{9800+i}", f"J{i}", *(f"R{row+step}" for step in range(1,6)),
            f"C{9800+2*i}", f"C{9801+2*i}", f"TP{9800+i}")


def add_parts(board):
    terminals = components(board)
    if terminals[MR[0]][MR[1]].GetNetname() != switch.MR:
        raise ValueError("The board lacks the checked translated CPU reset")
    if any(slot_refs(i)[0] in terminals for i in range(1, 13)):
        raise ValueError("Slot reset footprints are already installed")
    placer = Placement(board)
    placed, missing = {}, []
    links, local, supplies, mr = [], [], [], [MR]

    def add(spec, xy, face=None):
        f = placer.add(*spec, xy, face)
        if f is None:
            missing.append(spec[0])
            return None
        ref = f.GetReference()
        terminals[ref] = switch.pads(f)
        placed[ref] = {"xy": power.xy(f.GetPosition()), "face": f.GetLayerName(), "value": f.GetValue()}
        return f

    def add_supply(ref, pin):
        supplies.append((ref,pin))

    if add(passive("R9899", "1.8k 1%", switch.MR, GND), power.xy(terminals[MR[0]][MR[1]].GetPosition())):
        mr.append(("R9899","1"))
        add_supply("R9899","2")
    order = sorted(range(1,13), key=lambda i: terminals[f"J{i}"]["B10"].GetPosition().x)
    for i in order:
        u, j, rt, rb, rc, ro, rp, cb, cf, tp = slot_refs(i)
        socket = terminals[j]
        x, _ = power.xy(socket["B10"].GetPosition())
        sense, delay = (f"/EDSFF/RESET{i:02d}_{suffix}" for suffix in ("SENSE","DELAY"))
        rail, perst, pres = (socket[pin].GetNetname() for pin in ("B1","B10","A12"))
        pins = {"1":AUX, "2":sense, "3":delay, "4":switch.MR, "5":GND, "6":perst, "7":GND}
        f = add((u,"TPS3808G01DRVR","Package_SON","WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm",pins),(x,36.))
        if f is None:
            continue
        mr.append((u,"4"))
        links.append(((u,"6"),(j,"B10")))
        supplies.extend(((u,"1"),(u,"5"),(u,"7")))
        groups = (
            (passive(rt,"264k 0.1%",rail,sense),"2","2","1"),
            (passive(rb,"10k 0.1%",sense,GND),"1","2","2"),
            (passive(rc,"100k 1%",AUX,delay),"2","3","1"),
            (passive(ro,"10k 1%",AUX,perst),"2","6","1"),
            (passive(cb,"100nF X7R",AUX,GND),"1","1","2"),
            (passive(cf,"1nF X7R",sense,GND),"1","2","2"),
        )
        for spec, localpin, chip, supply in groups:
            near = power.xy(terminals[u][chip].GetPosition())
            if add(spec, near, f.GetLayer()):
                local.append(((spec[0],localpin),(u,chip)))
                add_supply(spec[0],supply)
        presence = add(passive(rp,"10k 1%",AUX,pres),(x-4.6,35.4))
        if presence:
            add_supply(rp,"1")
            links.append(((rp,"2"),(j,"A12")))
            if add((tp,"PRSNT0#","TestPoint","TestPoint_Pad_D1.0mm",{"1":pres}),
                   power.xy(presence.GetPosition()),presence.GetLayer()):
                local.append(((tp,"1"),(rp,"2")))
    return terminals, placed, missing, links, local, supplies, mr


def tree(terminals, endpoints):
    points = {e: power.xy(terminals[e[0]][e[1]].GetPosition()) for e in endpoints}
    reached, pending, links = [endpoints[0]], endpoints[1:], []
    while pending:
        _, a, b = min((math.dist(points[a],points[b]),a,b) for a in reached for b in pending)
        links.append((a,b))
        reached.append(b)
        pending.remove(b)
    return links


def add_local(board, terminals, links, supplies):
    geometry = power.clearance
    settings = ("CLEARANCE","WIDTH","VIA","DRILL","GRID","ROUTING_LAYERS","TOP","INNER")
    before = {key: getattr(geometry,key) for key in settings}
    footprints = {f.GetReference(): f for f in board.GetFootprints()}
    rails = {f"/P12_SLOT{i:02d}":power.inner(layer) for i,layer in enumerate(power.SLOT_LAYERS,1)}
    try:
        power.copper_settings()
        copper = power.LayerAwareCopper(board,power.net_pads(board))
        local_open, plane_open, vias = [], [], 0
        for (a,x),(b,y) in links:
            if not power.route_local_pair(board,copper,terminals[a][x],terminals[b][y]):
                local_open.append(((a,x),(b,y)))
        for ref,pin in supplies:
            pad = terminals[ref][pin]
            net = pad.GetNetname()
            layer = rails.get(net,p.In3_Cu if net == AUX else p.In1_Cu if power.pad_face(pad)==F else p.In30_Cu)
            actual,_ = power.transfer_to_plane(board,copper,footprints[ref],pad,layer)
            vias += actual
            if not actual:
                plane_open.append((ref,pin,net,board.GetLayerName(layer)))
        return local_open,plane_open,vias
    finally:
        for key,value in before.items():
            setattr(geometry,key,value)


def stretch_slot_planes(board):
    """Keep the high-impedance SENSE feeds inside their protected slot plane."""
    outline = power.rectangle(*power.inner_board_bounds(board))
    views = [zone for zone in board.Zones()
             if zone.GetNetname() == AUX or zone.GetNetname().startswith("/P12_SLOT")]
    for zone in views:
        net, layer = zone.GetNet(), zone.GetLayer()
        board.Delete(zone)
        power.polygon_zone(board, net, layer, outline, min_width=.40)


def checked_route(board, copper, first, second):
    if power.route_local_pair(board, copper, first, second):
        return True
    geometry = power.clearance
    net, code = first.GetNet(), first.GetNetCode()

    def escape(pad, layer, detour):
        origin, face = power.xy(pad.GetPosition()), power.pad_face(pad)
        viable = [(site, in_pad, [origin,site]) for site,in_pad in power.local_escape(copper,pad,layer)]
        if viable or not detour:
            return viable
        sites = {}
        for radius in (.45,.65,.85,1.05,1.35,1.65,2.05):
            for angle in range(0,360,20):
                point = origin[0]+radius*math.cos(math.radians(angle)),origin[1]+radius*math.sin(math.radians(angle))
                if power.via_clear(copper,code,point,.20,.10,face,layer,False):
                    sites[point] = point
        geometry.TOP = face
        return [(site,False,path) for site,path in geometry.local_routes(copper,code,origin,sites,max_routes=8).items()]

    def add(layer,path,a,b):
        for pad,(site,in_pad,escape_path) in ((first,a),(second,b)):
            power.add_drilled_via(board,copper,net,site,.20,.10,power.pad_face(pad),layer,filled=in_pad)
            if not in_pad:
                geometry.add_path(board,copper,net,power.pad_face(pad),escape_path)
        geometry.add_path(board,copper,net,layer,path)

    def grid_options(layer, escapes):
        anchors, routes = {}, {}
        for option in escapes:
            point = option[0]
            x,y = geometry.integer(point)
            cells = ((x+dx,y+dy) for dx in (0,-1,1) for dy in (0,-1,1))
            for cell in cells:
                path = [point, geometry.precise(cell)]
                if cell not in anchors and geometry.path_clear(copper,layer,code,path):
                    anchors[cell], routes[cell] = path, option
        return anchors,routes

    layers = (p.In28_Cu,p.In26_Cu,p.In30_Cu,p.In18_Cu,p.In22_Cu,p.In11_Cu,p.In5_Cu,p.In15_Cu,p.In21_Cu)
    for detour in (False,True):
        for layer in layers:
            starts,ends = (escape(pad,layer,detour) for pad in (first,second))
            if not starts or not ends:
                continue
            choices = sorted((math.dist(a[0],b[0]),a,b) for a in starts for b in ends if math.dist(a[0],b[0])>=.35)
            for _,a,b in choices:
                path = next((path for path in geometry.paths(a[0],b[0]) if geometry.path_clear(copper,layer,code,path)),None)
                if path:
                    add(layer,path,a,b)
                    return True
            sa,sr = grid_options(layer,starts)
            ea,er = grid_options(layer,ends)
            if sa and ea:
                path = geometry.grid_route(copper,layer,code,sa,ea)
                if path and math.dist(sr[path[0]][0],er[path[-1]][0])>=.35:
                    a,b = sr[path[0]],er[path[-1]]
                    points = [a[0],*map(geometry.precise,path),b[0]]
                    add(layer,geometry.simplified(copper,layer,code,points),a,b)
                    return True
    return False


def bridge_mr_groups(board, copper, terms):
    """Join already routed MR branches at their actual copper anchors."""
    geom = power.clearance
    source = terms[MR[0]][MR[1]]
    net = source.GetNet()
    code = net.GetNetCode()
    bridge_count = 0
    tracks = {power.uid(track):track for track in board.GetTracks() if track.GetNetCode()==code}

    def anchors(items, layer):
        result = set()
        for native_item in items:
            copper_item = tracks.get(power.uid(native_item),native_item)
            if isinstance(copper_item,p.PCB_VIA) and copper_item.IsOnLayer(layer):
                result.add(power.xy(copper_item.GetPosition()))
            elif isinstance(copper_item,p.PCB_TRACK) and copper_item.GetLayer()==layer:
                result.update(power.xy(candidate) for candidate in (copper_item.GetStart(),copper_item.GetEnd()))
        return result

    for ref in (f"U{i}" for i in range(9801,9813)):
        if ref not in terms:
            continue
        board.BuildConnectivity()
        graph = board.GetConnectivity()
        source_items = graph.GetConnectedItems(source)
        sink = terms[ref]["4"]
        if power.uid(sink) in {power.uid(item) for item in source_items}:
            continue
        sink_items = graph.GetConnectedItems(sink)
        priority = (p.In28_Cu,p.In26_Cu,p.In30_Cu,p.In22_Cu,p.In18_Cu,p.In16_Cu,p.In5_Cu,B,F)
        layers = priority + tuple(layer for layer in power.COPPER_LAYERS if layer not in priority)
        for layer in layers:
            a,b = (anchors(items,layer) for items in (source_items,sink_items))
            pairs = sorted((math.dist(x,y),x,y) for x in a for y in b)
            routed = False
            for _,x,y in pairs[:80]:
                options = geom.paths(x,y)
                points = next((points for points in options if geom.path_clear(copper,layer,code,points)),None)
                if points is not None:
                    geom.add_path(board,copper,net,layer,points)
                    tracks.update((power.uid(track), track) for track in board.GetTracks() if track.GetNetCode()==code)
                    routed = True
                    bridge_count += 1
                    break
            if routed:
                break
    return bridge_count


def repair(board, report):
    """Recover clearance-checked paths and project local taps into the slot planes."""
    stretch_slot_planes(board)
    terms = components(board)
    geom = power.clearance
    variables = ("CLEARANCE","WIDTH","VIA","DRILL","GRID","ROUTING_LAYERS","TOP","INNER")
    backup = {key:getattr(geom,key) for key in variables}
    try:
        power.copper_settings()
        copper = power.LayerAwareCopper(board,power.net_pads(board))
        failures = []
        bridges = []
        alternate = {
            ("U9803", "6"): (("R9816", "2"), ("J3", "B10")),
            ("U9803", "4"): (("U9803", "4"), ("U9805", "4")),
        }
        for entry in report["pending"]:
            a,b = (tuple(entry[side].split(".")) for side in ("from","to"))
            if checked_route(board,copper,terms[a[0]][a[1]],terms[b[0]][b[1]]):
                bridges.append((a,b))
            else:
                failures.append(entry)
                x,y = alternate.get(a,(None,None))
                if x and x[0] in terms and y[0] in terms and checked_route(board,copper,terms[x[0]][x[1]],terms[y[0]][y[1]]):
                    bridges.append((x,y))
        for ref,pin,net,_ in report["plane_open"]:
            if net == AUX:
                near = [(r,n) for r,ports in terms.items() if r.startswith("J") for n,q in ports.items()
                        if n=="B11" and q.GetNetname()==AUX]
                if ref == "U9803":
                    near.insert(0,("R9815","1"))
            elif net == GND:
                near = [(r,n) for r,ports in terms.items() if r.startswith("U98") for n,q in ports.items()
                        if n=="7" and q.GetNetname()==GND and r!=ref]
                if ref.startswith("U98"):
                    near.insert(0,(ref,"7"))
            elif net.startswith("/P12_SLOT"):
                near = [("J"+str(int(net[-2:])),"B1"),("U"+str(int(net[-2:])+10),"6")]
            else:
                continue
            pad = terms[ref][pin]
            pos = power.xy(pad.GetPosition())
            near.sort(key=lambda pair:math.dist(pos,power.xy(terms[pair[0]][pair[1]].GetPosition())))
            for r,n in near[:3]:
                if checked_route(board,copper,pad,terms[r][n]):
                    bridges.append(((ref,pin),(r,n)))
                    break
        report["repair_bridges"] = bridges
        report["repair_pending"] = failures
        report["mr_branch_bridges"] = bridge_mr_groups(board,copper,terms)
    finally:
        for key,value in backup.items():
            setattr(geom,key,value)


def apply(board):
    """Add copper/parts in memory. The caller owns project files and zone refill."""
    terminals, placed, missing, links, local, supplies, mr = add_parts(board)
    print(f"Placed {len(placed)} slot reset and presence parts; missing {missing}", flush=True)
    layers = (p.In28_Cu,p.In26_Cu,p.In24_Cu,p.In22_Cu,p.In18_Cu,p.In16_Cu,p.In5_Cu)
    copper,pending = switch.copper_routes(board,terminals,links+tree(terminals,mr),layers)
    print(f"Routed {len(copper)} cross-board sidebands, {len(pending)} pending", flush=True)
    local_open,plane_open,vias = add_local(board,terminals,local,supplies)
    report = {"placements":placed,"missing":missing,"copper":copper,"pending":pending,"local_open":local_open,
              "plane_open":plane_open,"power_vias":vias,
              "delay_ms_min_typ_max":[180,300,420],"timing_requires_powered_refclk":True}
    repair(board, report)
    return report


def repair_filled_returns(board, report):
    """Join reset-control supply and return islands found after native fill."""
    terms = components(board)
    geom = power.clearance
    variables = ("CLEARANCE","WIDTH","VIA","DRILL","GRID","ROUTING_LAYERS","TOP","INNER")
    backup = {key:getattr(geom,key) for key in variables}
    try:
        power.copper_settings()
        copper = power.LayerAwareCopper(board,power.net_pads(board))
        board.BuildConnectivity()
        graph = board.GetConnectivity()
        bridges, opens = [], []
        for net_name, pin in ((GND, "B13"), (AUX, "B11")):
            reference = terms["J1"][pin]
            reached = {power.uid(reference), *(power.uid(item) for item in graph.GetConnectedItems(reference))}
            pending = []
            targets = [pad for ports in terms.values() for pad in ports.values()
                       if pad.GetNetname() == net_name and power.uid(pad) in reached]
            for ref in report["placements"]:
                for pin, pad in terms[ref].items():
                    if pad.GetNetname() != net_name or power.uid(pad) in reached:
                        continue
                    island = {power.uid(pad), *(power.uid(item) for item in graph.GetConnectedItems(pad))}
                    pos = power.xy(pad.GetPosition())
                    ordered = sorted(targets, key=lambda q: (power.pad_face(q) != power.pad_face(pad),
                                                             math.dist(pos, power.xy(q.GetPosition()))))
                    for target in ordered[:5]:
                        if checked_route(board, copper, pad, target):
                            bridges.append((ref, pin))
                            reached.update(island)
                            break
                    else:
                        pending.append((ref, pin))
            opens.extend((ref, pin) for ref, pin in pending if power.uid(terms[ref][pin]) not in reached)
        report["filled_return_bridges"] = bridges
        report["filled_return_pending"] = opens
        return bool(bridges)
    finally:
        for key,value in backup.items():
            setattr(geom,key,value)


def audit(board, report):
    board.BuildConnectivity()
    graph, terms = board.GetConnectivity(), components(board)
    clusters = {}

    def linked(a,b):
        aa,bb = (terms.get(ref,{}).get(pin) for ref,pin in (a,b))
        if aa is None or bb is None:
            return False
        ident = power.uid(aa)
        if ident not in clusters:
            clusters[ident] = {ident,*(power.uid(item) for item in graph.GetConnectedItems(aa))}
        return power.uid(bb) in clusters[ident]

    slots = {}
    for i in range(1,13):
        u,j,rt,rb,rc,ro,rp,cb,cf,tp = slot_refs(i)
        aux,gnd = (j,"B11"),(j,"B13")
        connections = {
            "perst":((u,"6"),(j,"B10")), "mr":((u,"4"),MR), "fail_low":((u,"4"),("R9899","1")),
            "fail_low_gnd":(("R9899","2"),gnd), "vdd":((u,"1"),aux), "ground":((u,"5"),gnd),
            "ep":((u,"7"),gnd), "sense_12v":((rt,"1"),(j,"B1")), "sense_top":((rt,"2"),(u,"2")),
            "sense_bottom":((rb,"1"),(u,"2")), "sense_ground":((rb,"2"),gnd), "sense_filter":((cf,"1"),(u,"2")),
            "sense_filter_ground":((cf,"2"),gnd), "ct":((rc,"2"),(u,"3")), "ct_vdd":((rc,"1"),aux),
            "perst_pullup":((ro,"2"),(u,"6")), "perst_pullup_vdd":((ro,"1"),aux),
            "bypass":((cb,"1"),(u,"1")), "bypass_ground":((cb,"2"),gnd),
            "presence":((rp,"2"),(j,"A12")), "presence_vdd":((rp,"1"),aux), "presence_tp":((tp,"1"),(j,"A12")),
        }
        slots[i] = {name:linked(a,b) for name,(a,b) in connections.items()}
    report["native_audit"] = slots
    report["native_complete_slots"] = [i for i,checks in slots.items() if all(checks.values())]
    report["native_electrical_complete_slots"] = [i for i,checks in slots.items()
                                                  if all(ok for name,ok in checks.items() if name!="presence_tp")]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board",type=Path)
    parser.add_argument("candidate",type=Path)
    args = parser.parse_args()
    if args.board.resolve() == args.candidate.resolve():
        parser.error("Use a separate path for the trial board")
    board = p.LoadBoard(str(args.board.resolve()))
    report = apply(board)
    args.candidate.parent.mkdir(exist_ok=True)
    board.BuildConnectivity()
    p.ZONE_FILLER(board).Fill(board.Zones())
    if repair_filled_returns(board,report):
        board.BuildConnectivity()
        p.ZONE_FILLER(board).Fill(board.Zones())
    p.SaveBoard(str(args.candidate.resolve()),board)
    project = args.board.with_suffix(".kicad_pro")
    if project.exists():
        args.candidate.with_suffix(".kicad_pro").write_bytes(project.read_bytes())
    audit(p.LoadBoard(str(args.candidate.resolve())),report)
    write_report(args.candidate.with_suffix(".routing.json"),report)
    print(f"Complete slots: {report['native_complete_slots']}; missing {report['missing']}",flush=True)
