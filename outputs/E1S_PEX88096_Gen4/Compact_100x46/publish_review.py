"""Replace the review PCB only after known board connectivity survives a merge."""

import argparse
import json
from pathlib import Path
import shutil

import pcbnew as pcb

from resize_compact import NAME, OUT
from audit_manufacturing import inspect
from audit_pcie import audit
from build_routed import write_report
from route_clock import verify as verify_clock
from route_host import EVIDENCE
from route_host_hs import pair_plan, verify as verify_host
from route_slot_reset import audit as audit_reset
from route_slot_support import audit_filled
from route_switch import verify as verify_links


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def publish(candidate, drc_path, clock_report_path):
    target = OUT / (NAME + ".kicad_pcb")
    if candidate.resolve() == target:
        raise ValueError("Verify a separate candidate before replacing the review board")
    before = read(OUT / "ROUTING_STATUS.json")
    drc = read(drc_path)
    bad = {"shorting_items", "clearance", "courtyards_overlap", "solder_mask_bridge", "copper_edge_clearance"}
    if (bad & {row["type"] for row in drc["violations"]}):
        raise ValueError("Native DRC reports a new placement or copper conflict")
    board = pcb.LoadBoard(str(candidate))
    continuity = audit(board, OUT)
    if continuity["unclosed_pair_sections"] or continuity["outline_mm"] != [100, 46]:
        raise ValueError("PCIe copper or board dimensions changed in the candidate")
    power = json.loads(json.dumps(audit_filled(board)))
    if power != before["slot_power_native"]:
        raise ValueError("A slot power, return or eFuse control connection regressed")
    usb4 = verify_host(board, pair_plan(board, before["host_support"], read(EVIDENCE)))
    if len(usb4) != 20 or not all(all(pins.values()) for pins in usb4.values()):
        raise ValueError("USB4 continuity did not survive the merge")
    clocks = verify_clock(board)
    supply = read(clock_report_path)["supply"]
    checked_supply = verify_links(board, supply)
    if len(clocks) != 14 or not all(clocks.values()) or checked_supply["disconnected"]:
        raise ValueError("Clock signal or supply continuity did not survive the merge")
    checked_supply["unrouted"] = supply["pending"]
    checked_supply["unplaced"] = supply["missing"]
    if any(foot.GetReference() == "U9801" for foot in board.GetFootprints()):
        reset = {}
        audit_reset(board, reset)
        if reset["native_electrical_complete_slots"] != list(range(1, 13)):
            raise ValueError("A required reset, power-valid or presence connection regressed")
        before["slot_reset_native"] = reset
    elif "slot_reset_native" in before:
        raise ValueError("A candidate cannot remove a verified slot reset network")

    review = inspect(candidate, drc_path)
    review["board"] = target.name
    backup = OUT / "work" / "Pre_Manufacturing_Review.kicad_pcb"
    if not backup.exists():
        shutil.copy2(target, backup)
    shutil.copy2(candidate, target)
    shutil.copy2(drc_path, OUT / "DRC.json")
    before.update(continuity=continuity, thunderbolt_pair_sections_verified=usb4, slot_power_native=power,
                  reference_clock_native=clocks, reference_clock_supply_native=checked_supply,
                  fabrication_ready=False)
    boot_report = candidate.with_suffix(".boot.json")
    if boot_report.is_file():
        before["boot_subcircuit"] = read(boot_report)
    write_report(OUT / "ROUTING_STATUS.json", before)
    write_report(OUT / "FAB_AUDIT.json", review)
    print("Updated 100x46 review PCB with PCIe, USB4, slot, clock and clock-supply continuity verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("drc", type=Path)
    parser.add_argument("clock_report", type=Path)
    args = parser.parse_args()
    publish(args.candidate.resolve(), args.drc.resolve(), args.clock_report.resolve())
