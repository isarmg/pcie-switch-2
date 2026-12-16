"""CAD feasibility study, 2-inch PD6 + 8 × 18650 dock-mounted: checks geometry, not production fit."""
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
RIB_RELIEF_RAD=9.55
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

def run(out, with_bridges=False):
    out.mkdir(parents=True,exist_ok=True)
    Z=z_stack()
    L,H=Z['battery']
    bay=prism(4,L,H)
    bms=[block(b,L,L+8) for b in CORNER_RECTS]
    inside=prism(3,3,47.8)
    keeps={}; cells={}; coords={}; bores=[]
    for name,x,y,o in PACK:
        xy=box_rect(x,y,o); k=block(xy,L,H); cell=cylinder(x,y,o,(L+H)/2)
        assert k.cut(bay,tol=1e-7).Volume()<EPS,(name,'outside G4 bay')
        assert cell.cut(k,tol=1e-7).Volume()<EPS
        coords[name]={'x_mm':x,'y_mm':y,'axis':o,'keep_out_xy_mm':xy}
        keeps[name]=k; cells[name]=cell
        rad=RIB_RELIEF_RAD; z=(L+H)/2
        v,axis=(cq.Vector(x-33,y,z),cq.Vector(1,0,0)) if o=='X' else (cq.Vector(x,y-33,z),cq.Vector(0,1,0))
        bores.append(cq.Solid.makeCylinder(rad,66,v,axis))
    for aa,bb in combinations([*keeps.values(),*bms],2):
        assert aa.intersect(bb,tol=1e-7).Volume()<EPS
    assert all(card.cut(bay,tol=1e-7).Volume()<EPS for card in bms)
    # Local print stock occupies valley space only. Retention beyond these relief
    # pads, fasteners, surface finish and mounting tabs are not production geometry.
    ribs=[]
    for x in (-22,22):
        for y in (-39.2,-19.6,0.,19.6,39.2):
            blank=block((x-3,y-5,x+3,y+5),3.2,9.4)
            ribs.append(blank.cut(*bores,tol=1e-7))
    for x in (-38.5,38.5):
        for y in (-21,21):
            blank=block((x-3,y-3,x+3,y+3),3.2,9.4)
            ribs.append(blank.cut(*bores,tol=1e-7))
    assert len(ribs)==14 and all(r.isValid() and r.Volume()>1 for r in ribs)
    isolators=[block((-29,y-.125,29,y+.125),10.0,19.5)
               for y in (-39.2,-19.6,0.,19.6,39.2)]
    assert all(s.cut(inside,tol=1e-7).Volume()<EPS for s in [*ribs,*isolators])
    assert all(a.intersect(b,tol=1e-7).Volume()<EPS
               for a,b in combinations([*ribs,*isolators,*cells.values(),*bms],2))
    shelf=prism(4,*Z['backside_copper'])
    assert all(shelf.intersect(s,tol=1e-7).Volume()<EPS for s in cells.values())

    shell=prism(0,0,float(TOTAL)).cut(inside,tol=1e-7)
    # Real panel opening and pre-commercial shell envelopes from current port plan.
    openings=[rear_slot(x,58,PORT_Z,9.8,4.1,9) for x in PORT_X]
    shell=shell.cut(*openings,tol=1e-7)
    targets=[rear_slot(x,55.5,PORT_Z,9.,3.3,8.7) for x in PORT_X]
    def relief(s):return s.cut(*(rear_slot(x,54.9,PORT_Z,10.2,4.5,12.1) for x in PORT_X),tol=1e-7)
    assert all(a.intersect(t,tol=1e-7).Volume()<EPS for a in [*keeps.values(),*bms,*ribs] for t in targets)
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
               for first,second in combinations([*cells.values(),*bms,notched,copper_back,copper,center,*packs],2))
    assert all(t.intersect(s,tol=1e-7).Volume()<EPS for t in targets for s in (notched,copper_back,copper))
    assert all(s.isValid() for s in (shell,notched,copper_back,copper,center))
    # No connector body in output: sockets are unselected; this model only shows apertures and reliefs.
    bridges=[]
    if with_bridges:
        # Candidate fore/aft copper webs, out of six E1.S lateral insertion envelopes.
        z0,z1=Z['SSD_CPU_copper'][0],Z['roof'][0]
        bridges=[block((-20,bot,20,top),z0,z1) for bot,top in
                 ((-57.,-51.5),(51.5,57.))]
        # Side-edge sockets and apertures, SSDs, insulating bay and main PCB cannot be removed.
        for rail in bridges:
            assert rail.cut(inside,tol=1e-7).Volume()<EPS
            assert all(rail.intersect(b,tol=1e-7).Volume()<EPS
                       for b in (*packs,*sockets,*targets,notched,copper_back,*cells.values(),*bms))
            assert rail.intersect(copper,tol=1e-7).Volume()>100
            assert rail.intersect(center,tol=1e-7).Volume()>100
        copper=copper.fuse(center,*bridges,tol=1e-7).clean()
        assert copper.isValid() and len(copper.Solids())==1
    structural=[shell,notched,copper_back,copper,*([center] if not with_bridges else []),
                *packs,*sockets,*cells.values(),*bms,*ribs,*isolators]
    assert all(v.intersect(shell,tol=1e-7).Volume()<EPS for v in structural[1:])
    shape=cq.Compound.makeCompound(structural)
    # Lid is the dock contact face. A rigid rotation mounts E1.S side downward.
    dock=shape.rotate((0,0,0),(0,1,0),180).translate((0,0,float(TOTAL)))
    assert abs(dock.BoundingBox().zmin)<1e-5 and abs(dock.BoundingBox().zmax-float(TOTAL))<1e-5
    result=export(dock,out/('PD6-8x18650-thermal-webs.study.step' if with_bridges else 'PD6-8x18650-dock-mounted.step'))
    assert len(result.Solids())==len(shape.Solids())
    report={
       'status':'G4 geometry feasibility only; no validated battery pack, high-speed connector, machining or power',
       'battery_model_reference':'Molicel INR-18650-P28A dimensions and typical energy; no approved battery pack',
       'total_height_mm':float(TOTAL),'diameter_length_max_mm':[CELL_D,CELL_L],
       'keep_out_length_width_height_mm':{'axis_X':[RESERVE_L,19.5,H-L],'axis_Y':[RESERVE_L,RESERVE_W,H-L]},
       'stack_from_external_bottom_mm':Z, 'P28A_cell_count_CAD':len(cells),
       'energy_Wh_sum_nominal':round(len(cells)*CELL_WH,1),'coordinates_mm':coords,
        'BMS_reserve_xy_mm':CORNER_RECTS,'BMS_Z_mm':[L,L+8],
       'nominal_side_gap_mid_row_mm':1.0, 'battery_height_free_total_mm':round(H-L-CELL_D,2),
       'valley_rib_count':len(ribs),'cell_relief_radial_mm':round(RIB_RELIEF_RAD-CELL_D/2,2),
       'intercell_insulation_count':len(isolators),'insulation_nominal_width_mm':.25,
       'upper_SSD_component_face':'faces cold lid; mount-inverted in exported CAD',
       'lower_SSD_component_face':'faces middle copper; mount-inverted in exported CAD',
       'copper_capacitor_relief':'reserved, actual SSD component mapping unavailable',
       'CPU_lowerSSD_to_cold_lid': ('two connected fore/aft copper web envelopes; real TIM, clamps, machining and board pickup TBD'
           if with_bridges else 'thermal bridges need connector/drive insertion route and interface data'),
       'optional_fore_aft_webs': ({
           'count':2,'each_plan_mm':[40,5.5],'each_Z_length_mm':17.2,
           'bulk_Cu_nominal_parallel_W_per_K':round(2*390*(40*5.5e-6)/(.0172),2),
           'scope':'ideal 1D copper-only estimate, excludes source spreading, contacts and lid. Not an effective system value.'
       } if with_bridges else None),
       'dock_contact_nominal_mm':COLD_FOOTPRINT,
       'dock_contact_rotation':'Y 180deg then +50.8mm Z',
       'surface_gel':'not present; individual test windows pending isolation and temperature validation',
       'retention_and_venting':'not validated; ribs only, no end locks or routing','external_height_unchanged':True,
       'port_centers_X_mm':PORT_X,'port_center_Z_mm':PORT_Z,
       'port_center_relative_to_new_board_top_mm':round(PORT_Z-Z['PCB'][1],3),
       'new_board_top_mm':Z['PCB'][1],'old_board_top_mm':18.6,
       'port_solid_intersection_without_relief_mm3':[round(v,3) for v in ports_conflict],
       'USB_C_notch_only':True,'EDSFF_socket_envelopes_only':len(sockets),'harness_included':False,'STEP_solids':len(result.Solids())
    }
    (out/('pd6-host-thermal-webs.json' if with_bridges else 'pd6-dock-mount-layout.json')).write_text(json.dumps(report,indent=2)+'\n')
    return report

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--out',type=Path,required=True)
    a.add_argument('--with-bridges',action='store_true')
    args=a.parse_args()
    print(json.dumps(run(args.out,args.with_bridges),indent=2))
