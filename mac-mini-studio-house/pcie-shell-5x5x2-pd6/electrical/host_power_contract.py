"""Public-source CPU power-ball audit and partial Intel 842704 start-up trace check.
CSV transition rows must be simultaneous snapshots (digital, chronological, lossless).
A passing trace is not an analog transient / VR / UEFI / PCIe Gen5 validation.
"""
import argparse
from collections import Counter
import csv
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import sys

POWER_COUNT = {
    "VSS": 776, "VCCCORE": 188, "VCCGT": 165, "VCCSA": 29, "VDD2": 33,
    "VCCRTC": 2, "VCCPRIM_IO": 7, "VCCPRIM_VNNAON": 19,
    "VCCPRIM_VNNAON_FLTRA": 1, "VCCPRIM_VNNAON_FLTRB": 1,
    "VCCPRIM_1P8": 6, "VCCPRIM_1P8_FLTRA": 1, "VCCPRIM_3P3": 2,
}
CONTROL = {
    "EY9": "VIDSOUT", "FB8": "VIDSCK", "EV9": "VIDALERT#",
    "EY32": "SYS_PWROK", "DW13": "RSMRST#", "FC32": "PLT_PWROK",
    "EL23": "GPP_B13/PLTRST#/USB-C_GPP_B13",
}
DC_SHA = "e09485dba4f1402ccd01782688fa3c5a3bcc35218f06c99ba31eb6efe9f5d164"
FIELDS = ("time_ms", "pcie_rails_valid", "core_well_rails_valid",
          "plt_pwrok", "pltrst_n", "rsmrst_n")
HARDWARE = {
    "cpu_package_power_policy_w": 50,
    "epr_max_input_w": 240,
    "battery_energy_target_wh": 100,
    "fabrication_ready": False,
    "physical_power_sequence_verified": False,
}

def audit(ballout, electrical, stream):
    from intel_ballmap import source
    from openpyxl import load_workbook
    pins, _, _ = source(ballout)
    if hashlib.sha256(electrical.read_bytes()).hexdigest() != DC_SHA:
        raise ValueError("Unexpected Intel electrical workbook revision")
    ws = load_workbook(electrical, read_only=True, data_only=True)["Power_Rail_DC_Specifications"]
    limits = {address: ws[address].value for address in ("K15", "K16", "K17", "K25", "K30")}
    if (limits["K16"], limits["K17"], limits["K30"]) != (176, 134, 1.9):
        raise ValueError("Unexpected H 45W 6+8-core characterization values")
    counts = Counter(n for n, k, *_ in pins.values() if k in ("PWR", "GND") and n in POWER_COUNT)
    if counts != POWER_COUNT or any(pins[ball][0] != n for ball, n in CONTROL.items()):
        raise ValueError("Power/control ballout does not match verified template")
    writer = csv.writer(stream)
    writer.writerow(("cpu_ball", "official_signal", "official_io", "role", "implementation_status"))
    sense_count = 0
    for ball, (n, io, *_unused) in sorted(pins.items()):
        if n in POWER_COUNT and io in ("PWR", "GND"):
            role = "rail"
        elif io in ("PWR_SENSE", "GND_SENSE"):
            role = "sense_do_not_merge_with_power_plane"
            sense_count += 1
        elif ball in CONTROL:
            role = "management_signal"
        else:
            continue
        writer.writerow((ball, n, io, role, "source_only_unrouted"))
    return {**HARDWARE, "ball_counts": counts, "sense_balls": sense_count,
            "official_workbook_dc_cells": limits, "control_balls": CONTROL}

def trace(stream):
    rows = csv.DictReader(stream)
    if tuple(rows.fieldnames or ()) != FIELDS:
        raise ValueError("wrong CSV header; expected " + ",".join(FIELDS))
    errors = []
    last_time = pcie_since = None
    last_pg = False
    boot_assertions = 0
    samples = 0
    for line, row in enumerate(rows, 2):
        try:
            t = Decimal(row["time_ms"])
        except (InvalidOperation, TypeError):
            raise ValueError(f"line {line}: invalid time") from None
        if not t.is_finite() or t < 0 or (last_time is not None and t <= last_time):
            raise ValueError(f"line {line}: finite, nonnegative, strictly increasing time required")
        if None in row or any(row[k] not in ("0", "1") for k in FIELDS[1:]):
            raise ValueError(f"line {line}: invalid signal state; only 0/1 permitted")
        pcie, core, pg, rst, resume = (row[k] == "1" for k in FIELDS[1:])
        if samples == 0 and (pcie or core or pg or rst):
            errors.append(f"{t}ms: start the capture with rails invalid and reset asserted")
        pcie_since = (pcie_since if pcie_since is not None else t) if pcie else None
        if pg and not last_pg:
            boot_assertions += 1
            if pcie_since is None or t - pcie_since < 99:
                errors.append(f"{t}ms: PCIe-related power valid for less than 99ms at PLT_PWROK assertion")
        if pg and not core:
            errors.append(f"{t}ms: PLT_PWROK high with core-well rails invalid")
        if pg and not pcie:
            errors.append(f"{t}ms: PLT_PWROK high with PCIe-related rails invalid")
        if not pg and rst:
            errors.append(f"{t}ms: PLTRST# released with PLT_PWROK low")
        if pg and not last_pg and last_time is not None and not resume:
            # Board policy (stricter fail-closed entry), not proof of detecting
            # arbitrarily short pulses or a general Intel RSMRST timing limit.
            errors.append(f"{t}ms: PD6 policy rejects rising PLT_PWROK while RSMRST# asserted")
        last_pg, last_time = pg, t
        samples += 1
    if not boot_assertions:
        errors.append("No rising PLT_PWROK was captured")
    return {**HARDWARE, "boot_assertions": boot_assertions, "samples": samples,
            "errors": errors, "public_rules_trace_pass": not errors}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("audit")
    for name in ("ballout", "electrical", "csv_out"):
        p.add_argument(name, type=Path)
    t = sub.add_parser("trace")
    t.add_argument("capture", type=Path)
    a = parser.parse_args()
    try:
        if a.command == "audit":
            with a.csv_out.open("w", newline="", encoding="utf-8") as stream:
                result = audit(a.ballout, a.electrical, stream)
        else:
            with a.capture.open(newline="", encoding="utf-8") as stream:
                result = trace(stream)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(bool(result.get("errors")))
    except (ValueError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2

if __name__ == "__main__":
    sys.exit(main())
