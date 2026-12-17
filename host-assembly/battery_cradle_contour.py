#!/usr/bin/env python3
"""Full G4 envelope and positive housing latches for the eight-cell cradle."""
import argparse, json
from pathlib import Path
import cadquery as cq
from battery_cradle import CLR, AXIAL, PORT_R, V, PACK, CELL_L, R, ZL, ZH, MID, EPS, cyl, grid_rects, union
from pd6_dock_mount import cylinder, CORNER_RECTS
from copper_core import block
from full_contour import prism

WALL=3.0
OUTER=3.40
INNER=5.60
BASE=ZL+.20
TOP=ZH-.20

def xy(side, face, x0, x1, y0, y1):
    return ((x0 if side>0 else -x1),(y0 if face>0 else -y1),
            (x1 if side>0 else -x0),(y1 if face>0 else -y0))

def box(side,face,x0,x1,y0,y1,z0,z1):
    return block(xy(side,face,x0,x1,y0,y1),z0,z1)

def lead_ramp(side,face,z):
    y0,y1=(28.2,30.6) if face>0 else (-30.6,-28.2)
    # Bottom lead-in ramp; flat shoulder on top opposes extraction.
    pts=[V(side*x,y0,z+v) for x,v in ((59.86,2.10),(60.48,2.10),(61.15,3.15),(61.15,4.42),(59.86,4.42))]
    return cq.Solid.extrudeLinear(cq.Wire.makePolygon(pts,close=True),[],V(0,y1-y0,0))

def shell_locks(z):
    locks=[]
    for side in (-1,1):
        for face in (-1,1):
            flex=box(side,face,58.58,60.00,11.8,30.7,z+1.65,z+5.55)
            relief=box(side,face,57.64,60.30,13.85,31.65,z-.02,z+6.22)
            hook=lead_ramp(side,face,z)
            slot=box(side,face,60.40,61.35,27.90,30.90,z+1.82,z+4.70)
            locks.append((flex,relief,hook,slot,V(side,0,0)))
    return locks

def section(lo,hi,clip_lo,cell_gaps,end_port,mods):
    ring=prism(OUTER,lo,hi).cut(prism(INNER,lo,hi))
    cross=[block(rect,lo,hi) for rect in grid_rects()]
    # Link the base grid to the external-contour ring without touching BMS.
    for y in (-26.,26.):
        for side in (-1,1):
            cross.append(box(side,1,54.8,59.2,y-1.14,y+1.14,lo,hi))
    for side in (-1,1):
        # North/south straight segment bridges. Outside the tangent of B1/B8.
        cross.append(box(1,side,-2.0,2.0,57.8,59.65,lo,hi))
    inner=union([ring,*cross,*mods]).cut(*cell_gaps,*end_port,tol=1e-7)
    items=shell_locks(clip_lo)
    inner=inner.cut(*(i[1] for i in items),tol=1e-7)
    result=union([inner,*(i[0] for i in items),*(i[2] for i in items)])
    assert result.isValid() and len(result.Solids())==1,[(a.Volume(),a.Center().toTuple()) for a in result.Solids()]
    return result,ring,items

def save(shape,path,solids):
    cq.exporters.export(shape,str(path))
    back=cq.importers.importStep(str(path)).val()
    assert len(back.Solids())==solids,(path.name,len(back.Solids()),solids)
    assert abs(back.Volume()-shape.Volume())<.05,path.name

