"""Architecture gate. Logical links and package footprints, not BGA pin assignments."""
from pathlib import Path
import argparse
import json

CPU = "Intel Core Ultra 7 265H"
CPU_SOURCE = "https://www.intel.com/content/www/us/en/products/sku/241750/intel-core-ultra-7-processor-265h-24m-cache-up-to-5-30-ghz/specifications.html"
# These are abstract names, never Intel pin-bank / port IDs.
PORTS = {"G5-0": (5, 8), "G4-A": (4, 4), "G4-B": (4, 4),
         "G4-C": (4, 4), "G4-D": (4, 4), "G4-E": (4, 4)}
DIRECT_SLOTS = {"E1S 1.1": ("G4-A",4), "E1S 1.2": ("G5-0",4), "E1S 1.3": ("G4-B",4),
                "E1S 2.1": ("G4-C",4), "E1S 2.2": ("G4-D",4), "E1S 2.3": ("G4-E",4)}
BOARD_LIMITS = (110, 102, 8.5)
# XY reservations, not footprints for PCB layout. Package height is unverified.
PLACEMENT = {
    "CPU_265H_PACKAGE": (-38, -21, 12, 4),
    "SOLDERED_LPDDR5X_LEFT": (-53, -22, -40, 5),
    "SOLDERED_LPDDR5X_REAR": (-36, 8, -10, 28),
    "CPU_LOW_PROFILE_VRM": (-52, -47, 15, -26),
    "EC_AND_FLASH": (-53, 10, -39, 26),
    "STORAGE_REFCLK_AND_SIDEBANDS": (-6, 10, 15, 32),
    "INTEGRATED_PD_EPR_DC_DC": (19, -48, 53, 22),
    "BACKPLANE_COLUMN_A_LINKS": (-48, 38, -19, 49),
    "BACKPLANE_COLUMN_B_LINKS": (-14, 38, 14, 49),
    "BACKPLANE_COLUMN_C_LINKS": (19, 38, 48, 49),
    "REAR_DATA_IO_SIDEBAND": (31, 25, 51, 33),
}
CPU_VENDOR_TURBO_W = 115
CPU_PACKAGE_CAP_W = 50
CPU_SUSTAINED_CAP_TARGET_W = CPU_PACKAGE_CAP_W
CPU_SHORT_CAP_TARGET_W = CPU_PACKAGE_CAP_W


def validate_slots(mapping):
    if set(mapping) != set(DIRECT_SLOTS):
        raise ValueError("Require six unique physical bays in the 3×2 pack")
    seen = set()
    live = 0
    for slot, (p, w) in mapping.items():
        if p not in PORTS or p in seen or w != 4 or w > PORTS[p][1]:
            raise ValueError(f"Illegal or shared port for {slot}")
        seen.add(p)
        live += w
    return live


def validate_floorplan(rectangles):
    from itertools import combinations
    x, y, _ = BOARD_LIMITS
    for n, (xa, ya, xb, yb) in rectangles.items():
        if not (-x/2 < xa < xb < x/2 and -y/2 < ya < yb < y/2):
            raise ValueError(f"Out of board reservation: {n}")
    for (na, a), (nb, b) in combinations(rectangles.items(), 2):
        if min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1]):
            raise ValueError(f"Planar footprint overlap: {na}, {nb}")


def bandwidth(gen, lanes):
    # Single direction after 128b/130b coding, excludes all protocol/common fabric overhead.
    return (16 if gen == 4 else 32)*lanes*128/130/8


def record():
    used = validate_slots(DIRECT_SLOTS)
    validate_floorplan(PLACEMENT)
    return {"processor":CPU, "processor_public_source":CPU_SOURCE,
            "retired_switch_in_this_revision":"PEX88096", "active_switch":None,
            "package":"FCBGA2049", "package_planform_mm":[50,25],
            "board_target_mm":BOARD_LIMITS, "board_reservations_xyxy_mm":PLACEMENT,
            "PD_EPR_DC_DC_on_host_board":True,
            "PD_placement_reserve_xy_mm":[34,70],
            "PD_height_and_full_load_on_board_verified":False,
            "logical_root_groups":PORTS, "logical_direct_slot_map":DIRECT_SLOTS,
            "total_advertised_lanes":sum(v[1] for v in PORTS.values()), "routed_lanes_target":used,
            "unused_gen5_lanes_not_an_other_root":4,
            "by_gen_payload_before_protocol_overhead_one_way_GBs":
                {f"Gen{g}_x4":round(bandwidth(g,4),3) for g in (4,5)},
            "cpu_w":{"intel_base":28,"intel_max_turbo":CPU_VENDOR_TURBO_W,
                     "hard_package_budget_target":CPU_PACKAGE_CAP_W,
                     "sustained_firmware_target":CPU_SUSTAINED_CAP_TARGET_W,
                     "short_firmware_target":CPU_SHORT_CAP_TARGET_W},
            "not_enabled_until_verified":["Intel platform lane multiplexing and simultaneous availability",
                     "x8 root operation with a single x4 endpoint, including permitted lane choice",
                     "UEFI all six NVMe and coexistence with data USB-C",
                     "backplane connector, port resets, reference clocks and power sequencing",
                     "full CPU pin map, memory routing/PDN and actual stack-up",
                     "EPR on-board power-stage component heights and thermal clearance",
                     "Gen5 channel loss including 3×2 backplane and copper isolation",
                     "firmware and hardware power cap, thermal and PD load envelope"],
            "development_status":"Architecture with validated arithmetic and planar reservations; not routed or production-ready"}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path)
    a = p.parse_args()
    data=json.dumps(record(),indent=2)+"\n"
    if a.output:
        a.output.write_text(data)
    else:
        print(data,end="")
