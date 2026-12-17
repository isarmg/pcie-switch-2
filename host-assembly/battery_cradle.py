#!/usr/bin/env python3
"""Storage Mini screwless 8-cell cradle. CAD fixture proposal, not a qualified pack."""
from pathlib import Path
import argparse,json
import cadquery as cq
from full_contour import prism
from pd6_dock_mount import PACK,CELL_D,CELL_L,CORNER_RECTS,z_stack,cylinder
from copper_core import block

EPS=1e-4
CLR=.20
AXIAL=.34
PORT_R=8.45
ZL,ZH=z_stack()["battery"]
MID=(ZL+ZH)/2.
R=CELL_D/2
V=cq.Vector
XEND=36.0

def cyl(x,y,o,r,length):
    return cq.Solid.makeCylinder(r,length,
        V(x-length/2,y,MID) if o=="X" else V(x,y-length/2,MID),
        V(1,0,0) if o=="X" else V(0,1,0))

def union(parts):
    a,*rest=parts
    return a.fuse(*rest,tol=1e-6).clean()

def grid_rects():
    rect=[(-XEND,-59.2,-33.05,59.2),(33.05,-59.2,XEND,59.2)]
    for y in (-58.65,-39.2,-19.6,0,19.6,39.2,58.65):
        w=.55 if abs(y)>58 else 1.22
        rect.append((-34.8,y-w,34.8,y+w))
    for x in (-46,46):
        for y in (-34.25,34.25):
            rect.append((x-10.9,y-1.20,x+10.9,y+1.20))
        rect.extend((a-1.25,-34.5,a+1.25,34.5) for a in (x-10.25,x+10.25))
        for y in (-15.5,15.5):
            rect.append(((34.6 if x>0 else -39.8),y-2.0,(39.8 if x>0 else -34.6),y+2.0))
    return rect

def key_geometry(sign,y):
    # Insert toward cell-free end from ±X before lowering the pack into the shell.
    # Broad metal-free flanges capture both halves. Do not use adhesive as the latch.
    xi,xo=33.60,35.68
    def rect(a,b,half):
        return (a,y-half,b,y+half) if sign>0 else (-b,y-half,-a,y+half)
    key=union([block(rect(xi,xo,1.42),12.60,13.55),
               block(rect(xi,xo,.58),13.50,15.50),
               block(rect(xi,xo,1.42),15.45,16.40)])
    groove=union([block(rect(xi-.26,XEND+.10,1.62),12.44,13.75),
                  block(rect(xi-.26,XEND+.10,.79),13.70,15.30),
                  block(rect(xi-.26,XEND+.10,1.62),15.25,16.56)])
    return key,groove

def build(out):
    out.mkdir(parents=True,exist_ok=True)
    outer=prism(4,ZL,ZH)
    # Seat material may touch dedicated bay hard-stops, not the copper plate or PCB.
    grid=union([block(rect, ZL+.20, ZH-.20) for rect in grid_rects()])
    clearances=[cyl(x,y,o,R+CLR,CELL_L+2*AXIAL) for _,x,y,o in PACK]
    openings=[cyl(x,y,o,PORT_R,CELL_L+16) for _,x,y,o in PACK]
    cage=grid.cut(*clearances,*openings,tol=1e-7)
    # The nominal transition in X/Y is only inside this CAD seating envelope.
    cage=cage.intersect(outer,tol=1e-7)
    keypairs=[key_geometry(s,y) for s in (-1,1) for y in (-39.2,39.2)]
    cage=cage.cut(*(g for _,g in keypairs),tol=1e-7).clean()
    lo=cage.intersect(block((-100,-100,100,100),ZL-1,MID)).clean()
    hi=cage.intersect(block((-100,-100,100,100),MID,ZH+1)).clean()
    keys=[k for k,_ in keypairs]
    cells=[cylinder(x,y,o,MID) for _,x,y,o in PACK]
    bms=[block(rect,ZL,ZL+8) for rect in CORNER_RECTS]
    assert all(s.isValid() and len(s.Solids())==1 for s in [lo,hi,*keys])
    assert lo.intersect(hi).Volume()<EPS
    for i,s in enumerate([lo,hi,*keys]):
        assert s.cut(outer).Volume()<EPS,(i,"outside bay")
        assert all(s.intersect(ob,tol=1e-7).Volume()<EPS for ob in [*cells,*bms]),(i,"interference")
        assert s.BoundingBox().zmin>=ZL and s.BoundingBox().zmax<=ZH,(i,"height")
    for i,key in enumerate(keys):
        direction=-1 if key.Center().x<0 else 1
        for dx in (.3,.8,1.3,1.8,2.3,2.8):
            sliding=key.translate(V(direction*dx,0,0))
            assert all(sliding.intersect(ob,tol=1e-7).Volume()<EPS for ob in (lo,hi,*cells)),(i,dx,"key insertion")
        for first,second in [(key,lo),(key,hi)]:
            assert first.intersect(second,tol=1e-7).Volume()<EPS,(i,"key")
        # Locking rail carries load over a flange rather than through PCB.
        for dz in (-1.25,1.25):
            moved=key.translate(V(0,0,dz))
            target=lo if dz<0 else hi
            assert moved.intersect(target,tol=1e-7).Volume()>EPS,(i,"key not engaged")
    retention={}
    for (name,x,y,o),cell,opening in zip(PACK,cells,openings):
        assert cage.intersect(opening,tol=1e-7).Volume()<EPS,(name,"central end path")
        # Nominal interference on relative movement; no force/drop rating implied.
        hits=[]
        for axis in (V(1,0,0),V(0,1,0),V(0,0,1)):
            for d in (-.90,.90):
                v=cell.translate(axis.multiply(d)).intersect(cage,tol=1e-7).Volume()
                assert v>.02,(name,d,axis.toTuple(),v)
                hits.append(round(v,5))
        retention[name]=hits
    assembly=cq.Compound.makeCompound([lo,hi,*keys])
    for name,s,solids in (("battery-cradle-lower.step",lo,1),("battery-cradle-upper.step",hi,1),
                           ("battery-slide-key.step",keys[-1],1),("battery-cradle-assembly.step",assembly,6),
                           ("battery-cradle-fit-preview.step",cq.Compound.makeCompound([lo,hi,*keys,*cells,*bms]),18)):
        path=out/name
        cq.exporters.export(s,str(path))
        back=cq.importers.importStep(str(path)).val()
        assert len(back.Solids())==solids,(name,len(back.Solids()))
        assert abs(back.Volume()-s.Volume())<.02,name
    bb=assembly.BoundingBox()
    result={"parts":{"lower":len(lo.Solids()),"upper":len(hi.Solids()),"slide_keys":4},
            "battery_bay_z_mm":[ZL,ZH],"fixture_z_mm":[round(bb.zmin,4),round(bb.zmax,4)],
            "fixture_envelope_xyz_mm":[round(v,4) for v in (bb.xlen,bb.ylen,bb.zlen)],
            "cell_count":len(cells),"corner_bms_keepouts":len(bms),"screw_holes":0,"slide_key_insertion_probes":24,"slide_key_flange_probes":8,
            "nominal_radial_clearance_mm":CLR,"nominal_axial_clearance_per_end_mm":AXIAL,
            "open_end_center_diameter_mm":2*PORT_R,"movement_probe_mm":.90,
            "collision_volume_mm3_per_direction":retention,
            "tested":"nominal solid envelopes and STEP reopen; shell grip, latch material, venting and shock not qualified"}
    (out/"battery-cradle-check.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result,indent=2,sort_keys=True))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True); build(p.parse_args().out)

