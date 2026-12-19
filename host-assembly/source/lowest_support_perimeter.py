"""Verify the continuous underside obstruction on the locked Storage Mini STEP."""
import argparse
import hashlib
import json
from pathlib import Path

import cadquery as cq

from removable_top_fingers import ALLOWANCE, SOURCE_SHA256, limits, positive, read


def planar_face(s, z):
    f = [x for x in s.Faces() if all(abs(b-z)<2e-6 for b in limits(x)[2]) and x.Area()>1.]
    if len(f)!=1 or f[0].geomType()!="PLANE":
        raise ValueError("Expected one planar witness face")
    return f[0]


def extrude(w, inner, height):
    assert height > 0
    s=cq.Solid.extrudeLinear(w,inner,cq.Vector(0,0,height))
    if not s.isValid() or len(s.Solids())!=1:
        raise ValueError("Invalid extrusion")
    return s


def perimeter_belt(w,z,width,height):
    a,b=w.offset2D(width),w.offset2D(-width)
    assert len(a)==len(b)==1 and a[0].IsClosed() and b[0].IsClosed()
    inner,outer=sorted([a[0],b[0]],key=lambda f:cq.Face.makeFromWires(f).Area())
    def set_z(q):
        low,high=limits(q)[2]
        assert abs(high-low)<2.e-6
        return q.translate((0,0,z-(low+high)/2))
    return extrude(set_z(outer),[set_z(inner)],height)


def check(source):
    if hashlib.sha256(source.read_bytes()).hexdigest()!=SOURCE_SHA256:
        raise ValueError("Not the locked production STEP")
    h=read(source)
    assert len(h)==50 and all(x.isValid() for x in h)
    ca=planar_face(h[3],23.1); ba=planar_face(h[21],22.8); pcb=planar_face(h[2],25.2)
    cap=ca.translate((0,0,-.3))
    cw=cap.outerWire(); bw=ba.outerWire()
    # The upper battery retainer encloses the entire copper projection.
    assert cap.cut(cq.Face.makeFromWires(bw)).Area()<1.e-7
    # All uncovered areas lie inside the enclosed contour, not on an edge.
    windows=cap.cut(ba).Faces()
    openings=sorted((f.distance(cw),f.Area()) for f in windows)
    assert len(openings)==len(ba.innerWires())==8
    assert openings[0][0]>4.91
    # A full continuous ring following the copper perimeter is solid in the
    # original upper retainer, including the two USB recesses in the copper.
    belt=perimeter_belt(cw,22.6,1.0,.20)
    missing=belt.cut(h[21]).Volume()
    overlap=positive(belt,h[21])
    assert missing<1.e-8 and abs(overlap-belt.Volume())<1.e-8
    # The nominal bottom fixes the vertical accessibility from the opposite side.
    shell_floor=planar_face(h[0],2.)
    z0=ca.outerWire().translate((0,0,-23.1))
    floor_witness=extrude(z0,[],2.)
    floor_missing=floor_witness.cut(h[0]).Volume()
    assert floor_missing<1.e-7 and len(shell_floor.innerWires())==0
    # No normal access through the projected PCB, including its exact notches.
    assert len(pcb.innerWires())==len(ca.innerWires())==0
    paired_outline=pcb.translate((0,0,-2.1))
    assert ca.cut(paired_outline).Area()<1.e-7 and paired_outline.cut(ca).Area()<1.e-7
    # Check whether openings in the retainer itself mean no battery at same XY.
    # Contact means zero separation from at least one real cell at that plane.
    cells_touching=sum(any(f.distance(cell)<1.e-7 for cell in h[22:30]) for f in windows)
    assert cells_touching==8
    r={
       "host_sha256":SOURCE_SHA256,"host_solids":len(h),"host_step_modified":False,
       "copper_underside_z_mm":23.1,"upper_cell_retainer_surface_z_mm":22.8,
       "perimeter_headroom_mm":.30,"comparison_allowance_mm":round(ALLOWANCE,9),
       "max_total_below_bearing_for_comparison_mm":round(.30-ALLOWANCE,9),
       "copper_edge_to_enclosing_retainer_outline_mm":round(cw.distance(bw),6),
       "retainer_internal_not_edge_window_count":len(windows),
       "interior_window_nearest_edge_distance_mm":round(openings[0][0],6),
       "interior_window_distance_and_area":[[round(x,6),round(y,6)] for x,y in openings],
       "window_faces_touch_a_cell_at_z22_8_count":cells_touching,
       "continuous_closed_perimeter_witness":{"z_range_mm":[22.6,22.8],"offset_each_side_mm":1.0,
          "volume_mm3":round(belt.Volume(),6),"inside_actual_retainer_mm3":round(overlap,6),"outside_actual_retainer_mm3":round(missing,9)},
       "solid_bottom_footprint_height_mm":2.0,"solid_bottom_footprint_missing_mm3":round(floor_missing,9),
       "board_and_copper_outline_identical":True,"board_holes_in_bottom_face":0,
       "alternate_edge_sites_avoid_retainer":False,"fixed_load_handoff_verified":False,"released_for_manufacturing":False,
       "scope":"continuously obstructed conventional edge entry below retainer top; not all possible revised assembly architectures"}
    return r, ca, ba, belt


def export(path,ca,ba):
    # Two traceable planar faces are extruded only for visibility. The
    # cage-display witness is a 20 um slice of the known top coverage, not a new part.
    asm=cq.Assembly(name="Storage Mini - verified lowest support section witnesses")
    for name,shape,color in (
      ("Copper underside face witness Z23.10-23.12",extrude(ca.outerWire(),ca.innerWires(),.02),(.79,.44,.16)),
      ("Cage top face witness Z22.78-22.80",extrude(ba.outerWire().translate((0,0,-.02)),
             [q.translate((0,0,-.02)) for q in ba.innerWires()],.02),(.30,.42,.54))):
        asm.add(shape,name=name,color=cq.Color(*color))
    asm.export(str(path),exportType="STEP")
    opened=read(path)
    assert len(opened)==2 and all(s.isValid() for s in opened)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("host",type=Path);p.add_argument("--witness-step",type=Path)
    a=p.parse_args();r,c,b,s=check(a.host)
    if a.witness_step: export(a.witness_step,c,b)
    print(json.dumps(r,indent=2,sort_keys=True))
