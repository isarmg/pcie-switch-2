"""Build a six-bay PD/battery packaging study; no powered circuit is modeled."""
import argparse
from itertools import combinations
from pathlib import Path

import cadquery as cq

from build_pcie_shell import DEPTH, HEIGHT, TOP, WALL, bounds, export, extend, generate
from print_models.build import planar_face, verify_wire, wire
from print_models.config import json_write, sha
from print_models.profiles import boundary
from check_compact_fit import BOARD
from pd6_platform import CPU_PACKAGE_CAP_W, record as platform_record

EPS = 1e-5
STUDY = "5x5x2-6e1s-pd"
HOST_LIMIT = 8.5
COPPER_Z = (27.5, 35.5, 43.5)
INTERFACE_Z = (29.5, 35.45, 37.5, 43.45)
COPPER_MM = 2.0
COPPER_PROFILE_OFFSET_FROM_WALL_MM = 0.25
BANK_SHIFT_Y_MM = -1.05
BACKPLANE_RELIEF = (-48.5, 55.98, 48.5, 57.78)

INTERFACE_ALLOWANCE_MM = 0.05
PD_V, PD_A = 48, 5
EFFICIENCY_BUDGET = 0.90
TRANSIENT_RESERVE_W = 20
DISK_ACTIVE_W, DISK_IDLE_W, CPU_TURBO_W = 25, 5, CPU_PACKAGE_CAP_W


def host_basis():
    # Reuse only the measured component bounding envelopes from the old 12-bay STEP.
    src = cq.importers.importStep(str(BOARD)).val().Solids()
    groups = {"backplane_socket": [], "panel_usbc": [], "host_remainder": []}
    for solid in src:
        b = solid.BoundingBox()
        if abs(b.xlen-6) < .001 and abs(b.zmax-10.645) < .001:
            group = "backplane_socket"
        elif (b.zmin < -7 and b.zmax < 0 and b.xlen <= 3.001 and
              any(b.xmin >= c-1.501 and b.xmax <= c+1.501 for c in (76, 88))):
            group = "panel_usbc"
        else:
            group = "host_remainder"
        groups[group].append(b)
    counts = {k: len(v) for k, v in groups.items()}
    if counts != {"backplane_socket": 12, "panel_usbc": 10, "host_remainder": 433}:
        raise ValueError(f"Re-evaluate old STEP before applying the exclusion: {counts}")
    residual = groups["host_remainder"]
    dz = max(b.zmax for b in residual) - min(b.zmin for b in residual)
    if dz > HOST_LIMIT:
        raise ValueError("Host target is already exceeded by the measured remaining parts")
    return {"step_sha256": sha(BOARD), "solids_by_group": counts,
            "remaining_host_height_mm": round(float(dz), 4), "host_packaging_target_mm": HOST_LIMIT,
            "remaining_host_excludes": ["rear I/O daughterboard", "SSD sockets", "heatsinks and thermal pads"]}


def power_budget():
    source = PD_V*PD_A
    dc = source*EFFICIENCY_BUDGET
    def other(disks):
        return dc-TRANSIENT_RESERVE_W-CPU_TURBO_W-disks
    return {"standard":"USB PD 3.1 EPR", "contract_48V_5A_required": True,
            "input_max_W":source, "planning_dc_efficiency_assumption":EFFICIENCY_BUDGET,
            "estimated_downstream_W":dc,"downstream_design_reserve_W":TRANSIENT_RESERVE_W,
            "CPU_budget_W":CPU_TURBO_W,"six_disks_max_avg_W":6*DISK_ACTIVE_W,
            "three_active_three_idle_W":3*(DISK_ACTIVE_W+DISK_IDLE_W),
            "six_disks_at_proposed_15W_each_W":90,
            "remaining_other_loads_at_15W_disk_cap_W":other(90),
            "remaining_other_loads_all_disks_active_W":other(6*DISK_ACTIVE_W),
            "remaining_other_loads_three_disks_active_W":other(3*(DISK_ACTIVE_W+DISK_IDLE_W)),
            "status":"assumptions only; do not enable unrestricted six-drive load or charge concurrently until measured"}



def block(box):
    x0, y0, z0, x1, y1, z1 = box
    return cq.Solid.makeBox(x1-x0, y1-y0, z1-z0, cq.Vector(x0, y0, z0))


