"""Storage Mini dock: real solids for the dimensional gate, not a buildable chiller.
CadQuery 2.7. All coordinates in mm; X-right, Y-rear, Z-up from desktop.
"""
import argparse
import hashlib
import json
from pathlib import Path

import cadquery as cq

def box(x, y, z, X, Y, Z):
    return cq.Solid.makeBox(X-x, Y-y, Z-z, cq.Vector(x,y,z))

def cyl(radius,height,xyz,d=(1,0,0)):
    return cq.Solid.makeCylinder(radius,height,cq.Vector(*xyz),cq.Vector(*d))

def make_chassis():
    body=box(0,0,15,200,200,97).cut(box(3,3,18,197,197,98))
    openings=[box(9,10,14,78,122,19),box(87,69,14,153,190,19)]
    openings += [box(196,y,z,201,Y,Z) for y,z,Y,Z in ((3,52,63,94),(68,31,128,93),(134,31,194,93))]
    openings += [box(196,6.25,24,201,33.75,44),box(196,46.1,31.8,201,55.9,36.2)]
    openings += [cyl(3,6,(195,y,45)) for y in (46,58)]
    case=body.cut(*openings,tol=1e-7).clean()
    # 3 mm lift-off lid, central 127 mm cold plate sits flush at desk-Z100.
    cold=box(36.5,36.5,97,163.5,163.5,100)
    lid=box(0,0,97,200,200,100).cut(cold).clean()
    feet=[cyl(8,15,(x,y,0),(0,0,1)) for x in (12,188) for y in (12,188)]
    tests=[box(0,0,19,3,200,97),box(0,0,19,200,3,97),box(0,197,19,200,200,97)]
    assert all(abs(v.intersect(case).Volume()-v.Volume())<1e-5 for v in tests)
    assert abs(cold.Volume()-127*127*3)<1e-6
    return case,lid,cold,feet

def vendor_groups():
    # Mechanical fit/removal envelopes, not resolved OEM topology.
    h28_size=(149.1,122.6,81.0) # Aspen Jan 2026 page 1 (3.19-inch Z = 81).
    envelope=box(0,0,0,*h28_size)
    return envelope,h28_size

def store(out):
    out.mkdir(exist_ok=True,parents=True)
    case,lid,cold,feet=make_chassis()
    env,sz=vendor_groups()
    p=box(3,4,21,79.2,131,54.5) 
    comp=env.translate((8,140,20))
    previous=box(8,140,20,107,196,86)
    cavity=box(3,3,18,197,197,97)
    others={
      'Cooling-core packaging allowance (not selected part)':box(120,66,32,155,196,92),
      'PSU-fan mounting envelope':box(119,3,31,157,63,91),
      'Cold-fan 1 mounting envelope':box(159,68,32,197,128,92),
      'Cold-fan 2 mounting envelope':box(159,134,32,197,194,92),
      'AC connector region (not safety separation)':box(157,3.5,19,197,37,49),
      'Service connector region':box(175,42,23,197,62,49),
    }
    overlap=comp.intersect(case,tol=1e-7).Volume()
    assert overlap>0 and comp.intersect(lid,tol=1e-7).Volume()>0
    asm=cq.Assembly(name='H28 actual-dimension incompatibility in previous dock geometry')
    asm.add(case,name='Case with bottom inlets / right exhaust',color=cq.Color(.78,.79,.81))
    asm.add(lid,name='Lift-off 3 mm cover',color=cq.Color(.83,.84,.87,.3))
    asm.add(cold,name='127 mm top-contact region (light engineering placeholder)',color=cq.Color(.74,.43,.21,.55))
    asm.add(cq.Compound.makeCompound(feet),name='15 mm stand-off feet',color=cq.Color(.22,.22,.24))
    asm.add(p,name='LOP-600-48 manufacturer size',color=cq.Color(.15,.55,.25))
    for n,v in others.items(): asm.add(v,name=n,color=cq.Color(.41,.48,.59,.6))
    asm.add(previous,name='Prior undersized compressor placeholder',color=cq.Color(.85,.64,.17,.26))
    asm.add(comp,name='H28 manufacturer-size envelope at the old datum: interference witness',color=cq.Color(.88,.12,.17,.4))
    step=out/'studio-dock-h28-original-fit-check.stp'
    asm.export(str(step),exportType='STEP')
    check=cq.importers.importStep(str(step)).solids().vals()
    assert len(check)==16 and all(s.isValid() for s in check),len(check)
    d={
       'status':'Original geometry rejected; STEP intentionally shows overlap. No validated alternative assembled.',
       'outer_envelope_mm':[200,200,100],
       'prior_clear_z_mm':[18,97],
       'prior_placeholder_mm':[99,56,66],
       'Aspen_H28_mm':sz,
       'Mean_Well_LOP600_48_mm':[127,76.2,33.5],
       'Aspen_native_48V_drive_mm':[101.6,78,25.4],
       'floor_to_roof_clearance_mm':79,
       'part_only_height_margin_mm':-2,
       'at_old_datum_excess_mm':{'rear':65.6,'top_above_lid_underface':4.0,'right':0.0},
       'old_datum_intersection_with_case_mm3':round(overlap,3),
       'old_datum_intersection_with_cover_mm3':round(comp.intersect(lid).Volume(),3),
       'compressor_outside_old_internal_volume_mm3':round(comp.cut(cavity).Volume(),3),
       'overlap_with_prior_cooling_core_allowance_mm3':round(comp.intersect(others[next(iter(others))]).Volume(),3),
       'export_reopened_solids':len(check),
       'step_sha256':hashlib.sha256(step.read_bytes()).hexdigest(),
       'source_links':{
           'H28':'https://www.aspencompressor.com/_files/ugd/87858f_7bb0f0bc744344fdbc77687c7d75dcc3.pdf',
           'LOP600':'https://www.meanwell.com/Upload/PDF/YFC-LOP01_en.pdf',
           'Sanyo9GA':'https://products.sanyodenki.com/en/sanace/dc/dc-fan/9GA0624P1K03/'
       },
       'unverified':['mechanical fit of an alternative', 'finish tolerances and compressor swept movement', 'A/C mains protection', 'fan flow, condensate and condenser capacity']
    }
    (out/'studio-dock-h28-fit-check.json').write_text(json.dumps(d,indent=2)+'\n')
    print(json.dumps(d,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path)
    store(p.parse_args().out)
