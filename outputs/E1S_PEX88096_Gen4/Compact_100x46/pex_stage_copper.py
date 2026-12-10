"""Fit local switching copper and calculate the compact PEX88096 PDN bounds."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import shutil
from statistics import mean

import pcbnew as pcb

import route_switch_power as power
from route_switch_power import TOP, BACK, position
from finish_pex_power import fine_copper


HERE = Path(__file__).resolve().parent
CURRENT_09 = 29.54 + 7.887
CURRENT_18 = 2.653 + 4.250
REFERENCE_09_BUDGET = .018
REFERENCE_18_BUDGET = .036
COPPER_RESISTIVITY_20 = 1.7241e-8
COPPER_ALPHA = .00393
DESIGN_TEMPERATURE_C = 85


# Local shapes around the verified controller and inductor pads only.
SWITCH_NODES = (
    (BACK, "PU2", ("8",), "PL4", "1", ((84.30, 36.10), (85.25, 36.02), (89.45, 36.45),
                                       (93.55, 36.57), (93.55, 39.42), (85.95, 39.42), (84.30, 38.55))),
    (TOP, "PU1", ("11", "12"), "PL3", "1", ((87.89, -3.44), (89.32, -3.44), (90.23, -2.73),
                                        (91.24, -1.56), (92.36, -1.28), (92.36, 3.26),
                                        (89.82, 3.26), (89.18, .48), (88.79, -2.35), (87.89, -2.35))),
)


def copper_area(board, name, net, layer, outline_points):
    zone = pcb.ZONE(board)
    zone.SetLayer(layer)
    zone.SetNet(net)
    zone.SetZoneName(name)
    zone.SetPadConnection(pcb.ZONE_CONNECTION_FULL)
    zone.SetLocalClearance(pcb.FromMM(.15))
    zone.SetMinThickness(pcb.FromMM(.22))
    zone.SetIslandRemovalMode(pcb.ISLAND_REMOVAL_MODE_ALWAYS)
    outline = zone.Outline()
    outline.NewOutline()
    for x, y in outline_points:
        outline.Append(pcb.FromMM(x), pcb.FromMM(y))
    board.Add(zone)


def named_pads(parts, reference, numbers):
    return [pad for pad in parts[reference].Pads() if pad.GetNumber() in numbers]


def move_input_cap(board):
    """Move an unfinished VIN bypass to the regulator's VIN side before routing SW."""
    parts = {part.GetReference(): part for part in board.GetFootprints()}
    cap = parts["PC4"]
    board.BuildConnectivity()
    connectivity = board.GetConnectivity()
    if any(isinstance(item, (pcb.PCB_TRACK, pcb.ZONE)) for pad in cap.Pads()
           for item in connectivity.GetConnectedItems(pad)):
        raise ValueError("PC4 already connected")
    reserved = {side: {ref: power.bounds(part) for ref, part in parts.items() if part.GetLayer() == side and ref != "PC4"}
                for side in (TOP, BACK)}
    traces = power.track_obstacles(board, reserved)
    original = position(cap)
    step = power.find_footprint(cap, TOP, (81.65, 3.95), 3.0, ('2', (84.725, -2.15)),
                                power.box_mm(board.GetBoardEdgesBoundingBox()), reserved[TOP], traces[TOP])
    if step is None:
        raise ValueError("No cleared PC4 input bypass location")
    cap.SetPosition(power.VEC(position(step)))
    cap.SetOrientationDegrees(step.GetOrientationDegrees())
    return {"PC4": {"original_mm": original, "new_mm": position(cap), "new_angle_deg": cap.GetOrientationDegrees()}}


def demonstrate_switch_nodes(board):
    parts = {part.GetReference(): part for part in board.GetFootprints()}
    for layer, regulator, pins, coil, pin, points in SWITCH_NODES:
        controller = named_pads(parts, regulator, pins)
        output, = named_pads(parts, coil, (pin,))
        signals = {pad.GetNetname() for pad in (*controller, output)}
        if len(signals) != 1 or not all(pad.IsOnLayer(layer) for pad in (*controller, output)):
            raise ValueError(f"Switch-node footprint moved or net mismatch: {regulator}/{coil}")
        copper_area(board, f"{regulator} switching-node trial", output.GetNet(), layer, points)


