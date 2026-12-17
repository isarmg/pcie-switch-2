"""Screwless four-corner BMS edge cages. Board sizes are mechanical working gauges only."""
import cadquery as cq
from copper_core import block
from full_contour import prism
from pd6_dock_mount import CORNER_RECTS, PACK, cylinder, z_stack

EPS=1e-5
BOARD_SIZE=(13.0,10.0,1.6)
BOARD_LAT_GAP=0.20
BOARD_UP_GAP=0.20
BOARD_EDGE_COMPONENT_KEEPBACK=1.30
V=cq.Vector
Z0=z_stack()['battery'][0]

def _fuse(solids):
    return solids[0].fuse(*solids[1:],tol=1e-7).clean()

def bms_parts(outer_inset=3.4):
    """Return four lists: lower cages, upper cages, PCB gauges, component gauges.

    Fuses with a full contour ring if ring stock at y=±42..44 overlaps the
    inboard-reaching side ties at z=Z0+1.1..2.0 and Z0+10.0..11.0.
    """
    lower=[]; upper=[]; boards=[]; components=[]
    wall=prism(outer_inset,Z0,Z0+11.2)
    for rect in CORNER_RECTS:
        assert abs(rect[2]-rect[0]-14)<EPS and abs(rect[3]-rect[1]-11)<EPS
        sx=1 if rect[0]>0 else -1
        sy=1 if rect[1]>0 else -1
        def part(xy,z1,z2):
            x,y,u,v=xy
            return block((min(sx*x,sx*u),min(sy*y,sy*v),
                         max(sx*x,sx*u),max(sy*y,sy*v)),Z0+z1,Z0+z2)
        # 13×10 PCB sits at Z0+1.8. Y rim-only rails avoid lower components;
        # four short side stops leave the center of the inboard edge open for wires.
        low=[part((37.5,y0,52.55,y1),1.0,1.8)
             for y0,y1 in ((37.65,39.0),(47.0,48.35))]
        low += [part((x0,y0,x1,y1),1.0,3.45)
                for x0,x1 in ((37.22,37.8),(51.2,52.60))
                for y0,y1 in ((38.0,39.00),(47.00,48.0))]
        low += [part((x,y0,x+3.25,y1),0.95,3.45)
                for x in (38.7,47.6)
                for y0,y1 in ((37.12,37.8),(48.2,48.88))]
        low += [part((x,y0,x+3.25,y1),1.0,1.7)
                for x in (38.7,47.6)
                for y0,y1 in ((37.50,38.21),(47.79,48.55))]
        low += [part((51.2,37.65,52.60,48.35),.8,3.45),
                part((51.75,42.,61.,44.),1.1,2.0)]
        # Upper lips contact only bare PCB when lifted. Vertical pylons are on
        # the outward edge, outside board+parts, and never rest on the battery.
        up=[part((38.8,y0,52.60,y1),3.60,4.62)
            for y0,y1 in ((38.0,39.0),(47.,48.0))]
        up += [part((51.33,37.9,52.60,48.1),3.6,11.0),
               part((51.75,42.,61.,44.),10.0,11.0)]
        lower.append(_fuse(low).intersect(wall,tol=1e-7).clean())
        upper.append(_fuse(up).intersect(wall,tol=1e-7).clean())
        boards.append(part((38,38,51,48),1.8,3.4))
        components.append(cq.Compound.makeCompound([
            part((39.3,39.3,49.7,46.7),.25,1.8),
            part((39.3,39.3,49.7,46.7),3.4,7.8)]))
    return lower,upper,boards,components

def check_bms_parts(lower,upper,boards,components):
    assert len(lower)==len(upper)==len(boards)==len(components)==4
    minhits=[]
    insertion_checks=0
    for rect,l,u,b,c in zip(CORNER_RECTS,lower,upper,boards,components):
        assert all(v.isValid() for v in (l,u,b,c))
        assert len(l.Solids())==len(u.Solids())==1
        assert l.intersect(u,tol=1e-7).Volume()<EPS
        for sh in (b,c):
            assert sh.cut(block(rect,Z0,Z0+8),tol=1e-7).Volume()<EPS
            assert all(f.intersect(sh,tol=1e-7).Volume()<EPS for f in (l,u))
        # Place vertically in the lower tray before fitting the upper tray.
        for lift in (.05,.25,.5,1,2,5,10):
            assert all(l.intersect(s.translate(V(0,0,lift)),tol=1e-7).Volume()<EPS
                       for s in (b,c))
            insertion_checks+=1
        # Opposing positive stops are checked as solid intrusions after a
        # controlled translation, not treated as a force or fatigue rating.
        travel=[(V(1,0,0),.35,l),(V(1,0,0),-.35,l),
                (V(0,1,0),.35,l),(V(0,1,0),-.35,l),
                (V(0,0,1),.35,u),(V(0,0,1),-.35,l)]
        hits=[b.translate(axis.multiply(delta)).intersect(stop,tol=1e-7).Volume()
              for axis,delta,stop in travel]
        assert min(hits)>.03,hits
        # Keep the center of the inboard board edge clear for cable exit.
        sx=1 if rect[0]>0 else -1
        sy=1 if rect[1]>0 else -1
        guide=block((min(sx*36.3,sx*38),min(sy*41,sy*45),
                     max(sx*36.3,sx*38),max(sy*41,sy*45)),Z0+1.5,Z0+6.0)
        assert all(f.intersect(guide,tol=1e-7).Volume()<EPS for f in (l,u))
        minhits.append(round(min(hits),5))
    return dict(board_gauge_count=4, pcb_gauge_mm=BOARD_SIZE,
                slot_lateral_each_side_mm=BOARD_LAT_GAP, slot_vertical_free_mm=BOARD_UP_GAP,
                board_component_keepback_mm=BOARD_EDGE_COMPONENT_KEEPBACK,
                six_direction_probes=24, min_stop_intersection_by_slot_mm3=minhits,
                wire_exit_checks=4, insertion_pose_checks=insertion_checks,
                actual_board_dimensions_validated=False)

def check_bms_collar(lower,upper,outer_inset=3.4,collar_width=2.2):
    """Standalone test for the two integrated full-contour holder rings."""
    z1,z2=z_stack()["battery"]
    mid=(z1+z2)/2
    cells=[cylinder(x,y,o,mid) for _,x,y,o in PACK]
    values={}
    for group,lo,hi,name in ((lower,z1+.2,mid,"lower"),(upper,mid,z2-.2,"upper")):
        collar=prism(outer_inset,lo,hi).cut(prism(outer_inset+collar_width,lo,hi))
        overlap=[s.intersect(collar,tol=1e-7).Volume() for s in group]
        assert all(v>EPS for v in overlap)
        assert all(s.intersect(c,tol=1e-7).Volume()<EPS for s in group for c in cells)
        values[name+"_ring_overlap_mm3"]=[round(v,4) for v in overlap]
    return values

if __name__=="__main__":
    import json
    parts=bms_parts()
    print(json.dumps({**check_bms_parts(*parts),**check_bms_collar(*parts[:2])},indent=2,ensure_ascii=False))
