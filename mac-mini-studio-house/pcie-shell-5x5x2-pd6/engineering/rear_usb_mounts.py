"""Serviceable rear USB-C holder envelopes: mechanical screws, separate plug-in tails."""
import argparse,json
from pathlib import Path
from itertools import combinations
import cadquery as cq
from copper_core import block,EPS
from full_contour import WALL, Z, export, prism
from host_placement import BOARD_TOP
from rear_usbc import build,PORTS,PORT_Z,PORT_PITCH

HOLE_Y=54.1
HOLE_X_OFFSET=5.1
BORE=2.25
SUPPORT_MIN_Z=15.4

def cylinder(x,y,z,d,h):
    return cq.Solid.makeCylinder(d/2,h,cq.Vector(x,y,z))

def mounting(out):
    raise SystemExit("Archived fixture: reproduce the bolted ports from commit 01cd863, not this 386H tree.")

def _legacy_mounting(out):
    build(out)
    src=out/'pd6-with-386H-and-rear-usbc.step'
    obj=cq.importers.importStep(str(src)).val().Solids()
    board=[a for a in obj if abs(a.BoundingBox().zmin-Z)<1e-5 and abs(a.BoundingBox().zmax-BOARD_TOP)<1e-5]
    assert len(board)==1
    orig=board[0]; base=[a for a in obj if a is not orig]
    allowed=prism(WALL+1,Z,23)
    holders={}; bolts={}; seats={}; drill=[]
    for key,(x,role) in PORTS.items():
        # Passive two-ear saddle: flat bridge plus side supports. No powered daughterboard.
        foot=block((x-7.45,52.1,x+7.45,57.05),BOARD_TOP,PORT_Z-4.56)
        cheeks=[block((x+a,54.75,x+b,57.05),PORT_Z-4.62,PORT_Z+.35)
                for a,b in [(-3.15,-1.67),(1.67,3.15)]]
        holder=foot.fuse(*cheeks,tol=1e-7)
        for ix,dx in enumerate((-HOLE_X_OFFSET,HOLE_X_OFFSET),1):
            h=x+dx; k=key+'-'+str(ix)
            bore=cylinder(h,HOLE_Y,SUPPORT_MIN_Z-.2,BORE,8)
            assert cylinder(h,HOLE_Y,BOARD_TOP-.05,4,.1).cut(allowed,tol=1e-7).Volume()<EPS
            drill.append(bore)
            holder=holder.cut(bore,tol=1e-7)
            head=cylinder(h,HOLE_Y,PORT_Z-4.56,3.8,.9)
            stem=cylinder(h,HOLE_Y,SUPPORT_MIN_Z+.1,2.,PORT_Z-4.5-(SUPPORT_MIN_Z+.1))
            bolts[k]=stem.fuse(head,tol=1e-7)
            seat=cylinder(h,HOLE_Y,SUPPORT_MIN_Z,4.2,Z-SUPPORT_MIN_Z)
            seats[k]=seat.cut(cylinder(h,HOLE_Y,SUPPORT_MIN_Z-.1,2.05,Z-SUPPORT_MIN_Z+.2),tol=1e-7)
        assert len(holder.Solids())==1 and holder.isValid()
        holders[key]=holder
    pcb=orig.cut(*drill,tol=1e-7)
    assert len(pcb.Solids())==1 and pcb.isValid()
    for (key,part) in (holders|bolts|seats).items():
        for other in [pcb,*base]:
            assert part.intersect(other,tol=1e-7).Volume()<EPS,(key,'collision with current assembly')
    for (ka,a),(kb,b) in combinations((holders|{k+'-s':v for k,v in bolts.items()}|{k+'-b':v for k,v in seats.items()}).items(),2):
        assert a.intersect(b,tol=1e-7).Volume()<EPS,(ka,kb)
    result=export(cq.Compound.makeCompound([pcb,*base,*holders.values(),*bolts.values(),*seats.values()]),out/'pd6-265H-rear-usbc-bolted.step')
    assert len(result.Solids())==len(obj)+len(holders)+len(bolts)+len(seats)
    p=out/'PD6-host-mechanical.kicad_pcb'
    raw=p.read_text()
    mod=[]
    for key,(x,role) in PORTS.items():
        for dx in (-HOLE_X_OFFSET,HOLE_X_OFFSET):
            mod.append(f'(footprint "PD6:USB_M2_mechanical" (layer "F.Cu") (at {x+dx+90:.4f} {85-HOLE_Y:.4f}) '
                       f'(attr board_only exclude_from_pos_files exclude_from_bom) (pad "" np_thru_hole circle '
                       f'(at 0 0) (size {BORE} {BORE}) (drill {BORE}) (layers "*.Cu" "*.Mask")))')
    isolated=raw.rstrip()
    assert isolated[-1]==')'
    (out/'PD6-host-mechanical-with-usbc-fasteners.kicad_pcb').write_text(isolated[:-1]+'\n'+'\n'.join(mod)+'\n)\n')
    (out/'rear-usbc-bolted-check.json').write_text(json.dumps({
        'status':'mechanical placement only; actual cable/strain relief, mounting receiver, EPR and TB4 not qualified',
        'connector_mechanical_holders':2,'nominal_M2_screw_envelopes':4,'pcb_unplated_holes':4,
        'PCB_mechanical_bore_mm':BORE,'per_port_screw_centers_separation_mm':2*HOLE_X_OFFSET,
        'port_center_spacing_mm':PORT_PITCH,'port_center_Z_mm':PORT_Z,
        'connector_electrical_connection':'separate plug-in tails, no direct receptacle-to-PCB solder joints; harness not supplied',
        'machining_and_load_validation':'not done','assembled_solids_after_STEP_readback':len(result.Solids())
    },indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    mounting(p.parse_args().out)
