"""Verify a two-stage planar swing and extraction against the locked host."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import cadquery as cq

from removable_top_fingers import (
    ALLOWANCE, BATTERY, FLEX_SHA, NAMES, SOURCE_SHA256, TRAVEL, box, daughter,
    finger, indexed, limits, measure, positive, read, route_pieces,
    stiffeners, swept_box,
)

Y_PIVOT=60.65
OUT=.225
STATION_X=(-16.,16.)
X_OFFSETS=(-3.9,-1.3,1.3,3.9)
W=.44
AXIS_R=.105
BORE_R=.113
HUB_R=.185
FLANGE_R=.19
CHECK_ANGLE=2.
TIERS={
    'isolation':(22.96,23.10,1.80,'isolation-copper'),
    'pcb':(24.74,25.20,1.80,'mainboard'),
    'vapor':(32.25,32.60,1.28,'lower-vapor-chamber'),
}

def pivot_cyl(x,y,z,hi,r):
    return cq.Solid.makeCylinder(r,hi-z,cq.Vector(x,y,z))

def stem(x,side):
    y=side*Y_PIVOT
    core=pivot_cyl(x,y,22.90,54.,AXIS_R)
    flanges=[pivot_cyl(x,y,a,b,FLANGE_R)
        for z,hi,_,_ in TIERS.values() for a,b in ((z-.06,z),(hi,hi+.06))]
    g=core.fuse(*flanges).clean()
    assert g.isValid() and len(g.Solids())==1
    return g

def toe(x,side,t):
    z,hi,L,_=TIERS[t]; y=side*Y_PIVOT
    b=box(x-W/2,x+W/2,*sorted((y,y-side*L)),z,hi)
    hub=pivot_cyl(x,y,z,hi,HUB_R)
    hole=pivot_cyl(x,y,z-.005,hi+.005,BORE_R)
    t=b.fuse(hub).cut(hole).clean()
    assert t.isValid() and len(t.Solids())==1
    return t

def turn(s,x,side,deg):
    p=(x,side*Y_PIVOT,0.)
    return s.rotate(p,(x,side*Y_PIVOT,1.),side*deg)

def fold_cover(x,side,t):
    # Whole-quadrant conservative Cartesian envelope.  At angle theta in [0,pi/2],
    # x' = local x cos(theta) + inward length sin(theta) and the inward
    # radius satisfies the same Cauchy-Schwarz bound; keep exact Z.
    z,hi,L,_=TIERS[t]; y=side*Y_PIVOT
    ext=math.hypot(L,W/2)
    return box(x-W/2,x+ext,*sorted((y-side*ext,y+side*W/2)),z,hi)

def folded_cover(x,side,t,err=0.):
    # During soft-defined final-angle neighborhood |theta-90°| <= err, the
    # normal displacement is at most half blade width + L sin(err).
    z,hi,L,_=TIERS[t]; y=side*Y_PIVOT
    sup=W/2+L*math.sin(math.radians(err))
    radial=math.hypot(L,W/2)
    return box(x-W/2,x+radial,y-sup,y+sup,z,hi)

def no_hits(r):
    return not any(z['positive_overlap_mm3'] for z in r.values())

def swept_aabb(g, shift):
    return swept_box(box(*(v for a in limits(g) for v in a)),shift)

def run(hp,power):
    assert hashlib.sha256(hp.read_bytes()).hexdigest()==SOURCE_SHA256
    assert hashlib.sha256(power.read_bytes()).hexdigest()==FLEX_SHA
    h=read(hp)
    assert len(h)==50 and len(read(power))==16
    taken={NAMES.get(i,f'host[{i}]'):s for i,s in enumerate(h) if i!=1}
    routed=route_pieces()
    st=stiffeners(.32)
    obs=indexed(taken|routed|st)
    fixed=indexed({'shell':h[0]}|{f'host[{i}]':h[i] for i in BATTERY})
    fixture={}; r={}; contact_areas={}; candidates={}
    for center in STATION_X:
        for side in (-1,1):
            delta=(0.,side*OUT,0)
            prefix=f'x{center:+g}_side{side:+d}'
            contact_areas[prefix]={t:0. for t in TIERS}
            for i in X_OFFSETS:
                x=center+i; name=prefix+f'_ax{x:+.1f}'
                s=stem(x,side)
                fixture[name+'_stem']=s
                ps=s.translate(delta)
                r[name+'_stem'] = {
                    'install':measure(swept_aabb(s,(0,0,TRAVEL)),fixed),
                    'engaged':measure(s,obs),
                    'fold':measure(s,obs),
                    'shift':measure(swept_aabb(s,delta),obs),
                    'lift':measure(swept_aabb(ps,(0,0,TRAVEL)),obs),
                    'lift_with_fold_angle_error':measure(swept_aabb(ps,(0,0,TRAVEL)),obs),
                }
                candidates[name]=[limits(s)]
                for t,(_,_,_,contact) in TIERS.items():
                    g=toe(x,side,t); n=name+'_'+t
                    fixture[n]=g
                    c=fold_cover(x,side,t); f=folded_cover(x,side,t)
                    after=f.translate(delta); err=folded_cover(x,side,t,CHECK_ANGLE)
                    contacts=indexed({contact:taken[contact]})
                    r[n]={
                        'install':measure(swept_aabb(g,(0,0,TRAVEL)),fixed),
                        'engaged':measure(g,obs,skip=[contact]),
                        'fold':measure(c,obs,skip=[contact]),
                        'bearing_plane_overlap_during_fold':measure(c,contacts),
                        'shift':measure(swept_box(f,delta),obs),
                        'lift':measure(swept_box(after,(0,0,TRAVEL)),obs),
                        'shift_with_fold_angle_error':measure(swept_box(err,delta),obs),
                        'lift_with_fold_angle_error':measure(swept_box(err.translate(delta),(0,0,TRAVEL)),obs)
                    }
                    assert positive(s,g)<1e-8
                    area=positive(g.translate((0,0,.01)),taken[contact])/.01
                    contact_areas[prefix][t]+=area
                    candidates[name].append(limits(c))
                    candidates[name].append(limits(err))
    # Tools at separate X or opposite Y cannot interfere in any part of the
    # fold/shift/vertical path; use expanded endpoints of the full envelopes.
    bands={}
    for k,bnds in candidates.items():
        bands[k]=((min(b[0][0] for b in bnds),max(b[0][1] for b in bnds)),
                  (min(b[1][0] for b in bnds)-OUT,max(b[1][1] for b in bnds)+OUT))
    lateral_gaps=[]
    for i,(a,((xl,xh),(yl,yh))) in enumerate(bands.items()):
        for b,((uxl,uxh),(uyl,uyh)) in list(bands.items())[i+1:]:
            gap=max(uxl-xh,xl-uxh,uyl-yh,yl-uyh)
            lateral_gaps.append(gap)
            assert gap>0,(a,b)
    jaws={}
    for y in (-18,18):
        for side in (-1,1):
            g=daughter(y,side)
            j=f'jaw{y:+d}_{side:+d}'
            jaws[j]=finger(g,(.15*side,0,0),fixed,obs,'upper-daughterboard')
            (_, _),(y0,y1),_=limits(g)
            assert all(max(yl-y1,y0-yh)>0 for _,(yl,yh) in bands.values())
    stats={q:min([k[q]['gap_mm'],n,k[q]['nearest']] for n,k in r.items() if q in k)
         for q in ('install','engaged','fold','shift','lift','shift_with_fold_angle_error','lift_with_fold_angle_error')}
    hits=[(n,list(k for k,v in s.items() if v['positive_overlap_mm3'])) for n,s in r.items() if not no_hits(s)]
    assert all(no_hits(v) for v in jaws.values())
    return {'host_sha256':SOURCE_SHA256,'power_reference_sha256':FLEX_SHA,
        'pivot_radius_mm':AXIS_R,'bore_radius_mm':BORE_R,'hub_radius_mm':HUB_R,
        'collar_radius_mm':FLANGE_R,'blade_width_mm':W,'pivot_abs_y_mm':Y_PIVOT,
        'swing_deg':90.,'outward_mm_after_swing':OUT,'vertical_travel_mm':TRAVEL,
        'angle_error_deg_in_closed_attitude':CHECK_ANGLE,
        'station_bearing_area_mm2':{n:{t:round(v,7) for t,v in a.items()} for n,a in contact_areas.items()},
        'four_station_minimum_install_fold_reposition_lift_mm':stats,
        'inter_pivot_swept_box_clearance_lower_bound_mm':round(min(lateral_gaps),7),
        'component_count':len(fixture),'candidate_positive_hits':hits,
        'independent_jaw_records':jaws,'tool_components':r,
        'illustrative_old_reference_not_manufacturing_tolerance_mm':round(ALLOWANCE,7),
        'actuator_retention_strength_or_final_pack_fastening_verified':False,
        'host_and_power_reference_unchanged':True}, fixture

def export_station(components,p):
    a=cq.Assembly(name='Storage Mini positive-X positive-Y trial station; not released')
    selected={n:c for n,c in components.items() if n.startswith('x+16_side+1')}
    assert len(selected)==16
    for name,part in selected.items():
        color=cq.Color(.20,.44,.62) if name.endswith('stem') else cq.Color(.82,.54,.23)
        a.add(part,name=name,color=color)
    a.export(str(p),exportType='STEP')
    assert len(read(p))==16 and all(s.isValid() for s in read(p))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('host',type=Path);p.add_argument('power',type=Path)
    p.add_argument('--step',type=Path)
    a=p.parse_args()
    r,shape=run(a.host,a.power)
    if a.step:export_station(shape,a.step)
    print(json.dumps(r,sort_keys=True,indent=2))
