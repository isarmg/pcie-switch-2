"""Verify six proposed flat-cable corridors; no supplier harness or connector model."""
import argparse
import json
from pathlib import Path
import cadquery as cq
from battery_host_check import read
from full_contour import export

TOL=1e-4

def box(side,a,b,c,d,e,f):
    x0,x1=sorted((a*side,b*side))
    return cq.Solid.makeBox(x1-x0,d-c,f-e,cq.Vector(x0,c,e))

def volume(a,b):
    x,y=a.BoundingBox(),b.BoundingBox()
    if any(min(getattr(x,d+'max'),getattr(y,d+'max'))-max(getattr(x,d+'min'),getattr(y,d+'min'))<=TOL for d in 'xyz'):
        return 0
    return a.intersect(b,tol=1e-7).Volume()

def verify(source,out):
    parts=read(source)
    assert len(parts)==50
    corridors=[]; land=[]; dock=[]
    for n,(side,z) in enumerate(((-1,45.6),(1,37.6))):
        for i,cy in enumerate((-32.3,0,32.3)):
            y0,y1=cy-3.5,cy+3.5
            seg=[box(side,60.32,61.12,y0,y1,26.8,z+.4),
                 box(side,59.23,61.12,y0,y1,z-.4,z+.4),
                 box(side,55.85,61.12,y0,y1,26.8,27.6)]
            route=seg[0].fuse(*seg[1:],tol=1e-7).clean()
            assert route.isValid() and len(route.Solids())==1
            for j,p in enumerate(parts):
                assert volume(route,p)<TOL,(n,i,j)
            for old in corridors:
                assert volume(route,old)<TOL
            landing=volume(route.translate((0,0,-.01)),parts[2])
            receptacle=volume(route.translate((-side*.01,0,0)),parts[14+3*n+i])
            assert landing>.1 and receptacle>.02,(n,i,landing,receptacle)
            land.append(round(landing,5));dock.append(round(receptacle,5))
            corridors.append(route)
    out.mkdir(parents=True,exist_ok=True)
    assert len(export(cq.Compound.makeCompound(corridors),out/'e1s-flat-cable-clearance-study.stp').Solids())==6
    report={'classification':'spatial reserves only; not connected or approved for manufacture',
            'nominal_vertical_corridor_cross_section_mm':[.8,7],
            'existing_assembly_solids_checked_per_route':len(parts),'route_count':6,
            'landing_nudge_overlap_mm3':land,'connector_nudge_overlap_mm3':dock,
            'rounded_bend_and_strain_relief_validated':False,'high_speed_and_electrical_validated':False}
    (out/'e1s-cable-reserve-check.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    verify(a.source,a.out)
