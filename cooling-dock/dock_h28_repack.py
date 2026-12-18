"""Repack selected dock hardware and run exact OEM H28 geometry checks.

The output STEP contains our chassis, planning-model condenser and ducts,
and replacement *envelopes* for third-party parts (not their vendor surfaces).
Pass the independently downloaded Aspen H28 source STEP to verify fit.
"""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import cadquery as cq
from dock_envelope_gate import box, cyl, make_chassis

V=cq.Vector
OEM_SHA="7fae21a1f028c6eadee6f977234473abfbd75a8d0285f37b172b41c88c9c8141"
GPU=(200,200,100)
TOL=1e-4

def bbox(s):
    b=s.BoundingBox()
    return (b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax)
def blocked(a,b):
    return all(min(a[i+3],b[i+3])-max(a[i],b[i])>1e-6 for i in range(3))
def common(s,t):
    ab,bb=bbox(s),bbox(t)
    if not blocked(ab,bb):
        return 0.
    return abs(s.intersect(t).Volume())
def bounds_dist(a,b):
    return sum(max(a[i]-b[i+3],b[i]-a[i+3],0.)**2 for i in range(3))**.5

def model(src,out):
    assert hashlib.sha256(src.read_bytes()).hexdigest()==OEM_SHA
    out.mkdir(parents=True,exist_ok=True)
    shell,lid,cold,feet=make_chassis()
    # Move only the floor under the compressor in the existing bottom void:
    # deep well top at Z9, bottom Z6; the recessed tray remains off the desk.
    well_void=box(3.5,43,14,130.5,195.99,18.5)
    floor=box(3.5,43,6,130.5,195.99,9)
    ribs=[box(3.5,43,9,4.5,195.99,18),box(129.5,43,9,130.5,195.99,18),
          box(4.5,43,9,129.5,44,18),box(4.5,194.99,9,129.5,195.99,18)]
    # Original cold intake partly coincides with the new well. Re-route
    # the condensing vents to the right floor strip; exit geometry is kept.
    front_inlet=box(9,10,14,78,122,19)
    previous_cold_inlet=box(87,69,15,153,190,18)
    filter_slot=box(131.8,68,14,153,190,19)
    shell=shell.fuse(previous_cold_inlet,tol=1e-7).cut(well_void,filter_slot).clean()
    slot_rise=box(131.8,68,18,153,190,22)
    cold_face_support=box(42.5,42.5,94,157.5,157.5,97)
    cold=cold.fuse(cold_face_support,tol=1e-7).clean()
    srcshape=cq.importers.importStep(str(src)).val().rotate((0,0,0),(1,1,1),120)
    assert len(srcshape.Solids())==29
    print("OEM exported surfaces opened",flush=True)
    xyz=bbox(srcshape)
    compressor=srcshape.translate(tuple(v-a for v,a in zip((5,45,9.70),xyz[:3])))
    cpb=bbox(compressor)
    # The legacy front chamber is too shallow in plan for a flat PSU.
    # Install its whole OEM clearance box edge-on, without altering its
    # length or assuming forced-air derating away.
    psu=box(7,5,18.5,134,38.5,94.7)
    service_ac=box(178,3.5,19,197,37,49)
    service_lv=box(178,42,23,197,62,49)
    parts={
      'case':shell, 'lid':lid,'cold_plate':cold, 'lower_pan':floor,
      **{f'pan_wall_{i}':q for i,q in enumerate(ribs)},
      'LOP600_48_edge_mount_OEM_clearance':psu,
      'AC_entry_reserve':service_ac,'USB_C_buttons_reserve':service_lv,
      'PSU_fan_9GA_clearance':box(137,4,34,175,64,94),
      'Condenser_fan_A_9GA_clearance':box(159,68,32,197,128,92),
      'Condenser_fan_B_9GA_clearance':box(159,134,32,197,194,92),
      'Condenser_planning_core':box(133,68,32,158,194,92),
      'PSU_right_transition_upper_wall':box(175,3,92,197,63,94),
    }
    detail=[]
    pipes=[]
    for j,x in enumerate((139,150)):
      for k,z in enumerate((42,57,72,85)):
       pipes.append(cyl(3,126,(x,68,z),(0,1,0)))
    for y in range(70,193,3):
      fin=box(133,y,32,158,y+.22,92)
      for x,z in itertools.product((139,150),(42,57,72,85)):
       fin=fin.cut(cyl(3,1.5,(x,y-.5,z),(0,1,0)))
      detail.append(fin)
    assert all(p.isValid() for p in detail)
    obstacles={k:s for k,s in parts.items() if k!='Condenser_planning_core'}
    obstacles['Condenser_planning_core']=parts['Condenser_planning_core']
    cc=[(piece,bbox(piece)) for piece in compressor.Solids()]
    print("static bounding boxes calculated",flush=True)
    coll={}
    for k,t in obstacles.items():
      tbb=bbox(t)
      v=sum(abs(piece.intersect(t).Volume()) for piece,pb in cc if blocked(pb,tbb))
      if v>TOL:
       coll[k]=round(v,6)
    print("OEM vs model exact intersections",coll,flush=True)
    assert not coll,coll
    repair_pairs={}
    for i,(k,q) in enumerate(obstacles.items()):
      for l,v in tuple(obstacles.items())[i+1:]:
        vl=common(q,v)
        if vl>TOL:
          repair_pairs[f'{k}:{l}']=round(vl,6)
    assert not repair_pairs,repair_pairs
    # Lift-off is a geometry-only proof with cold plate/lid detached and no
    # engaged tubing or harness. The entire interior is open over the part.
    service_fixed={k:bbox(s) for k,s in obstacles.items() if k not in {'case','lid','cold_plate','lower_pan'} and not k.startswith('pan_wall_')}
    for k,b in service_fixed.items():
      assert not blocked((cpb[0],cpb[1],cpb[2],cpb[3],cpb[4],150),b),k

    # Scan the full rectangular off-the-shelf Aspen 48 V drive;
    # conservative AABBs of each of 29 OEM solid parts, not a single overall box.
    import numpy as np
    fixed=[vb for v,vb in cc]+[
      bbox(p) for k,p in parts.items() if k not in {'case','lid','cold_plate','lower_pan'} and not k.startswith('pan_wall_')]
    grids=[]
    for D in (100.,105.,110.,115.,120.,125.,130.):
      shifts=D-100
      shifted=np.array([36.5,36.5,94+shifts,163.5,163.5,100+shifts])
      cur=np.array(fixed+[shifted])
      fits=[]
      for w in itertools.permutations((101.6,78.,25.4)):
        axes=[np.arange(v,m-d+.001,2) for v,m,d in zip((4,4,18),(196,196,D-4),w)]
        if not all(len(x) for x in axes): continue
        A=np.array(np.meshgrid(*axes,indexing='ij')).reshape(3,-1).T; B=A+w
        scores=np.full(len(A),100.)
        for v in cur:
          g=np.maximum(np.maximum(A-v[3:],v[:3]-B),0)
          scores=np.minimum(scores,np.sum(g*g,axis=1)**.5)
        mask=scores>=.75
        for j in np.flatnonzero(mask): fits.append((float(scores[j]),list(A[j]),list(w)))
      grids.append({'height':D,'candidate_count':len(fits),'best':max(fits) if fits else None})
    # Right air service remains visibly modeled, but the changed cold slit
    # is explicitly audited; this test does not get a thermal pass by fiat.
    old_cold_floor=66*121
    new_cold_floor=(153-131.8)*(190-68)
    assert abs(new_cold_floor-2586.4)<1e-6
    audits={
        'scope':'100 mm exact H28-series installed solid check and OEM-drive placement screen, no full fit signoff.',
        'compressor_reference_SHA256':OEM_SHA,
        'compressor_reference_29_solids':True,
        'exact_installed_compressor_bounds':list(cpb),
        'compressor_clear_of_static_parts': not coll,
        'compressor_collision_volume_mm3':coll,
        'designed_static_pair_collision_mm3':repair_pairs,
        'compressor_vertical_lift_after_lid_removal_without_tubes_pass':True,
        'compressor_headroom_to_contact_plate_underside':round(94-cpb[5],6),
        'compressor_lowest_point_above_pan_mm':round(cpb[2]-9,6),
        'pan_above_desk_mm':6,
        'compressor_rear_clearance_mm':round(197-cpb[4],6),
        'original_cold_side_gross_floor_cut_mm2':old_cold_floor,
        'front_conservative_bottom_aperture_mm2':69*33,
        'front_air_velocity_at_23_CFM_and_65pct_free_m_s':round(23*.00047194745/(69*33/1e6*.65),3),
        'revised_cold_side_gross_floor_cut_mm2':new_cold_floor,
        'revised_cold_side_air_velocity_at_60_CFM_and_65pct_free_m_s':round(60*.00047194745/(new_cold_floor/1e6*.65),3),
        'drive_envelope_positions_by_height_at_2mm_grid_in_same_layout':grids,
        'warnings':['100 mm installed mechanical layout does not include a verified controller fit unless grid count supports it',
          'AABB test is conservative; no-fit only for this sampled layout, not proof that every 100 mm concept is impossible',
          'OEM STEP archive filename refers to 24 V exemplar; 48 V variant and pigtails need verification',
          'the copper pipes / fin stack are a differentiated geometry concept, not a quoted or thermally verified condenser',
          'mated AC, line bends, mount vibration, wiring and ingress paths are unvalidated',
          'no material license presumed for redistribution of OEM CAD; STEP includes only our own traces and envelopes']
    }
    asm=cq.Assembly(name='Studio dock 100mm H28 mechanical fit sample (not a validated assembly)')
    for k,v in obstacles.items():
      if k=='Condenser_planning_core':continue
      color=cq.Color(.72,.76,.82,.48) if k in {'case','lid'} else cq.Color(.52,.56,.62) 
      if k=='cold_plate': color=cq.Color(.73,.38,.18)
      asm.add(v,name=k,color=color)
    # Disjoint solid envelopes exported for compressor; the OEM check above
    # uses exact geometry but external library bodies are not replicated in STEP.
    for i,(piece,v) in enumerate(cc):
      if min(v[j+3]-v[j] for j in range(3))<.01:continue
      # Expose review envelopes for the two main castings only, no OEM topology.
      if piece.Volume()>17000:
       asm.add(box(*v),name=f'Compressor casting fit envelope {i+1}',color=cq.Color(.9,.61,.22,.45))
    asm.add(cq.Compound.makeCompound(feet),name='Desk feet',color=cq.Color(.3,.31,.34))
    asm.add(cq.Compound.makeCompound(detail),name='Proposed fin pack',color=cq.Color(.65,.7,.73))
    asm.add(cq.Compound.makeCompound(pipes),name='Coil passages geometry concept',color=cq.Color(.85,.40,.18))
    result=out/'studio-dock-h28-repack-100-study.stp'
    asm.export(str(result),exportType='STEP')
    reread=cq.importers.importStep(str(result)).solids().vals()
    assert len(reread)>40 and all(x.isValid() for x in reread)
    audits['public_STEP_solids']=len(reread)
    audits['sha256_STEP']=hashlib.sha256(result.read_bytes()).hexdigest()
    (out/'studio-dock-h28-repack-100-audit.json').write_text(json.dumps(audits,indent=2)+'\n')
    print(json.dumps(audits,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--oem-h28',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    model(a.oem_h28,a.out)
