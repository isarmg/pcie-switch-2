"""Reusable 2 mm shell primitives; final enclosure parts come from inset_cover."""
import cadquery as cq

from full_contour import HEIGHT, prism
from pd6_dock_mount import PORT_X, PORT_Z

WALL = 2.0
JOINT = HEIGHT - WALL
TOL = 1e-5


def rear_slot(x,y,z,long,short,run):
    plane=cq.Plane(origin=(x,y,z), xDir=(1,0,0), normal=(0,-1,0))
    return cq.Workplane(plane).slot2D(long,short,90).extrude(-run).val()

def shell_below_joint():
    cutters = [rear_slot(x,58,PORT_Z,9.8,4.1,9) for x in PORT_X]
    body = prism(0, 0, JOINT).cut(prism(WALL, WALL, JOINT+.01), *cutters, tol=1e-7)
    assert body.isValid() and len(body.Solids()) == 1
    return body.Solids()[0]


def overlap(parts, indices):
    bounds=[s.BoundingBox() for s in parts]
    checked=0
    for i in indices:
        for j,b in enumerate(bounds):
            if i==j: continue
            a=bounds[i]
            if not all(min(getattr(a,d+'max'),getattr(b,d+'max')) - max(getattr(a,d+'min'),getattr(b,d+'min')) > TOL for d in 'xyz'):
                continue
            checked+=1
            vol=parts[i].intersect(parts[j],tol=1e-7).Volume()
            assert vol < TOL, ('enclosure overlap',i,j,vol)
    return checked
