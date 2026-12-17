"""Replace naked reference cards and consolidate inter-chamber copper geometry."""
import argparse
import json
from pathlib import Path

import cadquery as cq
from battery_host_check import LABELS, read
from full_contour import HEIGHT, export
from interior_detail import WIDTH, PCB, reference_pcb
from ssd_cover import write_assembly
from inset_cover import check

TOL=1e-4
# Micron 7450 SSD Series tech product specification, p13 Fig.6.
# Digitized orthographic component outlines; not factory CAD. Heights below
# are conservative CAE envelope heights, not measured package dimensions.
TOP=[
(32.17,38.96,19.94,26.91),(27.37,40.76,2.39,12.36),
(47.35,53.55,3.79,9.37),(54.15,58.54,3.39,9.37),
(64.34,70.29,3.39,10.37),(70.37,76.32,3.39,10.17),
(96.30,104.30,15.95,21.33),(96.90,101.10,10.97,14.75)]
BOTTOM=[
(8.79,25.57,7.97,24.92),(27.37,40.76,2.39,12.16),
(44.16,56.74,11.96,30.30),(56.94,69.53,11.96,30.30),
(70.33,82.92,11.96,30.30),(83.12,95.71,11.96,30.30),
(76.32,84.32,1.40,6.18),(76.32,84.32,6.38,11.56),
(47.35,53.55,4.19,9.77),(54.15,58.54,3.99,9.77)]
HEIGHT_GAUGE=2.10


def populated():
    parts=[reference_pcb()]
    for side,rects in [('top',TOP),('bottom',BOTTOM)]:
        z=PCB/2 if side=='top' else -PCB/2-HEIGHT_GAUGE
        for a,b,c,d in rects:
            parts.append(cq.Solid.makeBox(b-a,d-c,HEIGHT_GAUGE,cq.Vector(a,c,z)))
    assert len(parts)==19
    # A single STEP entity per drive in the system layout, plus a detail STEP
    # that keeps PCB and its main modeled components individually selectable.
    fused=parts[0].fuse(*parts[1:],tol=1e-7).clean()
    assert fused.isValid() and len(fused.Solids())==1
    assert abs(fused.BoundingBox().zlen-(PCB+2*HEIGHT_GAUGE))<TOL
    assert fused.BoundingBox().zlen<5.9
    return fused.Solids()[0],parts


def place(ref,prev):
    b=prev.BoundingBox()
    assert abs(b.zlen-PCB)<TOL and abs(b.ylen-WIDTH)<TOL and abs(b.xlen-111.49)<TOL
    side=1 if b.center.x<0 else -1
    local=ref.translate((0,-WIDTH/2,0))
    if side==1: local=local.rotate((0,0,0),(0,0,1),180)
    return local.translate((b.xmax if side==1 else b.xmin,b.center.y,b.center.z))


def intersects_bbox(a,b):
    return all(min(getattr(a,d+'max'),getattr(b,d+'max'))-
               max(getattr(a,d+'min'),getattr(b,d+'min'))>TOL for d in 'xyz')


def verify(parts,disk_ids,connector_ids,middle_id):
    bounds=[p.BoundingBox() for p in parts]
    permitted=set(zip(disk_ids,connector_ids))
    checked=0
    for i in [middle_id,*disk_ids]:
        for j,p in enumerate(parts):
            if j==i or not intersects_bbox(bounds[i],bounds[j]):continue
            ov=parts[i].intersect(p,tol=1e-7).Volume();checked+=1
            if (i,j) in permitted:
                assert abs(ov-105.1252375)<.001,(i,j,ov)
            else:
                assert ov<TOL,(i,j,ov)
    assert all(abs(bounds[i].zlen-5.77)<TOL for i in disk_ids)
    assert all(b.isValid() and len(b.Solids())==1 for b in [parts[middle_id],*map(parts.__getitem__,disk_ids)])
    return checked


def run(source,out):
    parts=read(source)
    assert len(parts)==52
    old_mid=parts[5]
    expected=old_mid.Volume()+parts[6].Volume()+parts[7].Volume()
    fused=old_mid.fuse(*parts[6:8],tol=1e-7).clean()
    assert fused.isValid() and len(fused.Solids())==1
    assert abs(fused.Volume()-expected)<.05
    # Preserve independent lower sealed vapor chamber (index 4) and the
    # original roof copper parts (old 8 and 9). Fuse only inter-plate bridges.
    parts[5]=fused.Solids()[0]
    disk,detail=populated()
    for i in range(10,16): parts[i]=place(disk,parts[i])
    labels={**LABELS,5:'Middle vapor chamber and integral inter-plate copper'}
    for i in range(10,16):
        labels[i]=(LABELS[i].replace('PCB','')+'Micron 7450 mechanical reference')
    keep=[i for i in range(52) if i not in (6,7)]
    tags={i:labels[o] for i,o in enumerate(keep) if o in labels}
    final=[parts[i] for i in keep]
    out.mkdir(parents=True,exist_ok=True)
    u,d=out/'storage-mini-upright.stp',out/'storage-mini-ssd-down.stp'
    write_assembly(final,u,tags)
    write_assembly([p.rotate((0,0,0),(0,1,0),180).translate((0,0,HEIGHT)) for p in final],d,tags)
    ud,dd=read(u),read(d)
    assert len(ud)==len(dd)==50
    disks=[keep.index(i) for i in range(10,16)]
    sockets=[keep.index(i) for i in range(16,22)]
    checked=[verify(x,disks,sockets,5) for x in (ud,dd)]
    export(fused,out/'storage-mini-middle-vapor-chamber-copper.stp')
    disk_model=cq.Assembly(name='Micron 7450 5.9 mm mechanical reference')
    for i,p in enumerate(detail):
        disk_model.add(p,name=('E1.S PCB' if i==0 else f'Fig 6 package envelope {i:02d}'))
    ref=out/'micron-7450-e1s-mechanical-reference.stp'
    disk_model.export(str(ref),exportType='STEP')
    assert len(read(ref))==19
    report={'drive_reference':'Micron 7450 PRO E1.S 5.9 mm; Gen4 reference geometry, not a selected Gen5 drive',
            'pcb_mm':PCB,'full_ssd_reference_mm':5.77,'bay_mm':6,
            'component_footprints_per_drive':[len(TOP),len(BOTTOM)],
            'component_height_basis':'conservative 2.10 mm per side; no manufacturer package heights',
            'both_step_reopened_solid_counts':[len(ud),len(dd)],
            'disk_and_middle_chamber_collision_tests':checked,
            'inter_vapor_chamber_copper_blocks_integrated_into_middle':2,
            'middle_copper_subassembly_solid_count':1,'separate_lower_vapor_chamber':True,
            'storage_socket_and_mainboard_links_designed':False}
    (out/'storage-stack-check.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    run(a.source,a.out)
