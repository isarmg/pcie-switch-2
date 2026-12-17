"""CAD feasibility study, 2-inch PD6 + 8 × 18650 dock-mounted: checks geometry, not production fit."""
import argparse
from decimal import Decimal as D
from itertools import combinations
import sys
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

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    Z=z_stack()
    L,H=Z['battery']
    bay=prism(4,L,H)
    bms=[block(b,L,L+8) for b in CORNER_RECTS]
    inside=prism(3,3,47.8)
    keeps={}; cells={}; coords={}
    for name,x,y,o in PACK:
        xy=box_rect(x,y,o); k=block(xy,L,H); cell=cylinder(x,y,o,(L+H)/2)
        assert k.cut(bay,tol=1e-7).Volume()<EPS,(name,'outside G4 bay')
        assert cell.cut(k,tol=1e-7).Volume()<EPS
        coords[name]={'x_mm':x,'y_mm':y,'axis':o,'keep_out_xy_mm':xy}
        keeps[name]=k; cells[name]=cell
    for aa,bb in combinations([*keeps.values(),*bms],2):
        assert aa.intersect(bb,tol=1e-7).Volume()<EPS
    assert all(card.cut(bay,tol=1e-7).Volume()<EPS for card in bms)
    shelf=prism(4,*Z['backside_copper'])
    assert all(shelf.intersect(s,tol=1e-7).Volume()<EPS for s in cells.values())

    shell=prism(0,0,float(TOTAL)).cut(inside,tol=1e-7)
    # Real panel opening and pre-commercial shell envelopes from current port plan.
    openings=[rear_slot(x,58,PORT_Z,9.8,4.1,9) for x in PORT_X]
    shell=shell.cut(*openings,tol=1e-7)
    targets=[rear_slot(x,55.5,PORT_Z,9.,3.3,8.7) for x in PORT_X]
    def relief(s):return s.cut(*(rear_slot(x,54.9,PORT_Z,10.2,4.5,12.1) for x in PORT_X),tol=1e-7)
    assert all(a.intersect(t,tol=1e-7).Volume()<EPS for a in [*keeps.values(),*bms] for t in targets)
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
    def full_depth_outline(z0,z1):
        # Factory outline cutouts only: do not machine a finished sealed chamber.
        clips=[block(padded(tuple(xy),CLEAR),z0-.1,z1+.1)
               for _,xy,_,_ in socket_2d.values()]
        clips.extend(block((x-3.5,48,x+3.5,64),z0-.1,z1+.1) for x in PORT_X)
        v=prism(3.25,z0,z1).cut(*clips,tol=1e-7).clean()
        assert v.isValid() and len(v.Solids())==1
        return v
    copper=full_depth_outline(*Z['SSD_CPU_copper'])
    center=full_depth_outline(*Z['center_copper'])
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
    collectors=[]; upper_fill=[]
    # Solid dry-side heat collectors touch chamber faces but do not pierce
    # the pressure envelope; the rectangular pads are a contact study only.
    for sy in (-1,1):
        a,b=sorted((sy*51.5,sy*57))
        for low,high in [(Z['SSD_CPU_copper'][1],Z['center_copper'][0]),
                         (Z['center_copper'][1],Z['roof'][0])]:
            c0=block((-20,a,20,b),low,high)
            assert c0.cut(inside,tol=1e-7).Volume()<EPS
            assert all(c0.intersect(other,tol=1e-7).Volume()<EPS
                       for other in (copper,center,notched,*packs,*sockets,*targets))
            collectors.append(c0)
    assert all(abs(v.BoundingBox().zlen-2)<1e-6 for v in (copper,center))
    # Full-depth lateral pull-out lanes keep the upper E1.S units installable
    # from the sides. Fusing lanes drops sub-mm residual strips, which would
    # not be serviceable metal. Upper fill replaces the two upper dry collectors.
    f0,f1=Z['upper_SSD'][0],Z['roof'][0]
    lateral_clearance=.4
    high_y=[(xy[1]-lateral_clearance,xy[3]+lateral_clearance)
            for n,(_,xy,_,_) in drive_2d.items() if 'HIGH' in n]
    lane=block((-66,min(y[0] for y in high_y),66,max(y[1] for y in high_y)),f0-.2,f1+.2)
    infill=prism(3.5,f0,f1).cut(lane,tol=1e-7).clean()
    upper_fill=list(infill.Solids())
    assert len(upper_fill)==2
    collectors=[v for v in collectors if v.BoundingBox().zmax<=Z['center_copper'][0]+1e-6]
    assert len(collectors)==2
    assert all(s.isValid() and s.cut(inside,tol=1e-7).Volume()<EPS for s in upper_fill)
    assert all(a.intersect(v,tol=1e-7).Volume()<EPS for a in upper_fill
               for v in (*packs,*sockets,*targets,notched,copper,center,*collectors))
    for solid in upper_fill:
        # Confirm nonzero planar face coupling to both chamber and lid
        assert center.translate((0,0,.01)).intersect(solid,tol=1e-7).Volume()>1
        assert shell.translate((0,0,-.01)).intersect(solid,tol=1e-7).Volume()>1

    # Import here: the carrier uses the host's shared stack and cell coordinates.
    # Avoid loading a second copy of the shared stack when launched as a script.
    if __name__ == '__main__':
        sys.modules.setdefault('pd6_dock_mount',sys.modules[__name__])
    from battery_cradle_contour import carrier_parts
    from host_placement import PLACED
    lo,hi,carrier_cells,boards,component_gauges,bms_audit=carrier_parts()
    assert len(carrier_cells)==8 and len(boards)==4
    assert all(abs(c.Volume()-g.Volume())<EPS and c.intersect(g,tol=1e-7).Volume()>c.Volume()-EPS
               for c,g in zip(cells.values(),carrier_cells)), 'battery coordinate drift'
    core=[shell,notched,copper_back,copper,center,*collectors,*upper_fill,*packs,*sockets]
    battery=[lo,hi,*carrier_cells,*boards,*component_gauges]
    for i,v in enumerate(battery):
        assert v.cut(inside,tol=1e-7).Volume()<EPS
        for j,other in enumerate(core):
            overlap=v.intersect(other,tol=1e-7).Volume()
            assert overlap<EPS,('battery/core',i,j,round(overlap,5))
    # Rear sockets are not selected or part of the STEP. Record collisions
    # with the existing mated-envelope proxy instead of altering the carrier.
    rear_clearance=[]
    for name,x,target in zip(('left','right'),PORT_X,targets):
        collisions=[]
        for part_name,v in zip(('carrier_lower','carrier_upper',
                                  *[name for name,*_ in PACK],
                                  *[f'BMS{n}' for n in range(1,5)],
                                  *[f'BMS{n}_components' for n in range(1,5)]),battery):
            inter=target.intersect(v,tol=1e-7)
            if inter.Volume()>EPS:
                b=inter.BoundingBox()
                collisions.append({'part':part_name,'overlap_mm3':round(inter.Volume(),3),
                                   'overlap_Z_mm':[round(b.zmin,3),round(b.zmax,3)]})
        rear_clearance.append({'port':name,'X_mm':x,'target_only_not_a_selected_connector':True,
                               'pass':not collisions,'interference':collisions})
    pcb_top=Z['PCB'][1]
    packages={}
    for ref,(_,_,(x,y,w,l,h),_) in PLACED.items():
        p=block((x-w/2,y-l/2,x+w/2,y+l/2),pcb_top,pcb_top+h)
        assert all(p.intersect(o,tol=1e-7).Volume()<EPS
                   for o in [*core,*targets,*battery,*packages.values()]),(ref,'package collision')
        footprint=block((x-w/2,y-l/2,x+w/2,y+l/2),pcb_top-.02,pcb_top-.01)
        assert footprint.cut(notched,tol=1e-7).Volume()<EPS,(ref,'outside PCB/rear relief')
        packages[ref]=p
    structural=[s for part in [*core,*battery,*packages.values()] for s in part.Solids()]
    assert all(v.intersect(shell,tol=1e-7).Volume()<EPS for v in structural[1:])
    up=export(cq.Compound.makeCompound(structural),out/'Storage-Mini-host.upright.study.step')
    assert len(up.Solids())==len(structural)
    assert abs(up.Volume()-sum(s.Volume() for s in structural))<.1
    assert abs(up.BoundingBox().zlen-float(TOTAL))<1e-5
    shape=cq.Compound.makeCompound(structural)
    # Lid is the dock contact face. A rigid rotation mounts E1.S side downward.
    dock=shape.rotate((0,0,0),(0,1,0),180).translate((0,0,float(TOTAL)))
    assert abs(dock.BoundingBox().zmin)<1e-5 and abs(dock.BoundingBox().zmax-float(TOTAL))<1e-5
    result=export(dock,out/'Storage-Mini-host.study.step')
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
       'carrier_solids':2,'carrier_to_original_shell_min_nominal_radial_mm':0.4,
       'carrier_to_backside_PET_nominal_mm':round(Z['battery_side_PET'][0]-hi.BoundingBox().zmax,3),
       'BMS_board_gauges':len(boards),'BMS_board_six_direction_probes':bms_audit['six_direction_probes'],
       'motherboard_package_envelope_count':len(packages),
       'motherboard_package_top_clearance_to_CPU_chamber_mm':{
           name:round(Z['SSD_CPU_copper'][0]-p.BoundingBox().zmax,3) for name,p in packages.items()},
       'rear_USB_C_battery_interference':rear_clearance,
       'physical_fit_of_real_protection_board_verified':False,
       'cpu_contact_stack_verified':False,
       'CPU_gap_note':'Geometric gap from pre-SMT package-height gauge to chamber; not compressed TIM thickness.',
       'upright_STEP_solids':len(up.Solids()),
       'upper_SSD_component_face':'faces cold lid; mount-inverted in exported CAD',
       'lower_SSD_component_face':'faces middle copper; mount-inverted in exported CAD',
       'copper_capacitor_relief':'reserved, actual SSD component mapping unavailable',
       'dual_vapor_chambers': {
           'thickness_each_mm':2.0,
           'sealed_parts':2,
           'outline':'G4 with full-depth edge exclusions; supplier needs seam land and tooling review',
           'cpu_plate_Z_mm':Z['SSD_CPU_copper'],'interSSD_plate_Z_mm':Z['center_copper'],
           'dry_face_collectors':len(collectors),
           'upper_solid_copper_infill_solids':len(upper_fill),
           'upper_solid_copper_infill_volume_mm3':round(sum(v.Volume() for v in upper_fill),2),
           'upper_solid_copper_infill_mass_g_est':round(sum(v.Volume() for v in upper_fill)*.00896,2),
           'upper_SSD_pullout_lanes':'three side-access lanes merged, no fragile strips; room for sockets and 0.4 mm nominal side clearance',
           'collector_face_area_each_mm2':220.0,
           'scope':'closed external envelopes only, no internal pressure structure, dry-out rating or manufacturing approval; no performance claims'
       },
       'dock_contact_nominal_mm':COLD_FOOTPRINT,
       'dock_contact_rotation':'Y 180deg then +50.8mm Z',
       'surface_gel':'not present; individual test windows pending isolation and temperature validation',
       'retention_and_venting':'geometric internal stops only; attachment and venting not validated','external_height_unchanged':True,
       'port_centers_X_mm':PORT_X,'port_center_Z_mm':PORT_Z,
       'port_center_relative_to_new_board_top_mm':round(PORT_Z-Z['PCB'][1],3),
       'new_board_top_mm':Z['PCB'][1],'old_board_top_mm':18.6,
       'port_solid_intersection_without_relief_mm3':[round(v,3) for v in ports_conflict],
       'USB_C_notch_only':True,'EDSFF_socket_envelopes_only':len(sockets),'harness_included':False,'STEP_solids':len(result.Solids())
    }
    (out/'pd6-dual-vapor-chambers.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--out',type=Path,required=True)
    a.add_argument('--with-vapor-chambers',action='store_true')
    args=a.parse_args()
    print(json.dumps(run(args.out),indent=2))
