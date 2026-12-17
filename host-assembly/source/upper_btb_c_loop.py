"""C-shaped upper flex and phone-style press-mated BTB envelope, not a routed assembly."""
import argparse
import json
import math
from pathlib import Path
import cadquery as cq
from battery_host_check import read
from e1s_cable_reserve import volume
from upper_daughterboard_space import BOARD, ROWS, box

STACK=.60
BTB_WIDTH=2.2
BTB_LENGTH=8.65
FLEX_T=.15      # geometric scenario only, not a stack-up specification
FLEX_WIDTH=7.
LANDING_WIDTH=9.0
R=1.65          # bend centerline radius, not a supplier minimum
SHELL_RUN=61.0
UPPER_Z=45.45
LOWER_U=57.05
UPPER_FACE=60.03
MAIN_FACE=26.8
LAP=BTB_LENGTH/2

def make_loop(cy):
    t=FLEX_T/2
    y=cy-FLEX_WIDTH/2
    # x points outward in this local sketch (left side of assembled host).
    def v(u,z):return cq.Vector(-u,y,z)
    def edge(a,b):return cq.Edge.makeLine(v(*a),v(*b))
    def bend(rad,start,stop):
        points=[v(SHELL_RUN-R+rad*math.cos(q),MAIN_FACE+STACK+t+R+rad*math.sin(q)) for q in
                (start,(start+stop)/2,stop)]
        return cq.Edge.makeThreePointArc(*points)
    def s_curve(u0,u1,reverse=False):
        c=[(u0,44.35),(u0,43.5),(u1,42.65),(u1,41.8)]
        if reverse:c.reverse()
        return cq.Edge.makeBezier([v(*a) for a in c])
    upper=UPPER_FACE+STACK+t
    h0=MAIN_FACE+STACK+t+R
    xb=SHELL_RUN-R
    out=[] # connect exact boundaries; S-segment is an offset envelope approximation
    for side in (1,-1):
        r=R+side*t
        x1=upper+side*t
        x2=SHELL_RUN+side*t
        z1=h0-r
        if side==1:
            out.extend([edge((x1,46.55),(x1,44.35)),s_curve(x1,x2),
                        edge((x2,41.8),(x2,h0)),bend(r,0,-math.pi/2),
                        edge((xb,z1),(55.85,z1))])
            out.append(edge((55.85,z1),(55.85,h0-(R-t))))
        else:
            out.extend([edge((55.85,z1),(xb,z1)),bend(r,-math.pi/2,0),
                        edge((x2,h0),(x2,41.8)),s_curve(x1,x2,True),
                        edge((x1,44.35),(x1,46.55))])
            out.append(edge((x1,46.55),(upper+t,46.55)))
    wire=cq.Wire.assembleEdges(out)
    solid=cq.Solid.extrudeLinear(wire,[],cq.Vector(0,FLEX_WIDTH,0))
    y0,y1=cy-LANDING_WIDTH/2,cy+LANDING_WIDTH/2
    upper_landing=box(-UPPER_FACE-STACK-FLEX_T,-UPPER_FACE-STACK,y0,y1,44.35,46.55)
    lower_landing=box(-LOWER_U-1.11,-LOWER_U+1.11,y0,y1,MAIN_FACE+STACK,MAIN_FACE+STACK+FLEX_T)
    solid=solid.fuse(upper_landing,lower_landing,tol=1e-7).clean()
    assert solid.isValid() and len(solid.Solids())==1
    return solid.Solids()[0]


def run(source,out):
    parts=read(source)
    assert len(parts)==50 and abs(parts[2].BoundingBox().zmax-MAIN_FACE)<1e-4
    board=box(*BOARD)
    assert all(volume(board,p)<1e-4 for p in parts)
    groups=[]
    proof=[]
    for cy in ROWS:
        upper=box(-UPPER_FACE-STACK,-UPPER_FACE,cy-LAP,cy+LAP,UPPER_Z-1.1,UPPER_Z+1.1)
        lower=box(-LOWER_U-1.1,-LOWER_U+1.1,cy-LAP,cy+LAP,MAIN_FACE,MAIN_FACE+STACK)
        flex=make_loop(cy)
        assert all(volume(q,p)<1e-4 for q in (upper,lower,flex) for p in [*parts,board,*groups])
        assert volume(flex,upper)<1e-4 and volume(flex,lower)<1e-4 and volume(upper,lower)<1e-4
        a=volume(upper.translate((.01,0,0)),board)
        b=volume(lower.translate((0,0,-.01)),parts[2])
        c=volume(flex.translate((.01,0,0)),upper)
        d=volume(flex.translate((0,0,-.01)),lower)
        assert min(a,b,c,d)>.02,(cy,a,b,c,d)
        proof.append([round(a,4),round(b,4),round(c,4),round(d,4)])
        groups.extend([upper,lower,flex])
    out.mkdir(parents=True,exist_ok=True)
    asm=cq.Assembly(name='Upper daughterboard and C flex space study')
    asm.add(board,name='Upper daughterboard envelope')
    for i in range(3):
        g=cq.Assembly(name=f'Upper slot {i+1}')
        for name,s in zip(('Upper BTB mated envelope','Mainboard BTB mated envelope','C-shaped FPC reserve'),groups[3*i:3*i+3]):
            g.add(s,name=name)
        asm.add(g)
    p=out/'upper-c-flex-btb-space.stp'
    asm.export(str(p),exportType='STEP')
    assert len(read(p))==10
    j={'btb_form':'press-mated board-to-FPC, plug on FPC, receptacle on PCB',
       'dimensional_reference':'Hirose BK35 30 signal + 4 power, not qualified for PCIe',
       'btb_nominal_lwd_mm':[BTB_LENGTH,BTB_WIDTH,STACK],
       'flex_study_thickness_width_mm':[FLEX_T,FLEX_WIDTH],
       'flex_lower_arc_centerline_radius_mm':R,
       'fit_checked_against_solids':len(parts),'positive_interferences':0,
       'contact_nudge_upper_pcb_lower_pcb_upper_fpc_lower_fpc_mm3':proof,
       'production_stackup_pinout_retention_signal_integrity_validated':False,
       'lower_direct_solder_unchanged':True}
    (out/'upper-c-flex-btb-check.json').write_text(json.dumps(j,indent=2)+'\n')
    print(j)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();run(a.source,a.out)
