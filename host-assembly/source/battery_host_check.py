"""Inspect battery carrier clearances in reopened neutral CAD assemblies."""
import argparse
import json
from pathlib import Path

import cadquery as cq
from full_contour import HEIGHT
from ssd_cover import write_assembly

CARRIERS=(22,23)
TOL=1e-4
LABELS={2:'Mainboard mechanical PCB',3:'Mainboard copper backing',4:'CPU SSD vapor chamber',
        5:'Inter-SSD vapor chamber',22:'Battery carrier lower',23:'Battery carrier upper'}
for i,y in enumerate((-32.3,0,32.3)):
    for d,name in ((0,'upper'),(3,'lower')):
        LABELS[10+i+d]=f'E1.S {name} PCB {y:+.1f}'
        LABELS[16+i+d]=f'E1.S {name} socket envelope {y:+.1f}'
for i,name in enumerate(('B1','B2','B3','B4','B5','B8','B6','B7')):
    LABELS[24+i]=f'Battery {name}'
for i in range(4):
    LABELS[32+i]=f'Protection PCB {i+1}'


def read(path):
    shape=cq.importers.importStep(str(path)).val()
    assert shape.isValid()
    return shape.Solids()


def audit(parts, carrier_span=120.2):
    assert len(parts)==52
    bounds=[s.BoundingBox() for s in parts]
    assert all(abs(bounds[i].xlen-carrier_span)<TOL and abs(bounds[i].ylen-carrier_span)<TOL for i in CARRIERS)
    pairs={(min(i,j),max(i,j)) for i in CARRIERS for j in range(len(parts)) if j!=i}
    result={}
    for i,j in sorted(pairs):
        a,b=bounds[i],bounds[j]
        if any(min(getattr(a,k+'max'),getattr(b,k+'max'))-max(getattr(a,k+'min'),getattr(b,k+'min'))<TOL for k in 'xyz'):
            continue
        result[f'{i}:{j}']=parts[i].intersect(parts[j],tol=1e-7).Volume()
    return {'carrier_pairs':len(pairs),'exact_boolean_checks':len(result),
            'maximum_overlap_mm3':max(result.values(),default=0),
            'positive_overlap_mm3':{k:v for k,v in result.items() if v>TOL}}


def run(source,holder,out):
    parts=read(source)
    before=audit(parts)
    halves=sorted(read(holder),key=lambda s:s.BoundingBox().zmax)
    assert len(halves)==2 and halves[0].BoundingBox().zmax<halves[1].BoundingBox().zmax
    for i,s in zip(CARRIERS,halves):
        parts[i]=s
    native=audit(parts)
    assert not native['positive_overlap_mm3'], native
    out.mkdir(parents=True,exist_ok=True)
    upright=out/'storage-mini-upright.stp'
    inverted=out/'storage-mini-ssd-down.stp'
    write_assembly(parts,upright,LABELS)
    write_assembly([p.rotate((0,0,0),(0,1,0),180).translate((0,0,HEIGHT)) for p in parts],inverted,LABELS)
    upright_audit=audit(read(upright))
    inverted_audit=audit(read(inverted))
    assert not upright_audit['positive_overlap_mm3'] and not inverted_audit['positive_overlap_mm3']
    report={'previous_upright':before,'new_upright_reopened':upright_audit,'new_ssd_down_reopened':inverted_audit}
    (out/'battery-host-clearance.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('holder',type=Path)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    run(a.source,a.holder,a.out)
