"""Upper E1.S daughterboard and flex space study, not a routed PCB or released cable."""
import argparse
import json
from pathlib import Path
import cadquery as cq
from battery_host_check import read
from e1s_cable_reserve import volume
from full_contour import export

TOL=1e-5
ROWS=(-32.3,0.,32.3)
BOARD=(-60.03,-59.23,-45.5,45.5,42.65,48.7)


def box(x0,x1,y0,y1,z0,z1):
    return cq.Solid.makeBox(x1-x0,y1-y0,z1-z0,cq.Vector(x0,y0,z0))


def study(source,out):
    parts=read(source)
    assert len(parts)==50
    board=box(*BOARD)
    assert all(volume(board,p)<TOL for p in parts)
    routes=[]
    board_landing=[]
    main_landing=[]
    for i,cy in enumerate(ROWS):
        y0,y1=cy-3.5,cy+3.5
        r=box(-61.12,-60.32,y0,y1,26.8,46)
        r=r.fuse(box(-61.12,-60.03,y0,y1,45.2,46),
                 box(-61.12,-55.85,y0,y1,26.8,27.6),tol=1e-7).clean()
        assert r.isValid() and len(r.Solids())==1
        assert all(volume(r,p)<TOL for p in [*parts,board,*routes]),i
        u=volume(r.translate((.01,0,0)),board)
        v=volume(r.translate((0,0,-.01)),parts[2])
        assert u>.02 and v>.1,(u,v)
        routes.append(r.Solids()[0])
        board_landing.append(round(u,4));main_landing.append(round(v,4))
    out.mkdir(parents=True,exist_ok=True)
    export(board,out/'upper-three-receptacle-board-space.stp')
    assert len(export(cq.Compound.makeCompound([board,*routes]),out/'upper-board-and-flex-space.stp').Solids())==4
    report=dict(upper_board_mechanical_dimensions_mm=[91.,6.05,.8],physical_topology='one upper daughterboard, three receptacle positions and three lanes to mainboard only',
                envelope_fits_existing_host_parts=len(parts),routes=3,nominal_route_width_and_thickness_mm=[7,.8],
                upper_board_landing_nudge_mm3=board_landing,mainboard_landing_nudge_mm3=main_landing,
                lower_daughterboard=False,actual_upper_connector_mounting_and_mating_verified=False,
                flex_bend_electrical_not_qualified=True)
    (out/'upper-board-flex-space.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    study(a.source,a.out)
