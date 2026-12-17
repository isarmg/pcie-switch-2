"""Allocate both 1 mm vertical gains from the 2 mm enclosure to the PCB region."""
import argparse
from pathlib import Path
from itertools import combinations
import json

import cadquery as cq
from battery_cradle_contour import carrier_parts
from battery_host_check import LABELS, audit, read
from flat_housing import WALL, check_shell, overlap
from full_contour import HEIGHT, export
from ssd_cover import write_assembly

TOL=1e-4
CARRIER_INSET=2.4
STORAGE=tuple(range(4,22))
BATTERY=tuple(range(22,44))
MOVES={3:-1, **{i:1 for i in STORAGE}, **{i:-1 for i in BATTERY}}
PLUG_PAIRS={(i,i+6) for i in range(10,16)}


def bounds_collision(a,b):
    return all(min(getattr(a,d+'max'),getattr(b,d+'max')) -
               max(getattr(a,d+'min'),getattr(b,d+'min')) > TOL for d in 'xyz')


def certify(parts, flipped=False):
    assert len(parts)==52
    b=[s.BoundingBox() for s in parts]
    battery_audit=audit(parts,122.2)
    assert not battery_audit['positive_overlap_mm3'],battery_audit
    exact=0
    for i,j in combinations(range(52),2):
        if not (i in MOVES or j in MOVES or i in (0,1)): continue
        if not bounds_collision(b[i],b[j]): continue
        vol=parts[i].intersect(parts[j],tol=1e-7).Volume()
        exact+=1
        if (i,j) in PLUG_PAIRS:
            assert abs(vol-105.1252375)<.002,(i,j,vol)
        else:
            assert vol<TOL,(i,j,vol)
    above=(b[4].zmin-b[2].zmax) if not flipped else (b[2].zmin-b[4].zmax)
    below=(b[2].zmin-b[3].zmax) if not flipped else (b[3].zmin-b[2].zmax)
    assert abs(above-5.8)<TOL and abs(below-1.1)<TOL
    lid_z=b[1].zmin if not flipped else b[1].zmax
    fill_z=b[8].zmax if not flipped else b[8].zmin
    assert abs(lid_z-fill_z)<TOL
    d=.01 if not flipped else -.01
    areas=[parts[i].translate((0,0,d)).intersect(parts[1],tol=1e-7).Volume()/abs(d) for i in (8,9)]
    assert min(areas)>100
    return dict(above_board_mm=round(above,3),below_board_to_copper_mm=round(below,3),
                copper_cover_nominal_contact_mm2=[round(a,2) for a in areas],
                exact_geometry_pair_checks=exact,battery=battery_audit)


def run(source,out):
    parts=read(source)
    assert len(parts)==52
    check_shell(parts[0],parts[1])
    # The full-length arcs, BMS and vent geometry are regenerated against the
    # new inner contour. Their axes and placement relative to the cells stay fixed.
    lo,hi,cells,boards,components,bms=carrier_parts(CARRIER_INSET,WALL)
    parts[22:24]=[lo,hi]
    parts=[s.translate((0,0,MOVES[i])) if i in MOVES else s for i,s in enumerate(parts)]
    # Validate before export and after reopening both orientations.
    certify(parts)
    out.mkdir(parents=True,exist_ok=True)
    up,down=(out/f'storage-mini-{orientation}.stp' for orientation in ('upright','ssd-down'))
    write_assembly(parts,up,LABELS)
    write_assembly([s.rotate((0,0,0),(0,1,0),180).translate((0,0,HEIGHT)) for s in parts],down,LABELS)
    export(cq.Compound.makeCompound(parts[22:24]),out/'storage-mini-battery-holder.stp')
    export(cq.Compound.makeCompound([parts[0],*parts[22:44]]),out/'storage-mini-battery-holder-fit.stp')
    write_report(out,up,down)


def write_report(out,up,down):
    reread=read(up)
    assert abs(reread[2].BoundingBox().zmin-25.2)<TOL and abs(reread[2].BoundingBox().zmax-26.8)<TOL
    report={'storage_z_change_mm':1,'battery_z_change_mm':-1,'rear_usb_c_changed':False,
            'pcb_datum_z_mm':[25.2,26.8],'carrier_radial_shell_clearance_mm':.4,
            'bottom_cell_keepout_z_mm':[4,23],'arc_length_mm':60.2,
            'upright':certify(reread),'ssd_down':certify(read(down),flipped=True),
            'pcb_top_clearance_gains_mm':1,'pcb_bottom_clearance_gains_mm':1,
            'below_board_clearance_includes_original_0.1_mm_insulation_reserve':True,
            'cpu_to_vapor_chamber_thermal_bridge_not_updated':True}
    (out/'motherboard-headroom-check.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    run(a.source,a.out)