def plate_profile():
    return extend(boundary("mac-mini", "g4", WALL+COPPER_PROFILE_OFFSET_FROM_WALL_MM)[0], DEPTH)


def copper_plate(z):
    plate = cq.Solid.extrudeLinear(wire(plate_profile(), z), [], (0, 0, COPPER_MM))
    x0, y0, x1, y1 = BACKPLANE_RELIEF
    return plate.cut(block((x0, y0, z-.1, x1, y1, z+COPPER_MM+.1)), tol=1e-7)


def layout():
    boxes = {
        "PD and DC-DC reserve": (-56, -48, 3, -7, 48, 15),
        "Battery including protection reserve": (6, -48, 3, 55, 48, 15),
        "Host board full-height reserve": (-55, -51, 17, 55, 51, 17+HOST_LIMIT),
        "New backplane laminate reserve": (-48.25, 57.33, 28.3, 48.25, 58.53, 45.7),
    }
    slim = DEPTH/2-WALL-COPPER_PROFILE_OFFSET_FROM_WALL_MM
    for i, z in enumerate(COPPER_Z, 1):
        # Bounding records; actual plate shape is the G4 wire and enclosed relief, not the rectangle.
        boxes[f"Copper plate {i}"] = (-slim, -slim, z, slim, slim, z+COPPER_MM)
    # Reserved dielectric interface volumes, not validated film specifications.
    for i, z in enumerate(INTERFACE_Z, 1):
        boxes[f"Dielectric interface allowance {i}"] = (-48.25, -54, z, 48.25, 45,
                                                       z+INTERFACE_ALLOWANCE_MM)
    mating = set()
    for layer, z in enumerate((29.55, 37.55), 1):
        for col, x in enumerate((-32.5, 0, 32.5), 1):
            drive, socket = f"E1S {layer}.{col}", f"Socket {layer}.{col}"
            boxes[drive] = (x-15.75, -57.33, z, x+15.75, 54.16, z+5.9)
            boxes[socket] = (x-14, 48.28, z-.05, x+14, 57.33, z+5.95)
            mating.add(frozenset((drive, socket)))
    for name, original in tuple(boxes.items()):
        if name.startswith(("E1S ", "Socket ", "Dielectric ", "New backplane")):
            x0, y0, z0, x1, y1, z1=original
            boxes[name]=(x0,y0+BANK_SHIFT_Y_MM,z0,x1,y1+BANK_SHIFT_Y_MM,z1)
    return boxes, mating


def volume(shape):
    return sum(s.Volume() for s in shape.Solids())