def layer2_switch_bridge(board):
    """Use qualified-size laser landing sites to bypass top-side control traces."""
    parts = {part.GetReference(): part for part in board.GetFootprints()}
    phases = named_pads(parts, "PU1", ("11", "12"))
    output, = named_pads(parts, "PL3", ("1",))
    net = output.GetNet()
    code = net.GetNetCode()
    if len(phases) != 2 or any(pad.GetNetCode() != code for pad in phases):
        raise ValueError("Missing TPS54821 PH pins or wrong switch net")
    if not all(pad.IsOnLayer(TOP) for pad in (*phases, output)):
        raise ValueError("TPS54821 switching loop changed PCB side")
    pcie = power.switch.pcie
    plan = []
    with fine_copper(board) as copper:
        for pad in phases:
            x, y = position(pad)
            for dx in (-.25, .25):
                plan.append((pad.GetNumber(), (x+dx, y)))
        # The inductor's wide rectangular termination provides a useful via array.
        x, y = position(output)
        plan.extend(("PL3.1", (x+dx, y+dy)) for dx in (-.65, 0, .65) for dy in (-.62, 0, .62))
        placed = Counter()
        for terminal, point in plan:
            if (any(not copper.clear(layer, code, point, point, pcie.LASER_LAND/2)
                    for layer in (TOP, pcb.In1_Cu))
                    or not copper.clear_obstacles("holes", code, point, point, pcie.LASER_DRILL/2 + .251)):
                continue
            pcie.add_via(board, net, point, pcb.VIATYPE_MICROVIA, (TOP, pcb.In1_Cu), pcie.LASER_LAND, pcie.LASER_DRILL)
            copper.trace((TOP, pcb.In1_Cu), code, point, point, pcie.LASER_LAND/2)
            copper.trace(("holes",), -1, point, point, pcie.LASER_DRILL/2)
            placed[terminal] += 1
    if placed["11"] < 2 or placed["12"] < 2 or placed["PL3.1"] < 6:
        raise ValueError(f"Insufficient laser landings for the 1.8-V switch section: {dict(placed)}")
    copper_area(board, "PU1 switching-node layer 2 trial", net, pcb.In1_Cu,
                ((87.65,-3.51), (89.02,-3.51), (91.65,-.95), (92.05,2.85),
                 (91.82,3.12), (89.62,3.08), (88.75,-.05), (87.65,-2.27)))
    return dict(placed)


def local_switch_connectivity(board):
    parts = {part.GetReference(): part for part in board.GetFootprints()}
    board.BuildConnectivity()
    connectivity = board.GetConnectivity()
    result = {}
    for _, regulator, pins, coil, pin, _ in SWITCH_NODES:
        controller = named_pads(parts, regulator, pins)
        output, = named_pads(parts, coil, (pin,))
        members = {position(item) for item in connectivity.GetConnectedItems(output)
                   if isinstance(item, pcb.PAD) and item.GetNetname() == output.GetNetname()}
        linked = [position(pad) for pad in controller if position(pad) in members]
        result[f"{regulator}-{coil}"] = {"net": output.GetNetname(), "pad_count": len(controller),
                                          "pads_connected_to_coil": len(linked)}
    return result


def lane_budget(length_mm, width_mm, foil_um, layers, current_a):
    resistivity = COPPER_RESISTIVITY_20 * (1 + COPPER_ALPHA * (DESIGN_TEMPERATURE_C - 20))
    resistance_ohm = resistivity * length_mm * 1e-3 / (width_mm * 1e-3 * foil_um * 1e-6 * layers)
    return resistance_ohm, 1000 * resistance_ohm * current_a


def barrel_r_ohm(length_mm=1.42, hole_mm=.15, plating_mm=.025):
    area_mm2 = math.pi * ((hole_mm / 2 + plating_mm)**2 - (hole_mm / 2)**2)
    resistivity = COPPER_RESISTIVITY_20 * (1 + COPPER_ALPHA * (DESIGN_TEMPERATURE_C - 20))
    return resistivity * 1e3 * length_mm / area_mm2