def build(out,bms=True):
    out.mkdir(parents=True,exist_ok=True)
    if bms:
        from battery_bms_corners import bms_parts,check_bms_parts
        lmods,umods,boards,components=bms_parts()
        bstats=check_bms_parts(lmods,umods,boards,components)
        from battery_bms_corners import check_bms_collar
        bstats["collar_check"]=check_bms_collar(lmods,umods)
    else: lmods,umods,boards,components,bstats=[],[],[],[],{}
    actual_cells=[cylinder(x,y,o,MID) for _,x,y,o in PACK]
    cell_gaps=[cyl(x,y,o,R+CLR,CELL_L+2*AXIAL) for _,x,y,o in PACK]
    end_port=[cyl(x,y,o,PORT_R,CELL_L+8) for _,x,y,o in PACK]
    lo,lower_ring,ll=section(BASE,MID,BASE,cell_gaps,end_port,lmods)
    hi,upper_ring,ul=section(MID,TOP,MID,cell_gaps,end_port,umods)
    rings=[lower_ring,upper_ring]; locks=ll+ul
    raw_wall=prism(0,ZL-.30,ZH).cut(prism(WALL,ZL,ZH),tol=1e-7)
    wall=raw_wall.cut(*(i[3] for i in locks),tol=1e-7)
    shell=wall
    assert len(shell.Solids())==1 and shell.isValid()
    assert lo.intersect(hi,tol=1e-7).Volume()<EPS
    for a in [lo,hi]:
        assert a.intersect(shell,tol=1e-7).Volume()<EPS,"collar seated"
        for b in [*actual_cells,*boards,*components,*end_port]:
            assert a.intersect(b,tol=1e-7).Volume()<EPS,"cage envelope"
    for collar,ls in ((lo,ll),(hi,ul)):
        for flex,relief,hook,slot,normal in ls:
            extended=hook.intersect(raw_wall,tol=1e-7).Volume()
            assert extended>EPS,("not positive radial engagement",extended)
            assert hook.intersect(wall,tol=1e-7).Volume()<EPS
            assert hook.translate(V(0,0,.50)).intersect(wall,tol=1e-7).Volume()>EPS
            assert hook.translate(normal.multiply(-.75)).intersect(raw_wall,tol=1e-7).Volume()<EPS,("insertion clearance",hook.Center().toTuple())
        # Shell contour positively limits motion in all horizontal directions.
        for v in (V(-.70,0,0),V(.70,0,0),V(0,-.70,0),V(0,.70,0)):
            assert collar.translate(v).intersect(wall,tol=1e-7).Volume()>EPS
    assert lo.translate(V(0,0,-.30)).intersect(shell,tol=1e-7).Volume()>EPS
    for cell in actual_cells:
        asm=cq.Compound.makeCompound([lo,hi])
        for v in (V(-.9,0,0),V(.9,0,0),V(0,-.9,0),V(0,.9,0),V(0,0,-.9),V(0,0,.9)):
            assert cell.translate(v).intersect(asm,tol=1e-7).Volume()>.02,"cell no movement stop"
    fit=cq.Compound.makeCompound([shell,lo,hi,*actual_cells,*boards,*components])
    collar=cq.Compound.makeCompound([lo,hi])
    save(collar,out/"battery-contour-cradle.step",2)
    save(fit,out/"battery-contour-fit-assembly.step",len(fit.Solids()))
    save(shell,out/"battery-contour-shell-interface.step",1)
    bound=collar.BoundingBox()
    q={"nominal_wall_mm":WALL,"main_contour_radial_clearance_mm":round(OUTER-WALL,2),
        "collar_width_mm":round(INNER-OUTER,2),"collar_bounding_height_mm":round(bound.zlen,3),
        "outer_contour_max_span_excluding_hooks_mm":round(lower_ring.BoundingBox().xlen,3),
        "battery_bay_height_mm":ZH-ZL,"screw_holes":0,"positive_shell_latches":len(locks),
        "nominal_groove_depth_mm":.85,"minimum_mid_straight_residual_wall_mm":2.15,
        "positive_latch_release_geometry_travel_mm":.75,
        "upward_lock_probes":8,"housing_xy_probes":8,"cell_direction_probes":48,
        "bms":bstats,
        "tests_scope":"rigid geometric interference and STEP roundtrip; no spring fatigue, drop, powered or production rating"}
    (out/"battery-contour-check.json").write_text(json.dumps(q,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(q,ensure_ascii=False,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--without-bms-debug",action="store_true")
    a=p.parse_args();build(a.out,not a.without_bms_debug)

