"""Test the lower E1.S direct-solder vertical/reach budget, not a qualified receptacle."""
import argparse
import json
from pathlib import Path
import cadquery as cq
from battery_host_check import read
from e1s_cable_reserve import volume
from full_contour import export

ROWS=(-32.3,0.,32.3)
BODY=(11.10,22.33,9.55)  # X/Y drawing max; Z inferred conservative estimate.
PARAMETRIC_OFFSET=-3.75
DRIVES=(11,12,13)
OLD_SOCKETS=(17,18,19)
VC=4
PCB=2
TOL=1e-4

def check(source,out):
    a=read(source)
    assert len(a)==50
    p=a[PCB].BoundingBox()
    assert abs(p.zmax-26.8)<TOL
    d=a[DRIVES[1]].BoundingBox()
    assert abs((d.zmax+d.zmin)/2-37.6)<TOL
    assert abs(a[VC].BoundingBox().zmin-32.6)<TOL
    env0=[cq.Solid.makeBox(*BODY,cq.Vector(49.88,y-BODY[1]/2,26.8)) for y in ROWS]
    lower_sheet=a[VC].translate((0,0,PARAMETRIC_OFFSET))
    base=[(i,s) for i,s in enumerate(a) if i not in (*DRIVES,*OLD_SOCKETS,VC)]
    baseline_hits={
        'body_vs_lower_chamber_mm3':[round(volume(s,lower_sheet),4) for s in env0],
        'body_vs_case_mm3':[round(volume(s,a[0]),4) for s in env0],
    }
    cases=[]
    choices=(-.75,-1.6,-2.75)
    for dx in choices:
        stores=[a[i].translate((dx,0,PARAMETRIC_OFFSET)) for i in DRIVES]
        env=[s.translate((dx,0,0)) for s in env0]
        candidates=base+list(zip(DRIVES,stores))
        ob=[]
        for i,drive in zip(DRIVES,stores):
            ob.extend((f'drive:{i}',j,round(v,4)) for j,s in candidates if i!=j and (v:=volume(drive,s))>TOL)
        for i,s in enumerate(env):
            ob.extend((f'connector:{i}',j,round(v,4)) for j,g in candidates if j!=DRIVES[i] and (v:=volume(s,g))>TOL)
        body_overhang=round(max(s.BoundingBox().xmax for s in env)-p.xmax,4)
        cases.append(dict(drive_and_connector_dx_mm=dx,nominal_max_x_overhang_vs_pcb_mm=body_overhang,non_mating_interference=ob))
        if ob or body_overhang>0:
            continue
        cuts=[]
        for e in env:
            b=e.BoundingBox(); pad=.2
            cuts.append(cq.Solid.makeBox(b.xlen+2*pad,b.ylen+2*pad,2.4,cq.Vector(b.xmin-pad,b.ymin-pad,28.65)))
        panel=lower_sheet.cut(*cuts,tol=1e-7).clean()
        estate=[*stores,*env,panel]
        assert panel.isValid() and len(panel.Solids())==1
        assert all(volume(panel,g)<TOL for _,g in candidates)
        assert all(volume(panel,s)<TOL for s in env)
        out.mkdir(parents=True,exist_ok=True)
        asm=cq.Assembly(name='Lower direct-solder placement study')
        asm.add(a[PCB],name='Existing mechanical mainboard')
        asm.add(panel,name='Candidate factory-notched vapor chamber')
        for i in range(3):
            asm.add(stores[i],name=f'SSD mechanical reference {i+1}')
            asm.add(env[i],name=f'Filled connector envelope {i+1}')
        step=out/'lower-direct-solder-space-study.stp';asm.export(str(step),exportType='STEP');assert len(read(step))==8
        outside=[]
        for s in env:
            b=s.BoundingBox()
            projection=cq.Solid.makeBox(b.xlen,b.ylen,.1,cq.Vector(b.xmin,b.ymin,26.7))
            outside.append(round(projection.cut(a[PCB],tol=1e-7).Volume()/.1,3))
        solved=dict(dx_mm=dx,dz_mm=PARAMETRIC_OFFSET,nominal_body_overhang_x_mm=body_overhang,
                    body_rectangle_outside_actual_PCB_projection_mm2=outside,
                    recesses='Three 0.2 mm-envelope factory notches; not an instruction to cut a sealed chamber',
                    solder_pads_and_real_card_engagement_verified=False)
        break
    else:
        solved=None
        out.mkdir(parents=True,exist_ok=True)
    report=dict(catalog_seating_height_mm=7.05,
                seating_height_assumed_equal_card_center_for_spatial_study_only=True,
                old_card_center_above_board_mm=10.8,
                estimated_connector_xyz_mm=BODY,baseline_at_7p05_height_only=baseline_hits,
                variant_cases=cases,case_shell_unchanged=True,
                result=solved,direct_solder_part_finalized=False)
    (out/'lower-direct-fit-space.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();check(a.source,a.out)
