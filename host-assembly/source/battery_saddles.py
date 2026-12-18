"""Two continuous battery saddles in the lower frame, and simple upper travel stops."""
import math
import cadquery as cq
from copper_core import block

V=cq.Vector
TOL=1e-7
STOCK_L=68.5
TRANS_IN,TRANS_OUT,DROP=8.30,10.55,4.35
BODY_CLEAR_R,END_CLEAR_R=9.5,10.0
UPPER_IN,UPPER_Z=5.4,8.0
SADDLE_TOP_DROP=1.6

def _beam(x,y,axis,a,b,u,v,z0,z1):
    if axis=="X":
        return block((x+a,y+u,x+b,y+v),z0,z1)
    return block((x+u,y+a,x+v,y+b),z0,z1)

def _sleeve(x,y,axis,a,b,z,r):
    return cq.Solid.makeCylinder(r,b-a,
        V(x+a,y,z) if axis=="X" else V(x,y+a,z),
        V(1,0,0) if axis=="X" else V(0,1,0))

def _sides(u,v,sign):
    return (u,v) if sign==1 else (-v,-u)

def build_saddles(pack,frame,envelope,mid,cell_length,ports):
    """All structural side stocks overlap each actual preexisting front/rear wall."""
    records=[]
    parts=[]
    half=STOCK_L/2
    band=cell_length/2-2.5
    clear=[_sleeve(x,y,axis,-half-.02,half+.02,mid,BODY_CLEAR_R)
           for _,x,y,axis in pack]
    for name,x,y,axis in pack:
        end_clear=[_sleeve(x,y,axis,a,b,mid,END_CLEAR_R)
                   for a,b in ((-half-.02,-band),(band,half+.02))]
        totals=[]
        for sign in (-1,1):
            u,v=_sides(TRANS_IN,TRANS_OUT,sign)
            raw=_beam(x,y,axis,-half,half,u,v,mid-DROP,mid-SADDLE_TOP_DROP)
            s=raw.intersect(envelope,tol=TOL).cut(*clear,*end_clear,*ports,tol=TOL).clean()
            assert s.isValid() and len(s.Solids())==1,(name,sign)
            anchor=[]
            for start,end in ((-half,-cell_length/2),(cell_length/2,half)):
                zone=_beam(x,y,axis,start,end,u,v,mid-DROP,mid-SADDLE_TOP_DROP)
                ov=s.intersect(frame,tol=TOL).intersect(zone,tol=TOL).Volume()
                assert ov>0.05,(name,sign,'unanchored endpoint',start,ov)
                anchor.append(round(ov,5))
            # At the working radius and middle portion there cannot be a gap behind the bearing.
            # Witness extends from the circular groove to the outer cell-separating wall.
            witness=_beam(x,y,axis,-band+.02,band-.02,*_sides(9.51,10.47,sign),mid-3.0,mid-2.8)
            in_port=witness.intersect(cq.Compound.makeCompound(ports),tol=TOL).Volume()
            want=witness.cut(*ports,tol=TOL)
            missing=want.cut(s,tol=TOL).Volume()
            near_arc=_beam(x,y,axis,-band+.02,band-.02,*_sides(9.10,9.14,sign),mid-3.04,mid-2.99)
            assert near_arc.cut(s,tol=TOL).Volume()<1e-4,(name,sign,'arc continuity')
            assert missing<1e-4,(name,sign,'gap behind groove',missing)
            assert all(s.intersect(g,tol=TOL).Volume()<1e-4 for g in clear)
            totals.append(dict(sign=sign,bearing_starts_at_mm=-band,bearing_ends_at_mm=band,
                               end_wall_overlap_mm3=anchor,back_gap_witness_missing_mm3=round(missing,6),
                               intentional_port_in_back_witness_mm3=round(in_port,6)))
            parts.append(s)
        records.append(dict(cell=name,axis=axis,saddles=totals))
    return parts,records

def upper_stops(pack,envelope,mid,top):
    """One flat local crossbar per side per cell, not another axial bearing."""
    parts=[]
    for _,x,y,axis in pack:
        for sign in (-1,1):
            u,v=_sides(UPPER_IN,TRANS_OUT,sign)
            parts.append(_beam(x,y,axis,-1.5,1.5,u,v,mid+UPPER_Z,top)
                         .intersect(envelope,tol=TOL))
    return parts

def angle_deg():
    return math.degrees(math.asin(DROP/BODY_CLEAR_R)-math.asin(SADDLE_TOP_DROP/BODY_CLEAR_R))

