"""Mechanical pre-layout for fifteen shell-less 5.9 mm E1.S modules.

A no-kernel JSON screen is always available. --out also makes a STEP concept and
an SVG plan. Boxes are installation keepouts, not connector vendor CAD or PCB.
"""
import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
from xml.sax.saxutils import escape

from check_pcie_e1s_fit import G4, EXTEND, WIDTH, DEPTH, HEIGHT, WALL, half_depth_at

SLOTS = 15
PITCH = 8.0
THICKNESS = 5.90
ASSUMED_THICKNESS_TOL = .25     # custom spreader build allowance, not SNIA tolerance
BARE_LENGTH_MAX = 111.49 + .15 # SNIA C1
BARE_HEIGHT_MAX = 31.5 + .2    # SNIA B1; no external latch outside this keepout
MATING_RESERVE = 3.17           # preliminary Samtec mated datum-to-PCB reserve
CARRIER_THICKNESS = 1.60
BANK_SHIFT_X = -21.0
BOARD_BAY = (46., 100.)
ROUTING_CORRIDOR = 6.
WALL_SCREEN_MIN = .8


@dataclass(frozen=True)
class Rect:
    name: str
    x0: float
    x1: float
    y0: float
    y1: float
    z0: float
    z1: float
    kind: str

    def inside_margin(self):
        limits = [half_depth_at(x) for x in (self.x0, self.x1)]
        if any(v is None for v in limits):
            return -float("inf")
        return min(limits) - max(abs(self.y0), abs(self.y1))

    def record(self):
        return {"name":self.name,"kind":self.kind,
                "bounds_xyz_mm":[round(v,3) for v in (self.x0,self.x1,self.y0,self.y1,self.z0,self.z1)],
                "min_corner_y_clearance_mm":round(self.inside_margin(),3)}


def pack():
    thick = THICKNESS + ASSUMED_THICKNESS_TOL
    length = BARE_LENGTH_MAX + MATING_RESERVE + CARRIER_THICKNESS
    x0= BANK_SHIFT_X - length/2
    x1= BANK_SHIFT_X + length/2
    max_y = (SLOTS-1)*PITCH/2+thick/2
    # 0.5 mm in X and 0.9 mm in Y are conceptual side supports beyond the module keepouts.
    tray = Rect("removable tray and side members",x0-.5,x1+.5,-max_y-.9,max_y+.9,1.2,2.8,"tray")
    z_module=3.8
    cards=[Rect(f"E1.S {i+1:02d} custom module keepout",x0,x0+BARE_LENGTH_MAX,
                (i-7)*PITCH-thick/2,(i-7)*PITCH+thick/2,z_module,z_module+BARE_HEIGHT_MAX,"drive")
           for i in range(SLOTS)]
    carrier=Rect("new upright socket carrier reference",x1-CARRIER_THICKNESS,x1,-59.7,59.7,2.8,42.3,"carrier")
    bx=tray.x1+ROUTING_CORRIDOR
    host=Rect("100 x 46 motherboard plan allowance",bx,bx+BOARD_BAY[0],-50.,50.,3.,4.6,"host")
    # An independent test rejects overlap with either tray or reserved routing corridor.
    assert abs(host.x0-tray.x1-ROUTING_CORRIDOR)<1e-9
    assert all(b.y0-a.y1>=1.8 for a,b in zip(cards,cards[1:]))
    assert min(tray.inside_margin(),host.inside_margin(),carrier.inside_margin())>=WALL_SCREEN_MIN
    assert carrier.z1<HEIGHT and max(d.z1 for d in cards)<carrier.z1
    assert len(cards)==SLOTS and math.isclose(cards[-1].y0-cards[0].y0,112.)
    # At the end wall the central straight segment cannot accept this full bank.
    end_half=half_depth_at(WIDTH/2)
    assert end_half is not None and 2*end_half < tray.y1-tray.y0
    return tray,cards,carrier,host


def boundary():
    xp=[]
    for k in range(41):
        a,b=G4.position(k/40,WALL)
        xp.append((float(a)+EXTEND,float(b)))
    # G4 quadrant is a pair of mirrored arcs from top tangent to side tangent.
    ne=xp+[(b+EXTEND,a) for a,b in [(float(x),float(y)) for x,y in [G4.position(k/40,WALL) for k in reversed(range(40))]]]
    sw=[(-x,-y) for x,y in ne]
    nw=[(-x,y) for x,y in reversed(ne)]
    se=[(x,-y) for x,y in reversed(ne)]
    # Need both north and south straight sections and the side straight sections.
    return ne+se+sw+nw


