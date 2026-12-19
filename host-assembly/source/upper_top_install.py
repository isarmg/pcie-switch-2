"""Exact-solid translation screen for upper daughterboard assembly scenarios."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import cadquery as cq
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.gp import gp_Vec

from lower_current_assembly_gate import SOURCE_SHA256
from step_io import read
from upper_btb_c_loop import MAIN_FACE
from upper_daughterboard_space import BOARD, ROWS, box
from upper_power_flex_route import EPS, NEAR, bbox_gap, flex, power_ends, signal, stiffeners


DZ = 25.
FLEX_SHA = '14b00ae6eb03749a41f700686997902aa15fa7aece380ee018033f3219c8f5fe'
NAMES = {0:'shell',1:'lid',2:'mainboard',3:'isolation-copper',4:'lower-vapor-chamber',
         5:'middle-vapor-chamber-and-copper',6:'upper-side-bridge-A',7:'upper-side-bridge-B',
         **{i:'upper-drive-'+str(i-7) for i in range(8,11)},
         **{i:'lower-drive-'+str(i-10) for i in range(11,14)},
         **{i:'upper-E1S-socket-'+str(i-13) for i in range(14,17)},
         **{i:'direct-solder-E1S-socket-'+str(i-16) for i in range(17,20)}}


def positive(s,a):
    b,c=s.BoundingBox(),a.BoundingBox()
    if any(min(getattr(b,k+'max'),getattr(c,k+'max'))-max(getattr(b,k+'min'),getattr(c,k+'min'))<=EPS for k in 'xyz'):
        return 0.
    op=BRepAlgoAPI_Common(s.wrapped,a.wrapped)
    op.SetRunParallel(False)
    op.Build()
    if not op.IsDone():
        raise ValueError('Boolean common did not complete')
    return abs(cq.Shape.cast(op.Shape()).Volume())


def sweep_pieces(s, travel):
    """Union of start solid and boundary-face prisms equals a straight solid sweep.

    Tangential faces generate no volume. Non-tangent faces must produce a
    valid positive-volume prism; any OCC failure is an error, not clearance.
    All used curved faces are monotone projected sections of the existing routes.
    """
    yield s
    v = cq.Vector(*travel)
    for f in s.Faces():
        kind=f.geomType()
        if kind=='PLANE' and abs(f.normalAt().dot(v))<1e-8:
            continue
        if kind in ('CYLINDER','EXTRUSION'):
            surface=BRepAdaptor_Surface(f.wrapped)
            d=surface.Cylinder().Axis().Direction() if kind=='CYLINDER' else surface.Surface().Surface().Direction()
            if cq.Vector(d.X(),d.Y(),d.Z()).cross(v).Length<1e-8:
                continue
        p = cq.Shape.cast(BRepPrimAPI_MakePrism(f.wrapped,gp_Vec(*travel),True,True).Shape())
        if len(p.Solids())!=1 or not p.isValid() or abs(p.Volume())<EPS:
            raise ValueError(f'Cannot certify prism: {f.geomType()}')
        yield p


def vertical_prisms(moving, fixed, dz=DZ, reserve=math.sqrt(3)*NEAR+NEAR):
    result={}
    for name,shape in moving.items():
        all_pieces=tuple(sweep_pieces(shape,(0,0,dz)))
        a=shape.BoundingBox()
        # Only a negative common of the conservative envelope can shortcut: no box hit is a solid proof of no actual overlap.
        outer=box(a.xmin-EPS,a.xmax+EPS,a.ymin-EPS,a.ymax+EPS,a.zmin-EPS,a.zmax+dz+EPS)
        candidates=set()
        for p in all_pieces:
            candidates.update(n for n,obstacle in fixed.items() if bbox_gap(p,obstacle)<=reserve+EPS)
        smallest=math.inf
        hits={}
        for name_fixed in sorted(candidates):
            obstacle=fixed[name_fixed]
            close=[p for p in all_pieces if bbox_gap(p,obstacle)<=reserve+EPS]
            outer_gap=outer.distance(obstacle)
            if outer_gap>reserve+EPS:
                distance,largest=outer_gap,0.
            else:
                largest=max((positive(p,obstacle) for p in close),default=0.)
                distance=0. if largest>EPS else min(p.distance(obstacle) for p in close)
            smallest=min(smallest,distance)
            if largest>EPS:
                hits[name_fixed]=round(largest,6)  # independent witness prism max, not union volume
        result[name]={'prism_count':len(all_pieces),'witness_prism_overlap_mm3':hits,
                      'within_reserve_distance_mm':round(smallest,6) if smallest<=reserve else None}
    return result


def sample_witness(moving,fixed,result,dz=DZ):
    # Separate exact rigid placements are a witness, not the proof of continuity.
    out={}
    for m,row in result.items():
        for f in row['witness_prism_overlap_mm3']:
            a,b=moving[m],fixed[f]
            lo=max(0.,b.BoundingBox().zmin-a.BoundingBox().zmax)
            hi=min(dz,b.BoundingBox().zmax-a.BoundingBox().zmin)
            def sample(t):return positive(a.translate((0,0,float(t))),b)
            values=[(t,sample(t)) for t in (lo+(hi-lo)*i/8 for i in range(9))]
            z,p=max(values,key=lambda q:q[1])
            if p>EPS:
                out[m+' / '+f]={'above_final_mm':round(z,6),'actual_overlap_mm3':round(p,6)}
    return out


def route_pieces():
    parts={'upper-daughterboard':box(*BOARD)}
    sig=signal()
    for name,shape in sig.items():
        parts[name]=shape
    for k,y in enumerate((r+(-7.5 if r>0 else 7.5) for r in ROWS),1):
        parts[f'power{k}-flex']=flex(y)
        parts.update({f'power{k}-{n}':s for n,s in zip(('upper','lower'),power_ends(y))})
        parts.update({f'power{k}-{n}-back':s for n,s in zip(('upper','lower'),stiffeners(y))})
    return parts


def run(host,candidate):
    if hashlib.sha256(host.read_bytes()).hexdigest()!=SOURCE_SHA256 or hashlib.sha256(candidate.read_bytes()).hexdigest()!=FLEX_SHA:
        raise ValueError('STEP source hash mismatch')
    solids=read(host); reference=read(candidate)
    assert len(solids)==50 and len(reference)==16
    assert abs(solids[2].BoundingBox().zmax-MAIN_FACE)<1e-5
    hostparts={NAMES.get(i,f'host[{i}]'):s for i,s in enumerate(solids) if i!=1}
    moving=route_pieces()
    power_reference=[s for n,s in moving.items() if n=='upper-daughterboard' or n.startswith('power')]
    assert len(power_reference)==16
    remaining=list(reference)
    for s in power_reference:
        peers=[q for q in remaining if abs(q.Volume()-s.Volume())<1e-4 and
               all(abs(a-b)<1e-4 for a,b in zip(bbox_tuple(s),bbox_tuple(q)))]
        assert len(peers)==1
        remaining.remove(peers[0])
    assert not remaining
    assert min(s.BoundingBox().zmin for s in moving.values())+DZ>solids[0].BoundingBox().zmax
    # The first fixed-stack route is decisively rejected by three exact
    # prism checks and exact rigid placements; computing all other pairs cannot
    # revive the route. Compare with the independently checked bench assembly.
    lane_witnesses=[]
    for name,stationary,dz in [('signal1-flex','upper-E1S-socket-1',18.),
                               ('power1-flex','upper-E1S-socket-1',18.),
                               ('signal1-flex','lower-drive-1',10.)]:
        a,b=moving[name],hostparts[stationary]
        traversal=max(positive(p,b) for p in sweep_pieces(a,(0,0,DZ)))
        overlap=positive(a.translate((0,0,dz)),b)
        assert min(traversal,overlap)>EPS
        lane_witnesses.append(dict(moving=name,fixed=stationary,above_final_mm=dz,
              witness_prism_overlap_mm3=round(traversal,6),actual_overlap_mm3=round(overlap,6)))
    report={'daughterboard_and_flex_only':{'positive_exact_sweep_interference':True,
                                         'witnesses':lane_witnesses}}
    integral=tuple(NAMES.get(i,f'host[{i}]') for i in (*range(2,20),*range(42,50)))
    moving_bench=moving|{n:hostparts[n] for n in integral}
    fixed_bench={k:s for k,s in hostparts.items() if k not in integral}
    dz_bench=31.
    assert min(s.BoundingBox().zmin for s in moving_bench.values())+dz_bench>solids[0].BoundingBox().zmax
    battery={n:s for n,s in fixed_bench.items() if n!='shell'}
    battery_top=max(s.BoundingBox().zmax for s in battery.values())
    bench_floor=min(s.BoundingBox().zmin for s in moving_bench.values())
    assert bench_floor>battery_top
    # The battery layer is entirely below the lowest pose, an exact
    # z-separating plane. Shell collision still uses true shell geometry.
    b=vertical_prisms(moving_bench,{'shell':fixed_bench['shell']},dz=dz_bench)
    report['bench_premated_top_and_mainboard']={
        'carried_existing_parts':list(integral),'fixed_obstacles':len(fixed_bench),
        'moving_solids':len(moving_bench),'translation_down_mm':dz_bench,
        'battery_z_separation_mm':round(bench_floor-battery_top,6),
        'solids':b,'rigid_placements_proving_overlap':sample_witness(moving_bench,fixed_bench,b,dz_bench),
        'positive_exact_sweep_interference':any(q['witness_prism_overlap_mm3'] for q in b.values())}
    return {'host_sha256':SOURCE_SHA256,'existing_power_fit_sha256':FLEX_SHA,
            'shell_open_top':True,'translation_down_mm':DZ,'upper_flex_lanes_moved':6,
            'started_above_shell_top_mm':round(min(s.BoundingBox().zmin for s in moving.values())+DZ-solids[0].BoundingBox().zmax,6),
            'example_distance_reserve_mm':round(math.sqrt(3)*NEAR+NEAR,6),
            'joint_mating_kinematics_proven':False,'tool_ergonomics_proven':False,
            'upper_socket_cad_is_envelope':True,'production_approved':False,'scenarios':report}


def bbox_tuple(s):
    b=s.BoundingBox()
    return b.xmin,b.xmax,b.ymin,b.ymax,b.zmin,b.zmax


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('host',type=Path)
    p.add_argument('power_reference',type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.host,a.power_reference),indent=2,sort_keys=True))