def budget(board):
    parts = {part.GetReference(): part for part in board.GetFootprints()}
    bga = parts["U9002"]
    rails = {}
    for voltage, coil, current, allowance in (("P0V9", "PL4", CURRENT_09, REFERENCE_09_BUDGET),
                                              ("P1V8", "PL3", CURRENT_18, REFERENCE_18_BUDGET)):
        source, = named_pads(parts, coil, ("2",))
        balls = [pad for pad in bga.Pads() if pad.GetNetname() == "/PEX/" + voltage]
        analog = [pad for pad in bga.Pads() if pad.GetNetname() == "/PEX/" + voltage + "A"]
        xy = list(map(position, balls))
        center = tuple(map(mean, zip(*xy)))
        lengths = [math.dist(position(source), coord) for coord in xy]
        length = math.dist(position(source), center)
        via_sample_count = {"source_vias_per_leg": 28, "load_positive_vias": len(xy),
                            "load_return_vias": 200}
        # All via barrels share current ideally. HDI transitions and spreading are omitted.
        sample_via_dist = barrel_r_ohm() * sum(1 / n for n in (
            via_sample_count["source_vias_per_leg"], via_sample_count["source_vias_per_leg"],
            via_sample_count["load_positive_vias"], via_sample_count["load_return_vias"]))
        rows = []
        for foil, width, pairs in ((35, 45, 1), (70, 45, 1), (70, 35, 2), (70, 35, 3), (70, 35, 4), (70, 35, 5)):
            leg, _ = lane_budget(length, width, foil, pairs, current)
            total = 2 * leg + sample_via_dist
            rows.append({"foil_um": foil, "plane_width_mm_each": width, "supply_return_pairs": pairs,
                         "optimistic_drop_mV": round(1000 * current * total, 2),
                         "remaining_mV_before_spreading_and_dynamics": round(1000 * (allowance-current*total), 2)})
        rails[voltage] = {"coil_output_pad_mm": position(source), "digital_ball_center_mm": center,
                          "digital_ball_count": len(balls), "analog_ball_count": len(analog),
                          "semiconductor_reference_current_A": current, "drop_target_mV": 1000 * allowance,
                          "minimum_center_distance_mm": round(min(lengths), 3),
                          "to_centroid_mm": round(length, 3), "maximum_center_distance_mm": round(max(lengths), 3),
                          "total_resistance_budget_milliohm": round(1000 * allowance/current, 4),
                          "ideal_sample_via_counts": via_sample_count, "ideal_sample_drop_cases": rows}
    return {"copper_temperature_C": DESIGN_TEMPERATURE_C, "assumed_barrel_length_mm": 1.42,
            "assumed_finished_barrel_hole_mm": .15, "assumed_barrel_copper_mm": .025,
            "assumed_barrel_resistance_milliohm": round(1000 * barrel_r_ohm(), 4), "rails": rails,
            "occupied_signal_layers": dict(Counter(board.GetLayerName(t.GetLayer()) for t in board.GetTracks()
                                                   if not isinstance(t, pcb.PCB_VIA))),
            "release_ready": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--inspect-filled", action="store_true")
    parser.add_argument("--move-input-cap", action="store_true")
    parser.add_argument("--layer2-switch", action="store_true")
    parser.add_argument("--fill", action="store_true")
    args = parser.parse_args()
    board = pcb.LoadBoard(str(args.baseline))
    if args.inspect_filled:
        data = budget(board)
        data["local_switch_copper"] = local_switch_connectivity(board)
        args.candidate.write_text(json.dumps(data, indent=2)+"\n", encoding="utf-8")
        print(json.dumps(data, indent=2), flush=True)
        return
    if args.baseline.resolve() == args.candidate.resolve() or args.candidate.parent.resolve() == HERE:
        parser.error("Use a separate trial board under work")
    moved = move_input_cap(board) if args.move_input_cap else {}
    demonstrate_switch_nodes(board)
    laser = layer2_switch_bridge(board) if args.layer2_switch else {}
    if args.fill:
        board.BuildConnectivity()
        if not pcb.ZONE_FILLER(board).Fill(board.Zones()):
            raise RuntimeError("KiCad zone fill failed")
    pcb.SaveBoard(str(args.candidate), board)
    shutil.copy2(args.baseline.with_suffix(".kicad_pro"), args.candidate.with_suffix(".kicad_pro"))
    data = budget(board)
    data["movement"] = moved
    data["layer2_laser_sites"] = laser
    if args.fill:
        data["local_switch_copper"] = local_switch_connectivity(pcb.LoadBoard(str(args.candidate)))
    args.candidate.with_suffix(".pdn.json").write_text(json.dumps(data, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
