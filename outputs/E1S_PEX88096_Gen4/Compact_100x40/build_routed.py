"""Build the electrically reviewed routing candidate from the compact placement PCB."""

import argparse
import json
from pathlib import Path
import shutil

import pcbnew as pcb

from audit_pcie import audit
from lane_scope import apply_lane_scope
from route_host import augment_host
from route_pcie import continue_pcie, route_pcie
from route_switch import apply as add_switch_support
from route_switch import verify as verify_switch_support


def write_report(path, payload):
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def save(board, file):
    if not pcb.SaveBoard(str(file), board):
        raise RuntimeError(f"Could not save {file}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("placement_board", type=Path)
    parser.add_argument("output_board", type=Path)
    args = parser.parse_args()
    baseline = args.placement_board.resolve()
    output = args.output_board.resolve()
    if output == baseline:
        parser.error("Use a separate filename to retain the placement source")
    data_dir = baseline.parent
    board = pcb.LoadBoard(str(baseline))
    pairs = route_pcie(board, data_dir, grid_fallback=False)
    host = augment_host(board)
    pairs = continue_pcie(board, pairs, data_dir)
    pairs = continue_pcie(board, pairs, data_dir, fine=True)
    pairs = continue_pcie(board, pairs, data_dir, reserve_only=True)
    lane_scope = apply_lane_scope(board)
    switch = add_switch_support(board)
    sync_slot_libraries(board, args.revw_board, output.parent)
    save(board, output)
    config = output.with_suffix(".kicad_pro")
    if not config.exists():
        shutil.copy2(baseline.with_suffix(".kicad_pro"), config)
    rebuilt = pcb.LoadBoard(str(output))
    switch["native_connectivity"] = verify_switch_support(rebuilt, switch)
    report = {"host": host, "routes": pairs, "lane_scope": lane_scope, "switch_support": switch,
              "continuity": audit(rebuilt, data_dir), "fabrication_ready": False}
    write_report(output.with_suffix(".routing.json"), report)


if __name__ == "__main__":
    main()
