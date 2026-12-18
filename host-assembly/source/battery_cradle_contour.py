#!/usr/bin/env python3
"""G4-contour Storage Mini battery carrier; machined housing and joining hardware are out of scope."""
import argparse, json
from pathlib import Path
import cadquery as cq
from pd6_dock_mount import PACK,CELL_D,CELL_L,z_stack,cylinder
from copper_core import block
from full_contour import prism
from battery_bms_corners import bms_parts,check_bms_parts,check_bms_collar
from battery_saddles import build_saddles, upper_stops, angle_deg

EPS=1e-4
WALL,OUTER,INNER=3.0,3.40,5.60
RADIAL,AXIAL,PORT_R=.20,.34,8.45
ZL,ZH=z_stack()["battery"]
MID=(ZL+ZH)/2.
BASE,TOP=ZL+.20,ZH-.20
V=cq.Vector
END_OPEN=2.5
ARC_WIDTH=CELL_L-2*END_OPEN

def cell_slot(x,y,axis,length,width):
    a,b=(length/2,width/2) if axis=='X' else (width/2,length/2)
    return block((x-a,y-b,x+a,y+b),BASE-1,TOP+1)

def sleeve(x,y,axis,r,length):
    return cq.Solid.makeCylinder(r,length,
        V(x-length/2,y,MID) if axis=="X" else V(x,y-length/2,MID),
        V(1,0,0) if axis=="X" else V(0,1,0))

def union(parts):
    a,*rest=parts
    return a.fuse(*rest,tol=1e-6).clean()

def grid_rects():
    end=36.0
    rect=[(-end,-59.2,-33.05,59.2),(33.05,-59.2,end,59.2)]
    for y in (-58.65,-39.2,-19.6,0,19.6,39.2,58.65):
        w=.55 if abs(y)>58 else 1.22
        rect.append((-34.8,y-w,34.8,y+w))
    for x in (-46,46):
        for y in (-34.25,34.25):
            rect.append((x-10.9,y-1.2,x+10.9,y+1.2))
        rect.extend((a-1.25,-34.5,a+1.25,34.5) for a in (x-10.25,x+10.25))
        rect.extend((34.6,y-2,39.8,y+2) if x>0 else (-39.8,y-2,-34.6,y+2) for y in (-15.5,15.5))
    for y in (-26.,26.):
        rect.extend(((54.8,y-1.14,59.2,y+1.14),(-59.2,y-1.14,-54.8,y+1.14)))
    rect.extend(((-2.,57.8,2.,59.65),(-2.,-59.65,2.,-57.8)))
    return rect

def section(lo,hi,cell_gaps,end_port,mods,outside_inset=OUTER):
    envelope=prism(outside_inset,lo,hi)
    ring=envelope.cut(prism(INNER,lo,hi))
    rails=[block(rect,lo,hi).intersect(envelope,tol=1e-7) for rect in grid_rects()]
    cage=union([ring,*rails,*mods]).cut(*cell_gaps,*end_port,tol=1e-7).clean()
    assert len(cage.Solids())==1 and cage.isValid(), [(round(v.Volume(),3), round(v.Center().x,2),round(v.Center().y,2)) for v in cage.Solids()]
    return cage

def save(shape,path,solids):
    cq.exporters.export(shape,str(path),exportType="STEP")
    back=cq.importers.importStep(str(path)).val()
    assert back.isValid() and len(back.Solids())==solids,(path.name,len(back.Solids()),solids)
    assert abs(back.Volume()-shape.Volume())<.05,path.name