def validate(boxes, mating):
    inner = extend(boundary("mac-mini", "g4", WALL)[0], DEPTH)
    cavity = cq.Solid.extrudeLinear(wire(inner, WALL), [], (0, 0, TOP-WALL))
    pieces = {name: (copper_plate(box[2]) if name.startswith("Copper plate") else block(box))
              for name, box in boxes.items()}
    for name, solid in pieces.items():
        missing = volume(solid.cut(cavity, tol=1e-7))
        if missing > EPS:
            raise ValueError(f"{name} exceeds the actual G4 cavity: {missing:.5f} mm^3")
    overlaps = set()
    for (an, a), (bn, b) in combinations(pieces.items(), 2):
        pair = frozenset((an, bn))
        overlap = volume(a.intersect(b, tol=1e-7))
        if overlap > EPS:
            if pair not in mating:
                raise ValueError(f"Unexpected overlap {an} / {bn}: {overlap:.5f} mm^3")
            overlaps.add(pair)
    if overlaps != mating:
        raise ValueError("A connector no longer reaches its card-edge envelope")
    pd = boxes["PD and DC-DC reserve"]
    battery = boxes["Battery including protection reserve"]
    if pd[2] != battery[2] or pd[5] != battery[5] or pd[3] >= battery[0]:
        raise ValueError("PD and battery must remain side-by-side in one height band")
    return pieces


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    assembly = out/"pcie-5x5x2-g4-assembly.step"
    if not assembly.is_file():
        generate(out)
    # Do not silently accept a stale or modified shell.
    import json
    summary = json.loads((out/"validation.json").read_text())
    if summary["external_mm"] != [DEPTH, DEPTH, HEIGHT] or sha(assembly) != summary["sha256"][assembly.name]:
        raise ValueError("Expected the verified 5×5×2 shell")
    shell = cq.importers.importStep(str(assembly)).val()
    bounds(shell, 0, HEIGHT, DEPTH)
    basis = host_basis()
    boxes, mating = layout()
    parts = validate(boxes, mating)
    plate_file = out/f"{STUDY}-copper-plate.step"
    plate = export(copper_plate(0), plate_file)
    copper_top = planar_face(plate, COPPER_MM)
    copper_slot, = copper_top.innerWires()
    web_mm = copper_top.outerWire().distance(copper_slot)
    if web_mm < .9:
        raise ValueError(f"Backplane slot wall ligament below packaging target: {web_mm}")
    contour = verify_wire(plate_profile(), copper_top.outerWire(), COPPER_MM, 4)
    envelope = export(cq.Compound.makeCompound(list(parts.values())), out/f"{STUDY}-internals.step")
    complete = export(cq.Compound.makeCompound([shell, envelope]), out/f"{STUDY}-assembly.step")
    if len(envelope.Solids()) != 23 or len(complete.Solids()) != 25:
        raise ValueError("Unexpected STEP readback solid count")
    bounds(complete, 0, HEIGHT, DEPTH)
    report = {
        "profile": STUDY, "units": "mm",
        "external_mm": [DEPTH, DEPTH, HEIGHT], "internal_height_mm": round(HEIGHT-2*WALL, 3),
        "fixed_slots": 6, "drive_layout": [3, 2], "disk_nominal_mm": [31.5,111.49,5.9],
        "parts_and_reservations_xyzxyz_mm": boxes,
        "planar_packaging_targets": {"host_mm": [110,102], "pd_mm": [49,96],
                                     "battery_including_protection_mm": [49,96],
                                     "host_ground_area_ratio_vs_old_100_by_46": round(110*102/(100*46), 3),
                                     "central_separation_channel_mm": 13,
                                     "no_thermal_isolation_performance_claim": True},
        "host_basis": {**basis, "basis_is_legacy_258V_model_not_new_cpu_height":True},
        "platform": platform_record(), "power_budget": power_budget(),
        "clearances_mm": {"PD_to_battery_gap_x": 13, "floor_to_power": 1,
                          "power_to_mainboard": 2, "mainboard_to_sandwich": 2,
                          "disk_body_to_disk_body_vertical": 2.1, "socket_to_socket_vertical": 2,
                          "sandwich_to_roof": 3.3},
        "drive_sandwich": {"height_mm": 18.0, "copper_plates": 3, "plate_thickness_mm": COPPER_MM,
                           "interface_allowance_count": 4, "each_interface_allowance_mm": INTERFACE_ALLOWANCE_MM,
                           "no_pad_compression_or_part_tolerance_validated": True,
                           "plate_maximum_xy_mm": [DEPTH-2*(WALL+COPPER_PROFILE_OFFSET_FROM_WALL_MM)]*2,
                           "outline": "same underlying Mac mini G4; true inward normal clearance",
                           "plate_edge_clearance_normal_mm": COPPER_PROFILE_OFFSET_FROM_WALL_MM,
                           "bank_shift_toward_front_mm": abs(BANK_SHIFT_Y_MM),
                           "backplane_pass_through_xyxy_mm": BACKPLANE_RELIEF,
                           "smallest_web_around_backplane_slot_mm": round(float(web_mm), 4),
                           "plate_outer_wire_STEP_check": contour,
                           "copper_estimated_mass_g": round(volume(plate)*3*0.00896,1)},
        "static_cavity_and_nonmating_part_intersection_pass": True,
        "allowed_connector_card_edge_envelope_overlaps": len(mating),
        "shell_solids": len(shell.Solids()), "step_readback_solids": len(complete.Solids()),
        "not_verified": ["shipping module selection", "actual connector pin and locator geometry",
                         "cables, supports and service stroke", "copper attachment, component-height tolerance, dielectric and heat extraction", "enclosure cutouts and assembly sequence",
                         "PD negotiation, sustained power, loss of source and battery safety",
                         "signal integrity, power integrity and cooling"],
        "sha256": {p.name: sha(p) for p in (assembly, plate_file, out/f"{STUDY}-internals.step",
                                           out/f"{STUDY}-assembly.step")},
    }
    json_write(out/"pd6-layout-validation.json", report)
    print(f"Verified nominal 3x2 package in {out.name}: 23 internals + 2 shell solids")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=Path(__file__).parent/"pcie-shell-5x5x2-pd6")
    main(p.parse_args().output)
