"""CAD feasibility study, 2-inch PD6 + 7 × 18650: checks geometry, not production fit."""
import argparse
from decimal import Decimal as D
from itertools import combinations
import json
from pathlib import Path
import cadquery as cq
from full_contour import prism, export
from copper_core import block, padded, EPS, WEB_Z
from cable_direct import direct_boxes, CLEAR
from rear_usbc import rear_slot

# Measured from external floor; sheet glue and top TIM are proposed budgets.
LAYERS=[
 ('floor',D('3')), ('floor_gap',D('1')), ('battery',D('20')),
 ('battery_side_PET',D('.1')), ('backside_copper',D('1')), ('PCB_side_PET',D('.1')),
 ('PCB',D('1.6')), ('components_CPU_TIM',D('3.8')), ('SSD_CPU_copper',D('3')),
 ('lower_SSD',D('6')), ('center_copper',D('2')), ('upper_SSD',D('6')),
 ('roof_dielectric_TIM',D('.2')), ('roof',D('3')),
]
TOTAL=D('50.8')
CELL_D=18.6
CELL_L=65.2
CELL_WH=10.1
RESERVE_L=69.2
RESERVE_W=20
REAR_Y=41.
PACK=[
 ('B1',-4.,-49.,'X'),('B2',-16.,-29.,'X'),('B3',-16.,-9.,'X'),
 ('B4',-16.,11.,'X'),('B5',-16.,31.,'X'),('B6',28.9,.9,'Y'),('B7',48.9,.9,'Y')]
BMS_BOX=(-40.,44.,40.,57.)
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
    a,b=(RESERVE_L/2,RESERVE_W/2) if o=='X' else (RESERVE_W/2,RESERVE_L/2)
    return (x-a,y-b,x+a,y+b)

