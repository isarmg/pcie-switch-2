"""Independently measure the elevated half of the planar fixture withdrawal."""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path

from planar_fold_fixture import (
    CHECK_ANGLE, FLEX_SHA, NAMES, OUT, SOURCE_SHA256, STATION_X, TIERS, TRAVEL,
    X_OFFSETS, Y_PIVOT, box, folded_cover, indexed, measure, positive, read,
    route_pieces, stem, stiffeners, swept_aabb, swept_box,
)
Z_CLEARANCE_START=.30

def analyze(hp,power):
    if hashlib.sha256(hp.read_bytes()).hexdigest()!=SOURCE_SHA256:
        raise ValueError('host changed')
    if hashlib.sha256(power.read_bytes()).hexdigest()!=FLEX_SHA:
        raise ValueError('power reference changed')
    h=read(hp)
    taken={NAMES.get(i,f'host[{i}]'):s for i,s in enumerate(h) if i!=1}
    obs=indexed(taken|route_pieces()|stiffeners(.32))
    barrier=indexed({n:taken[n] for n in ('shell','lower-vapor-chamber','middle-vapor-chamber-and-copper')})
    records={}
    witnesses=0
    for center in STATION_X:
        for side in (-1,1):
            y=side*(Y_PIVOT+OUT)
            low=box(center-.12,center+.12,y-.12,y+.12,22.790,22.799)
            assert abs(positive(low,h[21])-low.Volume())<1e-9
            witnesses+=1
            for i in X_OFFSETS:
                x=center+i
                shift=(0,OUT*side,Z_CLEARANCE_START)
                travel=(0,0,TRAVEL-Z_CLEARANCE_START)
                for tier in (*TIERS,'stem'):
                    p=swept_aabb(stem(x,side).translate(shift),travel) if tier=='stem' else                         swept_box(folded_cover(x,side,tier,CHECK_ANGLE).translate(shift),travel)
                    m=measure(p,obs); b=measure(p,barrier)
                    records[f'x{x:+.1f}_{side:+d}_{tier}']={'whole_host':m,'side_walls_and_vapor_chambers_only':b}
    return {'within_final_angle_deg':CHECK_ANGLE,'already_raised_before_this_check_mm':Z_CLEARANCE_START,
            'checked_upper_support_under_pivot_stations':witnesses,
            'lowest_engaged_bearing_z_mm':23.1,'battery_witness_top_nominal_z_mm':22.8,
            'cannot_count_elevated_path_as_full_path':True,
            'phase_minimums':{n:min([v[n]['gap_mm'],k,v[n]['nearest']] for k,v in records.items())
                              for n in ('whole_host','side_walls_and_vapor_chambers_only')},
            'parts':records}

if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('host',type=Path); p.add_argument('power',type=Path)
    a=p.parse_args()
    print(json.dumps(analyze(a.host,a.power),sort_keys=True,indent=2))
