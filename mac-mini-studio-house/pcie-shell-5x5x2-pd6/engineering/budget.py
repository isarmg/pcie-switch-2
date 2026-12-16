"""Reproduce the six-bay production-design budget; never grants fabrication approval."""
from decimal import Decimal as D
import json

def stack(plates, drives, interfaces, tolerance=0):
    return sum((D(str(i)) for i in [*plates, *drives, *interfaces, tolerance]), D(0))

def assess(stack_limit, stack_required, stock_drive, availability, evidence):
    return {
        "stock_drive_within_5p9mm": D(str(stock_drive)) <= D("5.9"),
        "height_pass": stack_required <= D(str(stack_limit)),
        "approved_for_fabrication": False,
        "part_status": availability,
        "unverified": tuple(k for k,v in evidence.items() if not v),
    }

def power(drive_w, *, efficiency=D(".90"), cpu=50, board=30, reserve=20):
    ratings = [D(str(i)) for i in (drive_w, efficiency,cpu,board,reserve)]
    disk, eta, cpu, board, reserve = ratings
    downstream=D(240)*eta
    load=cpu+board+6*disk
    return {"drive_limit_each_W":disk, "useful_budget_W":downstream-reserve,
            "cpu_package_W":cpu, "other_including_CPU_VRM_loss_W":board,
            "load_W":load,"headroom_after_reserve_W":downstream-reserve-load,
            "input_budget_W":D(240), "estimated_input_under_load_W":(load/eta).quantize(D(".01")),
            "front_end_loss_W":(load/eta-load).quantize(D(".01"))}

def record():
    nominal=stack([2]*3,[5.9]*2,[.05]*4)
    trial=stack([2.03]*3,[5.9]*2,[.20]*4,.50)
    evidence = {k:False for k in (
        "265H_package_design_and_OEM_firmware",
        "in_production_5p9mm_SSD_and_actual_breakout",
        "component_STEP_tolerance_mating_and_thermal_path",
        "PCB_signal_power_manufacturing_review",
        "prototype_power_thermal_filesystem_and_EMC_tests",
    )}
    return {
        "status":"engineering baseline, NOT FOR FABRICATION",
        "reference_commit":"37550691c946154b91721a5174efbd56a8281670",
        "external_mm":[127,127,50.8],"wall_mm":2,
        "nominal_18mm_DFM":assess(18,trial,5.9,"no volume SKU approved",evidence),
        "unmodified_PS1010_18mm_DFM":assess(18,stack([2]*3,[9.5]*2,[]),9.5,"9.5 mm stock E1.S",evidence),
        "two_reference_layers_nominal_mm":nominal,
        "candidate_tolerance_stack_mm":trial,"stack_limit_proposed_only_mm":D("19.50"),
        "proposed_margin_stack_mm":D("19.50")-trial,
        "proposed_roof_gap_mm":D("48.80")-(D("27.50")+D("19.50")),
        "power_budget_12W_design_target":power(12),
        "power_budget_25W_comparison":power(25),
        "hold_up_example_only": {
            "load_W":100,"assumed_conversion_efficiency":D(".85"),
            "3_sec_energy_J":(D(100)*3/D(".85")).quantize(D(".1")),
            "30_sec_energy_J":(D(100)*30/D(".85")).quantize(D(".1")),
            "note":"does not qualify a pack, peak current, protective circuit or complete OS shutdown"
        }
    }

if __name__=="__main__":
    print(json.dumps(record(),default=lambda x: float(x),indent=2))
