#!/usr/bin/env python3
"""Add routed raw supply and slow-signal handoffs to the mechanical board.
Neither CPU nor LPDDR is instantiated. Handoff pads are evaluation points.
"""
import argparse
import math
import re
from pathlib import Path

# Pad identifiers are stable electrical interfaces, not production footprints.
PATHS = {
    "SYS20_VRM_FEED": ("F.Cu", 2.4, [
        [(124,96),(115,96),(115,112),(110,117),(103.5,117)],
        [(115,96),(115,76),(109,70),(104,70)]]),
    "SYS_VRM_RETURN": ("B.Cu", 2.4, [
        [(124,100),(119,100),(119,114),(112,121),(103.5,121)],
        [(119,100),(119,77),(110,68),(104,66)]]),
    "CPU_VRM_EN_IF": ("F.Cu", .22, [
        [(46,78.5),(49,78.5),(50.9,80.4),(50.9,105.7),(52.4,107.2),(54,107.2)]]),
    "CPU_VRM_PG_IF": ("F.Cu", .22, [
        [(46,80),(48.5,80),(50.3,81.8),(50.3,106.3),(52.7,108.7),(56,108.7)]]),
    "MEM_VRM_EN_IF": ("F.Cu", .22, [
        [(46,58),(51.8,58),(51.8,63.3),(52.5,64)]]),
    "MEM_VRM_PG_IF": ("F.Cu", .22, [
        [(46,56.5),(53.2,56.5),(53.2,61.5)]]),
}
LABELS = [
    ("U1 Intel Core Ultra 9 386H","CPU reservation: no footprint or fanout"),
    ("U2 192-Gbit x32 ODP reserve","MEM-A reservation"),
    ("U3 192-Gbit x32 ODP reserve","MEM-B reservation"),
    ("U7 192-Gbit x32 ODP reserve","MEM-C reservation"),
    ("U8 192-Gbit x32 ODP reserve","MEM-D reservation"),
]

def generate(base, make_fault=False):
    zones=[]
    for old,new in LABELS:
        # Require the existing CAD boundary, rather than recreating guessed locations.
        match=re.search(r'\(gr_rect \(start ([\d.]+) ([\d.]+)\) \(end ([\d.]+) ([\d.]+)\)[^\n]*\n\(gr_text "'+re.escape(old)+'"',base)
        if not match:
            raise ValueError(old)
        x1,y1,x2,y2=map(float,match.groups())
        poly=" ".join(f"(xy {x} {y})" for x,y in [(x1,y1),(x2,y1),(x2,y2),(x1,y2)])
        for layer in ("F.Cu","B.Cu"):
            zones.append(f'(zone (net 0) (net_name "") (layer "{layer}") (hatch edge 0.5) '
                         f'(connect_pads (clearance 0)) (min_thickness 0.15) '
                         f'(keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed) '
                         f'(copperpour not_allowed) (footprints allowed)) (fill (thermal_gap 0.3) (thermal_bridge_width 0.3)) (polygon (pts {poly})))')
        base=base.replace(old,new)
    base=base.replace("MECHANICAL PLACEMENT ONLY - NO COPPER OR PADS","ROUTED HANDOFF STUDY - NO CPU OR MEMORY PADS")
    lines=[base.rstrip()[:-1]]
    for i,key in enumerate(PATHS,1):
        lines.append(f'(net {i} "{key}")')
    lines+=zones
    for i,(key,(layer,w,paths)) in enumerate(PATHS.items(),1):
        terminals=[paths[0][0]]+[p[-1] for p in paths]
        for j,(x,y) in enumerate(terminals,1):
            surf=layer[0]
            size=2.9 if i<=2 else .75
            fab="F.Fab" if layer=="F.Cu" else "B.Fab"
            justify="" if surf=="F" else "(justify mirror)"
            lines.append(f'(footprint "EvalHandoff:Pad{size:.2f}" (layer "{layer}") (at {x} {y}) '
                         f'(property "Reference" "TP{i}{j}" (at 0 0 0) (layer "{fab}") (effects (font (size 0.5 0.5) (thickness 0.1)) {justify})) '
                         f'(property "Value" "{key}" (at 0 0 0) (layer "{fab}") (hide yes) (effects (font (size 0.5 0.5) (thickness 0.1)) {justify})) '
                         f'(attr smd exclude_from_bom exclude_from_pos_files) '
                         f'(pad "1" smd circle (at 0 0) (size {size} {size}) (layers "{layer}" "{surf}.Mask") (net {i} "{key}")))')
        for p in paths:
            for (x1,y1),(x2,y2) in zip(p,p[1:]):
                lines.append(f'(segment (start {x1} {y1}) (end {x2} {y2}) (width {w}) (layer "{layer}") (net {i}))')
    if make_fault:
        lines.append('(segment (start 60 90) (end 62 90) (width 0.22) (layer "F.Cu") (net 3))')
    lines.append(")")
    # Enable the back fabrication layer used by the bottom evaluation pads.
    return "\n".join(lines).replace('(45 "Margin" user)', '(36 "Dwgs.User" user)').replace('(layer "Margin")', '(layer "Dwgs.User")').replace('(49 "F.Fab" user)', '(48 "B.Fab" user) (49 "F.Fab" user)')+"\n"

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mechanical", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--negative-control", action="store_true")
    a=p.parse_args()
    a.output.write_text(generate(a.mechanical.read_text(), a.negative_control))
