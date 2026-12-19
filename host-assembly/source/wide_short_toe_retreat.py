"""Continuous orthogonal withdrawal of a wide/short alternative tool; STEP unchanged."""
import argparse
import hashlib
import json
from pathlib import Path

from removable_top_fingers import (
    BATTERY, FLEX_SHA, NAMES, SOURCE_SHA256, TRAVEL, ALLOWANCE, EPS,
    box, daughter, export, finger, indexed, measure, positive, read,
    route_pieces, stiffeners, swept_box,
)

# Dimensions are envelopes, not verified sheet, strength, or fit tolerances.
CANDIDATES = {
    "area_preserving": (16, 7., 59.42, 60.14, 60.28, 60.38, .975),
    "narrower_toes": (16, 7., 59.46, 60.14, 60.28, 60.38, .955),
    "thicker_stem": (16, 7., 59.42, 60.14, 60.28, 60.48, .925),
}
TOUCHED = {'main-toe':'mainboard','isolation-toe':'isolation-copper',
           'lower-vc-toe':'lower-vapor-chamber'}
MATCH_AREA = {'main-toe': 1.090, 'isolation-toe': 1.090, 'lower-vc-toe': 1.490}

def edges(params):
    center, half, low_tip, vc_tip, inner, outer, retreat = params
    for x in (-center, center):
        for side in (-1, 1):
            for name, a, z0, z1 in (
                ('shank', inner, 22.96, 54),
                ('main-toe', low_tip, 24.74, 25.20),
                ('isolation-toe', low_tip, 22.96, 23.10),
                ('lower-vc-toe', vc_tip, 32.25, 32.60),
            ):
                yield f'edge{x:+d}_{side:+d}_{name}', name, box(
                    x-half, x+half, *sorted((side*a,side*outer)), z0,z1
                ), side*retreat

def evaluate(params,fixed, all_parts, taken):
    records, tool = {}, {}
    for ident,name,q,retreat in edges(params):
        contact=TOUCHED.get(name)
        r=finger(q,(0,retreat,0),fixed,all_parts,contact)
        r['nominal_bearing_area_mm2']=(
            round(positive(q.translate((0,0,.01)),taken[contact])/.01,7)
            if contact else None
        )
        records[ident]=r
        tool[ident]=q
    return records, tool

def overlaps(records):
    return [(name,stage,m['positive_overlap_mm3'])
            for name,r in records.items() for stage,m in r.items()
            if isinstance(m,dict) and m['positive_overlap_mm3']]

def minimum(records,key):
    return min((r[key]['gap_mm'],name,r[key]['nearest']) for name,r in records.items())

def two_sided_gap(projection_width, inner_barrier=60.25, outer_barrier=61.5):
    """Upper bound where an unchanging profile must pass between two barriers."""
    return (outer_barrier-inner_barrier-projection_width)/2