def cylinder(x,y,o,z):
    r,l=CELL_D/2,CELL_L
    if o=='X':
        return cq.Solid.makeCylinder(r,l,cq.Vector(x-l/2,y,z),cq.Vector(1,0,0))
    return cq.Solid.makeCylinder(r,l,cq.Vector(x,y-l/2,z),cq.Vector(0,1,0))

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    Z=z_stack()
    L,H=Z['battery']
    bay=prism(4,L,H).cut(block((-64,REAR_Y,64,64),L-.01,H+.01),tol=1e-7)
    bms=block(BMS_BOX,L,12)
    inside=prism(3,3,47.8)
    assert bms.cut(inside,tol=1e-7).Volume()<EPS
    keeps={}; cells={}; coords={}
    for name,x,y,o in PACK:
        xy=box_rect(x,y,o); k=block(xy,L,H); cell=cylinder(x,y,o,(L+H)/2)
        assert k.cut(bay,tol=1e-7).Volume()<EPS,(name,'outside G4 bay')
        assert k.intersect(bms,tol=1e-7).Volume()<EPS,(name,'BMS')
        assert cell.cut(k,tol=1e-7).Volume()<EPS
        coords[name]={'x_mm':x,'y_mm':y,'axis':o,'keep_out_xy_mm':xy}
        keeps[name]=k; cells[name]=cell
    for (a,v),(b,w) in combinations(keeps.items(),2):
        assert v.intersect(w,tol=1e-7).Volume()<EPS,(a,b)
    shelf=prism(4,*Z['backside_copper'])
    assert all(shelf.intersect(s,tol=1e-7).Volume()<EPS for s in cells.values())

    shell=prism(0,0,float(TOTAL)).cut(inside,tol=1e-7)
    # Real panel opening and pre-commercial shell envelopes from current port plan.
    openings=[rear_slot(x,58,PORT_Z,9.8,4.1,9) for x in PORT_X]
    shell=shell.cut(*openings,tol=1e-7)
    targets=[rear_slot(x,55.5,PORT_Z,9.,3.3,8.7) for x in PORT_X]
    def relief(s):return s.cut(*(rear_slot(x,54.9,PORT_Z,10.2,4.5,12.1) for x in PORT_X),tol=1e-7)
    pcb=prism(4,*Z['PCB']); notched=relief(pcb)
    ports_conflict=[s.intersect(pcb,tol=1e-7).Volume() for s in targets]
    assert all(v>EPS for v in ports_conflict)
    copper=relief(prism(3.25,*Z['SSD_CPU_copper']))
    copper_back=relief(shelf)
    center=prism(3.25,*Z['center_copper'])
    drive_2d,socket_2d=direct_boxes()
    packs=[]
    sockets=[]
    cut=[]
    for key,(_,xy,low,high) in (drive_2d|socket_2d).items():
        highside='HIGH' in key
        shift=Z['upper_SSD' if highside else 'lower_SSD'][0]-(WEB_Z[1] if highside else WEB_Z[0]-6)
        v=block(xy,low+shift,high+shift)
        if key.startswith('disk-'):
            packs.append(v)
        else:
            sockets.append(v)
            cut.append(block(padded(xy,CLEAR),low+shift-CLEAR,high+shift+CLEAR))
    copper=copper.cut(*cut,tol=1e-7)
    center=center.cut(*cut,tol=1e-7)
    assert all(v.cut(inside,tol=1e-7).Volume()<EPS for v in sockets)
    assert all(v.intersect(q,tol=1e-7).Volume()<EPS for v in sockets for q in (copper,center,notched,copper_back))
    assert len(packs)==6 and len(sockets)==6
    # Nominal drive-body boxes exclude sockets, harnesses and the retention solution.
    assert all(p.cut(inside,tol=1e-7).Volume()<EPS for p in packs)
    assert all(first.intersect(second,tol=1e-7).Volume()<EPS
               for first,second in combinations([*cells.values(),bms,notched,copper_back,copper,center,*packs],2))
    assert all(t.intersect(s,tol=1e-7).Volume()<EPS for t in targets for s in (notched,copper_back,copper))
    assert all(s.isValid() for s in (shell,notched,copper_back,copper,center))
    # No connector body in output: sockets are unselected; this model only shows apertures and reliefs.
    shape=cq.Compound.makeCompound([shell,notched,copper_back,copper,center,*packs,*sockets,*cells.values(),bms])
    result=export(shape,out/'PD6-2in-7x18650-STUDY.step')
    assert len(result.Solids())==len(shape.Solids())
    report={
       'status':'G4 geometry feasibility only; no validated battery pack, high-speed connector, machining or power',
       'battery_model_reference':'Molicel INR-18650-P28A dimensions and typical energy; no approved battery pack',
       'total_height_mm':float(TOTAL),'diameter_length_max_mm':[CELL_D,CELL_L],
       'each_keep_out_length_width_height_mm':[RESERVE_L,RESERVE_W,H-L],
       'stack_from_external_bottom_mm':Z, 'P28A_cell_count_CAD':len(cells),
       'energy_Wh_sum_nominal':round(len(cells)*CELL_WH,1),'coordinates_mm':coords,
       'BMS_reserve_xy_mm':BMS_BOX,'BMS_Z_mm':[L,12],'external_height_unchanged':True,
       'port_centers_X_mm':PORT_X,'port_center_Z_mm':PORT_Z,
       'port_center_relative_to_new_board_top_mm':round(PORT_Z-Z['PCB'][1],3),
       'new_board_top_mm':Z['PCB'][1],'old_board_top_mm':18.6,
       'port_solid_intersection_without_relief_mm3':[round(v,3) for v in ports_conflict],
       'USB_C_notch_only':True,'EDSFF_socket_envelopes_only':len(sockets),'harness_included':False,'STEP_solids':len(result.Solids())
    }
    (out/'roundcell-2in-check.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--out',type=Path,required=True)
    print(json.dumps(run(a.parse_args().out),indent=2))