def draw_svg(path,tray,cards,carrier,host):
    scale=4.2;ox=520.;oy=381.
    def xy(x,y): return ox+x*scale,oy-y*scale
    def rect(r,fill,stroke):
        x,y=xy(r.x0,r.y1)
        return (f'<rect x="{x:.2f}" y="{y:.2f}" width="{(r.x1-r.x0)*scale:.2f}" '
                f'height="{(r.y1-r.y0)*scale:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="1"/>')
    def label(x,y,c,t,size=14):
        return f'<text x="{x}" y="{y}" text-anchor="middle" fill="{c}" font-size="{size}">{escape(t)}</text>'
    def pointseq(coords):
        return " ".join(f"{x:.2f},{y:.2f}" for x,y in (xy(*v) for v in coords))
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 760" font-family="Arial,sans-serif">',
         '<rect width="1040" height="760" fill="#eef2f4"/>',
         label(520,55,"#172738","PCIe Switch 2 / 15 × E1.S / 5.9 mm",31),
         label(520,80,"#46596e","Shell-less drive keepout study · 8 mm centers · 5 × 8 × 2 case unchanged"),
         f'<polygon points="{pointseq(boundary())}" fill="#ffffff" stroke="#243b57" stroke-width="2"/>',
         rect(tray,"#eff6fa","#678397"),rect(carrier,"#855a86","#473051"),rect(host,"#f0c889","#915718")]
    for i,c in enumerate(cards):
        svg.append(rect(c,"#82b9d3" if i%2 else "#9ad0df","#3e7893"))
        x,y=xy(c.x0+5,(c.y0+c.y1)/2)
        svg.append(label(round(x),round(y+4),"#184253",f"{i+1:02}",10))
    x,y=xy((host.x0+host.x1)/2,0)
    svg+= [label(round(x),round(y-10),"#452d21","Motherboard bay"),
           label(round(x),round(y+14),"#452d21","100 × 46 mm"),
           label(520,682,"#273a48","Blue: drive envelopes · Violet: separate carrier board · Amber: motherboard footprint"),
           label(520,709,"#516576","Tray lifts through removable cover. Not a routed board or cooling qualification.",14),"</svg>"]
    path.write_text("\n".join(svg)+"\n",encoding="utf-8")


def step_assembly(path,tray,cards,carrier,host):
    import cadquery as cq
    assy=cq.Assembly(name="PCIe_switch_15_shellless_5p9_keepout")
    def add(r,col,name):
        p=cq.Workplane("XY").box(r.x1-r.x0,r.y1-r.y0,r.z1-r.z0,
                   centered=(True,True,False)).translate(((r.x1+r.x0)/2,(r.y1+r.y0)/2,r.z0))
        assy.add(p,name=name,color=cq.Color(*col))
    add(tray,(.60,.68,.73),"tray_outer_reference")
    for i,r in enumerate(cards):
        add(r,(.35,.65,.78),"e1s_module_"+str(i+1))
    add(carrier,(.53,.34,.52),"new_carrier_board_reference")
    add(host,(.91,.64,.30),"main_board_footprint_placeholder")
    assy.save(str(path))
    shapes=cq.importers.importStep(str(path)).vals()
    assert shapes and sum(len(p.Solids()) for p in shapes)>=18


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,help="Export editable STEP assembly, SVG, and self-check JSON")
    a=p.parse_args()
    tray,cards,carrier,host=pack()
    report={"shell_inside_mm":[WIDTH,DEPTH,HEIGHT],"slots":SLOTS,"pitch_mm":PITCH,
            "drive_nominal_total_thickness_mm":THICKNESS,"custom_thickness_plus_assumed_mm":ASSUMED_THICKNESS_TOL,
            "minimum_module_gap_mm":round(PITCH-THICKNESS-ASSUMED_THICKNESS_TOL,3),
            "carrier_outer_face_to_pcb_keepout_mm":ROUTING_CORRIDOR,
            "first_last_socket_center_distance_mm":112.,"tray_cover_lift_only":True,
            "drive_end_service_ok_without_panel_redesign":False,
            "keepouts":[r.record() for r in [tray,carrier,host,*cards]],
            "unvalidated":["OEM drive can meet bare-card geometry","connector step and actual mated component protrusions",
                           "board component map and cooling hardware","USB-C connector mating and exact panel cutouts",
                           "power delivery, thermals, high-speed routing and fabrication"]}
    print(json.dumps(report,indent=2))
    if a.out is not None:
        a.out.mkdir(parents=True,exist_ok=True)
        (a.out/"fit.json").write_text(json.dumps(report,indent=2)+"\n")
        draw_svg(a.out/"plan.svg",tray,cards,carrier,host)
        step_assembly(a.out/"assembly-concept.step",tray,cards,carrier,host)


if __name__=="__main__":
    main()
