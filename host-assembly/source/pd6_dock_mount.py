"""Storage Mini package, port, cell and layer dimensions shared by CAD studies."""
from decimal import Decimal as D

import cadquery as cq

# Measured from external floor; sheet glue and top TIM are proposed budgets.
LAYERS=[
 ('floor',D('3')), ('floor_structure_reserve',D('2')), ('battery',D('19')),
 ('battery_side_PET',D('.1')), ('backside_copper',D('1')), ('PCB_side_PET',D('.1')),
 ('PCB',D('1.6')), ('components_CPU_TIM',D('4.8')), ('SSD_CPU_copper',D('2')),
 ('lower_SSD',D('6')), ('center_copper',D('2')), ('upper_SSD',D('6')),
 ('roof_dielectric_TIM',D('.2')), ('roof',D('3')),
]
TOTAL=D('50.8')
CELL_D=18.6
CELL_L=65.2
CELL_WH=10.1
RESERVE_L=69.2
RESERVE_W=20
PACK=[
 ('B1',0.,-49.,'X'),('B2',0.,-29.4,'X'),('B3',0.,-9.8,'X'),
 ('B4',0.,9.8,'X'),('B5',0.,29.4,'X'),('B8',0.,49.,'X'),
 ('B6',-46.,0.,'Y'),('B7',46.,0.,'Y')]
CORNER_RECTS=[(min(a*37.5,a*51.5),min(b*37.5,b*48.5),
               max(a*37.5,a*51.5),max(b*37.5,b*48.5))
              for a,b in [(-1,-1),(1,-1),(-1,1),(1,1)]]
COLD_FOOTPRINT=(110.,110.)
PORT_X=(-38.1,38.1)
PORT_Z=25.4

def z_stack():
    pos=D(0); z={}
    for label,d in LAYERS:
        z[label]=(float(pos),float(pos+d))
        pos+=d
    assert pos==TOTAL
    return z

def box_rect(x,y,o):
    a,b=(RESERVE_L/2,9.75) if o=='X' else (RESERVE_W/2,RESERVE_L/2)
    return (x-a,y-b,x+a,y+b)

def cylinder(x,y,o,z):
    r,l=CELL_D/2,CELL_L
    if o=='X':
        return cq.Solid.makeCylinder(r,l,cq.Vector(x-l/2,y,z),cq.Vector(1,0,0))
    return cq.Solid.makeCylinder(r,l,cq.Vector(x,y-l/2,z),cq.Vector(0,1,0))
