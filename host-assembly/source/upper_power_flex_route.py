"""Mechanical envelopes for independent 12 V upper E1.S flexes; not PCB routing."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import cadquery as cq

from step_io import read
from upper_btb_c_loop import MAIN_FACE, UPPER_FACE, LOWER_U, UPPER_Z, STACK, BTB_LENGTH, make_loop
from upper_daughterboard_space import BOARD, ROWS, box
from lower_current_assembly_gate import SOURCE_SHA256

THICK=.16
WIDTH=4.5
LAND=4.92
SIDE_RUN=60.96
RAD=1.65
PSTACK=.70
UPPER_POWER_Z=45.10
STIFF=.32  # compact geometric scenario, .30 backing + .02 adhesive, not a supplier minimum
NEAR=.10
EPS=1e-6

def flex(y, width=WIDTH, thickness=THICK):
    t=thickness/2
    topu=UPPER_FACE+PSTACK+t
    lowz=MAIN_FACE+PSTACK+t
    ux=SIDE_RUN-RAD
    cz=lowz+RAD
    def v(u,z):return cq.Vector(-u,y-width/2,z)
    def line(a,b):return cq.Edge.makeLine(v(*a),v(*b))
    def curve(u,w,rev=False):
        points=[(u,43.8),(u,43.0),(w,42.25),(w,41.45)]
        return cq.Edge.makeBezier([v(*a) for a in (points[::-1] if rev else points)])
    def arc(rr,start,stop):
        return cq.Edge.makeThreePointArc(*[v(ux+rr*math.cos(a),cz+rr*math.sin(a)) for a in (start,(start+stop)/2,stop)])
    r1,r2=RAD+t,RAD-t
    side1,side2=SIDE_RUN+t,SIDE_RUN-t
    top1,top2=topu+t,topu-t
    z1,z2=cz-r1,cz-r2
    endu=LOWER_U-1.30
    edges=[line((top1,46.40),(top1,43.8)),curve(top1,side1),
           line((side1,41.45),(side1,cz)),arc(r1,0,-math.pi/2),
           line((ux,z1),(endu,z1)),line((endu,z1),(endu,z2)),
           line((endu,z2),(ux,z2)),arc(r2,-math.pi/2,0),
           line((side2,cz),(side2,41.45)),curve(top2,side2,True),
           line((top2,43.8),(top2,46.40)),line((top2,46.40),(top1,46.40))]
    wire=cq.Wire.assembleEdges(edges)
    primary=cq.Solid.extrudeLinear(wire,[],cq.Vector(0,width,0))
    z=UPPER_POWER_Z
    l=max(width,LAND)/2
    top=box(-top1,-top2,y-l,y+l,z-1.30,z+1.30)
    low=box(-LOWER_U-1.30,-LOWER_U+1.30,y-l,y+l,z1,z2)
    out=primary.fuse(top,low,tol=1e-7).clean()
    assert out.isValid() and len(out.Solids())==1
    return out.Solids()[0]

def signal():
    return {f'signal{k}-{tag}':shape for k,cy in enumerate(ROWS,1)
            for tag,shape in (
               ('upper',box(-UPPER_FACE-STACK,-UPPER_FACE,cy-BTB_LENGTH/2,cy+BTB_LENGTH/2,UPPER_Z-1.1,UPPER_Z+1.1)),
               ('lower',box(-LOWER_U-1.1,-LOWER_U+1.1,cy-BTB_LENGTH/2,cy+BTB_LENGTH/2,MAIN_FACE,MAIN_FACE+STACK)),
               ('flex',make_loop(cy)))}

def power_ends(y):
    a,d,h=LAND/2,1.30,PSTACK
    return (box(-UPPER_FACE-h,-UPPER_FACE,y-a,y+a,UPPER_POWER_Z-d,UPPER_POWER_Z+d),
            box(-LOWER_U-d,-LOWER_U+d,y-a,y+a,MAIN_FACE,MAIN_FACE+h))

def stiffeners(y):
    a,d=LAND/2,1.30
    top=UPPER_FACE+PSTACK+THICK
    bottom=MAIN_FACE+PSTACK+THICK
    return (box(-top-STIFF,-top,y-a,y+a,UPPER_POWER_Z-d,UPPER_POWER_Z+d),
            box(-LOWER_U-d,-LOWER_U+d,y-a,y+a,bottom,bottom+STIFF))

def bbox_gap(a,b):
    a,b=a.BoundingBox(),b.BoundingBox()
    return math.sqrt(sum(max(0,getattr(a,k+'min')-getattr(b,k+'max'),getattr(b,k+'min')-getattr(a,k+'max'))**2 for k in 'xyz'))

def checks(s,obstacles):
    good=[]
    hits={}
    for label,p in sorted(obstacles.items(),key=lambda kv:bbox_gap(s,kv[1])):
        lower=bbox_gap(s,p)
        if good and lower>max(0,good[0][0])+1e-5:break
        d=s.distance(p)
        if d<=EPS:
            v=s.intersect(p).Volume()
            if v>EPS:hits[label]=round(v,6)
        if not good or d<good[0][0]: good=[(d,label)]
    d,label=good[0]
    return dict(minimum_mm=round(d,6),closest=label,positive_overlap_mm3=hits)

def run(path, candidate=None):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==SOURCE_SHA256
    parts=read(path)
    assert len(parts)==50
    board=box(*BOARD)
    fixed={f'host[{i}]':s for i,s in enumerate(parts)}|{'daughterboard':board}|signal()
    ys=[cy+(-7.5 if cy>0 else 7.5) for cy in ROWS]
    records=[]
    flexes={f'power{k}-flex':flex(y) for k,y in enumerate(ys,1)}
    ends={f'power{k}-{name}':e for k,y in enumerate(ys,1)
          for name,e in zip(('upper','lower'),power_ends(y))}
    backs={f'power{k}-{name}-back':b for k,y in enumerate(ys,1)
           for name,b in zip(('upper','lower'),stiffeners(y))}
    for k,y in enumerate(ys,1):
        label=f'power{k}'
        route=flexes[label+'-flex']
        up,low=power_ends(y)
        external=fixed | {n:s for n,s in (ends|flexes|backs).items() if not n.startswith(label+'-')}
        touch=[route.translate((.01,0,0)).intersect(up).Volume(),route.translate((0,0,-.01)).intersect(low).Volume()]
        assert all(t>.02 for t in touch),(label,touch)
        nominal=checks(route,external)
        upper_back, lower_back=stiffeners(y)
        assert all(route.intersect(q).Volume()<EPS for q in (up,low,upper_back,lower_back))
        assert all(q.intersect(other).Volume()<EPS for q in (upper_back,lower_back) for other in (up,low))
        backing=[checks(q,external) for q in (upper_back,lower_back)]
        assert not nominal['positive_overlap_mm3'] and all(not a['positive_overlap_mm3'] for a in backing)
        clear=min(nominal['minimum_mm'],*(a['minimum_mm'] for a in backing))
        # A rigid-body component position error of up to .10 mm on each axis
        # changes separation by at most sqrt(3)*.10 (Euclidean). Reserve
        # another .10 mm for opposing CAD envelopes, not a supplier tolerance.
        reserve=clear-math.sqrt(3)*NEAR-NEAR
        # Exact bounding press corridors, excluding the mated PCB and target
        # halves. Overlap here rejects straight in-situ approach at that reach.
        b=up.BoundingBox()
        u_corridor={}
        for reach in (.48,.68,.78,.88,1.00):
            corridor=box(b.xmin-reach,b.xmin,b.ymin,b.ymax,b.zmin,b.zmax)
            u_corridor[str(reach)]=checks(corridor,external)
        b=low.BoundingBox()
        low_corridor=box(b.xmin,b.xmax,b.ymin,b.ymax,b.zmax,b.zmax+2.)
        records.append(dict(lane=k,y=round(y,3),nominal=nominal,backing=backing,clearance_after_allowance_mm=round(reserve,6),
                            flex_to_end_contact_nudge_mm3=[round(t,6) for t in touch],
                            nominal_flex_to_shell_mm=round(route.distance(parts[0]),6),
                            nominal_flex_to_lid_mm=round(route.distance(parts[1]),6),
                            upper_approach_towards_positive_x=u_corridor,
                            lower_approach_towards_negative_z_2mm=checks(low_corridor,external)))
    if candidate:
        asm=cq.Assembly(name='Storage Mini power flex fit study')
        for name,q in {'upper daughterboard':board,**flexes,**ends,**backs}.items():
            asm.add(q,name=name)
        asm.export(str(candidate),exportType='STEP')
        opened=read(candidate)
        assert len(opened)==16 and all(s.isValid() for s in opened)
    return dict(stiffener_and_adhesive_mm=STIFF,stiffener_outline_mm=[LAND,2.6],source_sha256=SOURCE_SHA256,flex_outline_width_mm=WIDTH,flex_thickness_mm=THICK,
                bend_center_radius_mm=RAD,records=records,without_supplier_body_or_tooling_validation=True,
                qualified_production_assembly=False)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('step',type=Path)
    p.add_argument('--candidate-step',type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.step,a.candidate_step),indent=2,sort_keys=True))
