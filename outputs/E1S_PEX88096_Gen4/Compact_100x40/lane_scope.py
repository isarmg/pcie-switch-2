"""Restrict the PEX88096 data footprint to one x4 uplink and twelve x4 slots."""

import csv
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
AIC_PINOUT = HERE.parent / "PEX88096_AIC" / "U2_ballout.csv"
SERDES_SIGNAL = re.compile(r"S([0-5])_(TX|RX)(\d+)([PN])")
UPSTREAM = {(0, lane) for lane in range(4)}
DOWNSTREAM = {(station, lane) for station in (3, 4, 5) for lane in range(16)}


def apply_lane_scope(board):
    switch = next(foot for foot in board.GetFootprints() if foot.GetReference() == "U9002")
    pads = {pad.GetNumber(): pad for pad in switch.Pads()}
    routed_nets = {track.GetNetCode() for track in board.GetTracks()}
    active = set()
    inactive = set()
    with AIC_PINOUT.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            match = SERDES_SIGNAL.fullmatch(row["pcb_net"])
            if not match:
                continue
            station, direction, lane, polarity = match.groups()
            physical_lane = int(station), int(lane)
            signal = (*physical_lane, direction, polarity)
            pad = pads[row["ball"]]
            if physical_lane in UPSTREAM | DOWNSTREAM:
                if not pad.GetNetCode():
                    raise ValueError(f"Selected PEX data pad {row['ball']} has no assigned net")
                active.add(signal)
            else:
                if pad.GetNetCode() and pad.GetNetCode() in routed_nets:
                    raise ValueError(f"Unexpected routed PEX lane outside the requested set: {row['pcb_net']}")
                pad.SetNet(None)
                inactive.add(signal)
    if len(active) != 208 or len(inactive) != 176:
        raise ValueError("PEX88 data ball counts do not match 4 upstream and 48 downstream lanes")
    return {
        "upstream_lanes": 4,
        "upstream_station_and_lanes": {"S0": [0, 1, 2, 3]},
        "downstream_lanes": 48,
        "downstream_ports": 12,
        "downstream_lanes_per_port": 4,
        "downstream_stations": ["S3", "S4", "S5"],
        "selected_data_balls": len(active),
        "other_fabric_data_balls_without_board_nets": len(inactive),
        "firmware_port_disable_verified": False,
    }