def run(host,power):
    assert hashlib.sha256(host.read_bytes()).hexdigest()==SOURCE_SHA256
    assert hashlib.sha256(power.read_bytes()).hexdigest()==FLEX_SHA
    h=read(host)
    assert len(h)==50 and len(read(power))==16
    taken={NAMES.get(i,f'host[{i}]'):s for i,s in enumerate(h) if i!=1}
    routed=route_pieces()
    fixed=indexed({'shell':h[0]}|{f'host[{i}]':h[i] for i in BATTERY})
    st=stiffeners(.32)
    all_parts=indexed(taken|routed|st)
    records={}
    selected=None
    for k,p in CANDIDATES.items():
        r,tool=evaluate(p,fixed,all_parts,taken)
        d={'dimensions':dict(zip(('abs_x_center_mm','half_width_x_mm','low_tip_abs_y_mm',
            'vc_tip_abs_y_mm','stem_inner_abs_y_mm','stem_outer_abs_y_mm','outward_y_mm'),p)),
           'install_minimum':minimum(r,'co_travel_down_vs_fixed'),
           'withdrawal_minimum':minimum(r,'withdraw_up_vs_fixed_pack'),
           'positioned_minimum_excludes_own_bearing':minimum(r,'nominal_grip_clearance_excludes_contact'),
           'positive_overlap_witnesses':overlaps(r),'components':r}
        d['bearing_proxy_matches_reference_all_twelve']=all(
            item['nominal_bearing_area_mm2']>=MATCH_AREA[key.split('_')[-1]]
            for key,item in r.items() if key.split('_')[-1] in MATCH_AREA)
        records[k]=d
        if k=='area_preserving':
            assert d['bearing_proxy_matches_reference_all_twelve'] and not overlaps(r)
            selected=tool
    assert selected
    # Same mechanical jaw envelope rechecked against the unmodified routed pack.
    jaws={}
    for y in (-18,18):
        for side in (-1,1):
            q=daughter(y,side); key=f'daughter{y:+d}_{side:+d}'
            jaws[key]=finger(q,(side*.15,0,0),fixed,all_parts,'upper-daughterboard')
            selected[key]=q
    assert not overlaps(jaws)
    assert all(positive(q,j)<EPS for n,q in selected.items() if n.startswith('edge')
               for k,j in selected.items() if k.startswith('daughter'))
    p=CANDIDATES['area_preserving']
    _,_,tip,_,_,outer,travel=p
    # Flat central cross-section witnessed by PCB edge and chamber at x=16.
    # Outer face ≤ shell's flat upper bound, inner face ≥ lower VC while sweeping up.
    max_two_sided=two_sided_gap(outer-tip)
    # Interior cross-section probes immediately inside each exact STEP boundary.
    # They prove the barriers are present at the selected X stations, not everywhere.
    for x in (-16,16):
        for side in (-1,1):
            for idx,y,z in ((2,59.495,25.3),(4,60.245,32.7),(0,61.505,35.0)):
                b=box(x-.5,x+.5,*sorted((side*(y-.003),side*(y+.003))),z,z+.05)
                assert positive(b,h[idx])>.00029,(x,side,idx)
    ideal_bound=two_sided_gap(60.25-59.50)
    assert ideal_bound < ALLOWANCE
    witness={}
    for delta in (-.16,-.15,-.10,.10,.15,.16):
        for ident,name,q,retreat in edges(p):
            side=1 if retreat>0 else -1
            sweep=swept_box(q.translate((0,retreat+side*delta,0)),(0,0,TRAVEL))
            m=measure(sweep,all_parts)
            if delta not in witness:
                witness[delta]={'minimum_gap_mm':m['gap_mm'],'positive_overlap_count':0,'max_component_overlap_mm3':0}
            w=witness[delta]
            w['minimum_gap_mm']=min(w['minimum_gap_mm'],m['gap_mm'])
            w['positive_overlap_count']+=len(m['positive_overlap_mm3'])
            w['max_component_overlap_mm3']=max(w['max_component_overlap_mm3'],*m['positive_overlap_mm3'].values(),0)
    return {'source_host_sha256':SOURCE_SHA256,'power_reference_sha256':FLEX_SHA,
       'chosen_envelope':'area_preserving','candidates':records,'jaw_records':jaws,
       'same_y_stroke_error_witness_mm':witness,
       'flat_section_symmetric_exit_gap_upper_bound_mm':round(max_two_sided,7),
       'ideal_rigid_common_stem_zero_thickness_zero_engagement_upper_bound_mm':round(ideal_bound,7),
       'old_example_reserve_reference_mm_not_purchase_tolerance':round(ALLOWANCE,7),
       'unchanged_production_host':True,
       'absolute_retention_strength_and_final_fasteners_verified':False}, selected, st

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('host',type=Path); ap.add_argument('power',type=Path)
    ap.add_argument('--step',type=Path)
    args=ap.parse_args()
    result,tools,st=run(args.host,args.power)
    if args.step:
        export(tools,st,args.step,centers=(-16,16))
    print(json.dumps(result,indent=2,sort_keys=True))
