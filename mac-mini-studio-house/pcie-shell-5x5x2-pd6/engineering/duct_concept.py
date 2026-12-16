"""PD6 dock envelope and split air paths. CAD study, not CFD/production."""
import cadquery as c
from itertools import combinations
from pathlib import Path

def b(x,y,z,X,Y,Z):
    return c.Solid.makeBox(X-x,Y-y,Z-z,c.Vector(x,y,z))
# Front y=0, right exhaust x=200, desk z=0, external base bottom z=15.
body=b(0,0,15,200,200,100)
inner=b(3,3,18,197,197,97)
psu=b(3,4,21,79.2,131,54.5)
compressor=b(8,140,20,107,196,86) # provisional unqualified horizontal envelope
core=b(120,66,32,155,196,92)
fans=[b(159,y,32,197,y+60,92) for y in (3,68,134)]
# Continuous dogleg partition; final outlet mouths must each seal to their fan.
p1=b(3,135,18,87,137,97)
p2=b(85,63,18,87,137,97)
p3=b(85,63,18,197,65,97)
# Screen/window envelopes; separate removable filter sections rather than shared recirculation plenum.
ingress=[b(9,10,14,78,122,19),b(87,69,14,153,190,19)]
exhaust=[b(196,y,31,201,y+60,93) for y in (3,68,134)]
shell=body.cut(inner,*ingress,*exhaust)
pieces=[psu,compressor,core,*fans]
assert all(inner.intersect(a).Volume()>=a.Volume()-1e-5 for a in pieces)
assert all(a.intersect(v).Volume()<1e-6 for a,v in combinations(pieces,2))
assert all(a.intersect(v).Volume()<1e-6 for a in pieces for v in (p1,p2,p3))
parts=[shell,*pieces,p1.fuse(p2,p3)]
path=Path(__file__).parent/'PD6-dock-duct-layout-concept.step'
c.exporters.export(c.Compound.makeCompound(parts),str(path))
assert len(c.importers.importStep(str(path)).solids().vals())==8
print('8 solid STEP reopened; all numbered equipment envelopes clear baffles and each other')
