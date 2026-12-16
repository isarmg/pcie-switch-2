"""Right-only vertical-panel dock layout. CAD keepouts, not airflow or mains certification."""
from itertools import combinations
from pathlib import Path
import json
import cadquery as cq
def box(x,y,z,X,Y,Z):
    return cq.Solid.makeBox(X-x,Y-y,Z-z,cq.Vector(x,y,z))
def bore(y,z,r):
    return cq.Solid.makeCylinder(r,6,cq.Vector(195,y,z),cq.Vector(1,0,0))
def volume(s):return s.Volume()
eps=1e-6
# Desk origin, front y=0 and right panel x=200; top of hidden intake gap z=15.
outer=box(0,0,15,200,200,100);inner=box(3,3,18,197,197,97)
inlets=[box(9,10,14,78,122,19),box(87,69,14,153,190,19)]
exits=[(3,52,63,94),(68,31,128,93),(134,31,194,93)]
outlets=[box(196,y,z,201,Y,Z) for y,z,Y,Z in exits]
ac_cut=box(196,6.25,24,201,33.75,44) # nominal 27.5 x 20, no corner radius/tolerance fabrication
pd_cut=box(196,46.1,31.8,201,55.9,36.2)
buttons=[(46,45),(58,45)]
controls=[bore(y,z,3) for y,z in buttons]
for a,v in combinations(outlets+[ac_cut,pd_cut,*controls],2):
    assert volume(a.intersect(v))<eps
shell=outer.cut(inner,*inlets,*outlets,ac_cut,pd_cut,*controls,tol=1e-7).clean()
for probe in [box(0,0,19,3,200,97),box(0,0,19,200,3,97),box(0,197,19,200,200,97)]:
    assert abs(volume(shell.intersect(probe))-volume(probe))<eps
psu=box(3,4,21,79.2,131,54.5)
compressor=box(8,140,20,107,196,86)
core=box(120,66,32,155,196,92)
fans=[box(119,3,31,157,63,91),box(159,68,32,197,128,92),box(159,134,32,197,194,92)]
ac_cage=box(157,3.5,19,197,37,49)
low_voltage=box(175,42,23,197,62,49)
rails=[box(3,135,18,87,137,97),box(85,63,18,87,137,97),box(85,63,18,197,65,97)]
separator=rails[0].fuse(*rails[1:]).clean()
divider=box(157,37,19,197,40,49)
boxes=[psu,compressor,core,*fans,ac_cage,low_voltage,separator,divider]
assert all(v.cut(inner,tol=1e-7).Volume()<eps for v in boxes)
assert all(a.intersect(b,tol=1e-7).Volume()<eps for a,b in combinations(boxes,2))
# Genuinely shrunk PSU outlet: report ideal speed, not measured P-Q.
A=[(Y-y)*(Z-z) for y,z,Y,Z in exits]
assert A==[2520,3720,3720]
air_cfm=[23,30,30]
vel=[round(q*0.00047194745/(x*1e-6),2) for q,x in zip(air_cfm,A)]
f=Path(__file__).parent/'PD6-dock-right-service.study.step'
cad=cq.Compound.makeCompound([shell,*boxes])
cq.exporters.export(cad,str(f))
n=len(cq.importers.importStep(str(f)).solids().vals())
assert n==len(cad.Solids())
report=dict(solids=n,face_openings=exits,blind_vertical_faces=['front','left','rear'],
   C14_opening_yz_mm=[6.25,24,33.75,44],PD_opening_yz_mm=[46.1,31.8,55.9,36.2],
   button_centres_yz_mm=buttons, exhaust_gross_mm2=A, airflow_target_CFM=air_cfm,
   gross_speed_m_s=vel, at_65_percent_free_m_s=[round(v/.65,2) for v in vel],
   not_verified=['rated inlet clearance incl. mated terminals and PE', 'EMC', 'fan P-Q',
     'curved PSU outlet/liner geometry and cable loom', 'actual compressor or refrigerant loop'])
f.with_name('pd6-dock-right-service.json').write_text(json.dumps(report,indent=2)+'\n')
print(report)