def carrier_parts(outside_inset=OUTER, housing_wall=WALL):
    """Parts in host coordinates, with no joining features."""
    lmods,umods,boards,components=bms_parts()
    bms=check_bms_parts(lmods,umods,boards,components)
    bms["collar_check"]=check_bms_collar(lmods,umods)
    cells=[cylinder(x,y,a,MID) for _,x,y,a in PACK]
    gaps=[cell_slot(x,y,a,CELL_L+2*AXIAL,CELL_D+2*RADIAL) for _,x,y,a in PACK]
    ports=[sleeve(x,y,a,PORT_R,CELL_L+8.0) for _,x,y,a in PACK]
    ll=section(BASE,MID,gaps,ports,lmods,outside_inset)
    uu=section(MID,TOP,gaps,ports,umods,outside_inset)
    pads,anchors=build_saddles(PACK,ll,prism(outside_inset,BASE,MID),MID,CELL_L,ports)
    stops=[s.cut(*ports,tol=1e-7).clean() for s in upper_stops(PACK,prism(outside_inset,MID,TOP),MID,TOP)]
    for stop in stops:
        assert uu.intersect(stop,tol=1e-7).Volume()>.05
    lo=union([ll,*pads])
    hi=union([uu,*stops])
    assert all(h.isValid() and len(h.Solids())==1 for h in (lo,hi))
    for pi,sc in enumerate(ports):
        assert all(p.intersect(sc,tol=1e-7).Volume()<EPS for p in (lo,hi)), (pi,[p.intersect(sc,tol=1e-7).Volume() for p in (lo,hi)],[p.intersect(sc,tol=1e-7).Volume() for p in (ll,uu)])
    bms["lower_saddle_sections"]=anchors
    # Original wall and original floor geometry shown only as a fit reference.
    shell=prism(0,housing_wall-.20,ZH).cut(prism(housing_wall,housing_wall,ZH),tol=1e-7)
    assert shell.isValid() and len(shell.Solids())==1
    assert lo.intersect(hi,tol=1e-7).Volume()<EPS
    envelope=prism(outside_inset,ZL,ZH)
    for part in (lo,hi):
        assert part.cut(envelope,tol=1e-7).Volume()<EPS,"nominal G4 clearance"
        assert all(part.intersect(ob,tol=1e-7).Volume()<EPS for ob in [shell,*cells,*boards,*components])
    # Negative swept travel checks measure internal restraint once the halves are attached by the owner.
    for axis in (V(1,0,0),V(0,1,0),V(0,0,1)):
        for se in (-.90,.90):
            for name,cell in zip((name for name,*_ in PACK),cells):
                moved=cell.translate(axis.multiply(se))
                assert any(moved.intersect(p,tol=1e-7).Volume()>.02 for p in (lo,hi)), (name,axis.toTuple(),se)
    # Retainer-to-board checks using the actual integrated shapes, not illustrations.
    for board in boards:
        for axis,sgn,part in [(V(1,0,0),1,lo),(V(1,0,0),-1,lo),(V(0,1,0),1,lo),
                              (V(0,1,0),-1,lo),(V(0,0,1),1,hi),(V(0,0,1),-1,lo)]:
            assert board.translate(axis.multiply(sgn*.35)).intersect(part,tol=1e-7).Volume()>.03
    return lo,hi,cells,boards,components,bms

def build(out):
    out.mkdir(parents=True,exist_ok=True)
    lo,hi,cells,boards,components,bms=carrier_parts()
    # Original wall and bottom are a fit reference only.
    shell=prism(0,3-.20,ZH).cut(prism(WALL,3,ZH),tol=1e-7)
    cage=cq.Compound.makeCompound([lo,hi])
    fit=cq.Compound.makeCompound([shell,lo,hi,*cells,*boards,*components])
    save(cage,out/"storage-mini-battery-holder.stp",2)
    save(fit,out/"storage-mini-battery-holder-fit.stp",len(fit.Solids()))
    q={"arc_pads_per_cell":2,"arc_pads_total":16,"arc_angle_each_deg":round(angle_deg(),4),"axial_contact_band_mm":ARC_WIDTH,"open_at_each_cell_end_mm":END_OPEN,"continuous_arc_witnesses":16,"separate_endpoint_union_checks":32,"upper_continuous_arcs_per_cell":0,"carrier_span_mm":round(cage.BoundingBox().xlen,3),"height_mm":round(cage.BoundingBox().zlen,3),
       "battery_bay_mm":ZH-ZL,"housing_wall_mm":WALL,"nominal_radial_shell_gap_mm":round(OUTER-WALL,2),
       "cell_direction_checks":48,"integrated_BMS_direction_checks":24,"BMS":bms,
       "screw_holes":0,"snap_hooks":0,"housing_cutouts_added":0,
       "scope":"precise geometric fit and internal stops; attachment between halves and to housing left for owner"}
    (out/"battery-contour-check.json").write_text(json.dumps(q,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(q,ensure_ascii=False,indent=2))

if __name__=="__main__":
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--out",type=Path,required=True)
    build(arg.parse_args().out)

