"""Add both rear USB-C openings/occupied zones to the 386H mechanical assembly."""
import argparse, json
from pathlib import Path
import cadquery as cq
from full_contour import WALL, HEIGHT, prism, export, profile, wire
from host_placement import BOARD_TOP, layout, CPU
from cable_direct import make
from copper_core import EPS, OUTER_Z, CORE_Z, block

PORT_PITCH=76.2
PORT_Z=HEIGHT/2
PORTS={
 'J1':(-PORT_PITCH/2,'USB-C data / integrated Thunderbolt 4 candidate'),
 'J2':( PORT_PITCH/2,'USB-C EPR input, 48 V / 5 A target'),
}

def rear_slot(x,y,z,long,short,run):
    plane=cq.Plane(origin=(x,y,z), xDir=(1,0,0), normal=(0,-1,0))
    return cq.Workplane(plane).slot2D(long,short,90).extrude(-run).val()

def build(out):
    p=out/'pd6-assembly-with-host-placement.step'
    q=out/'pd6-cable-corridors-reference.step'
    make(out)
    layout(out)
    host=cq.importers.importStep(str(p)).val().Solids()
    routes=cq.importers.importStep(str(q)).val().Solids()
    expected=json.loads((out/'host-placement-check.json').read_text())['assembled_STEP_solids_after_readback']
    assert len(host)==expected and len(routes)==6
    # The upright housings enter the rear rim of the lower lid/core.
    # Reserve only the local assembly reliefs, outside all six SSD envelopes.
    reliefs=[rear_slot(x,54.9,PORT_Z,10.2,4.5,12.1) for x,_ in PORTS.values()]
    relief_mm3=[]
    for i,obj in enumerate(host):
        b=obj.BoundingBox()
        if min(abs(b.zmin-z) for z in (OUTER_Z[0],CORE_Z[0]))<1e-5 and b.xlen>115:
            cut=obj.cut(*reliefs,tol=1e-7)
            assert cut.isValid() and len(cut.Solids())==1,('relief disconnects copper',i)
            relief_mm3.append(round(obj.Volume()-cut.Volume(),3))
            host[i]=cut
    assert any(v>0 for v in relief_mm3) and len(relief_mm3)==2,relief_mm3
    shell=prism(0,0,HEIGHT).cut(prism(WALL,WALL,HEIGHT-WALL),tol=1e-7)
    ports={}
    dims={}
    for name,(x,role) in PORTS.items():
        # Nominal design volume only. Lip, chassis cut and tongue are distinct solids/voids.
        opening=rear_slot(x,58,PORT_Z,9.8,4.1,9)
        at_wall=shell.intersect(opening,tol=1e-7).Volume()
        assert at_wall>12, (name,'does not meet wall')
        shell=shell.cut(opening,tol=1e-7)
        body=rear_slot(x,55.5,PORT_Z,9.0,3.3,8.7)
        mouth=rear_slot(x,58.5,PORT_Z,8.15,2.42,7)
        model=body.cut(mouth,tol=1e-7)
        tongue=rear_slot(x,58.45,PORT_Z,6.1,.62,4.7)
        model=model.fuse(tongue,tol=1e-7)
        # Integral right-angle body extension to the same system PCB; exact contact and
        # shell stakes follow an approved supplier drawing. This is not a footprint.
        landing_xy=(x-1.55,55.55,x+1.55,58.40)
        landing=block(landing_xy,BOARD_TOP,PORT_Z-4.0)
        pcb=[s for s in host if abs(s.BoundingBox().zmax-BOARD_TOP)<1e-6]
        assert len(pcb)==1
        plane_overlap=block(landing_xy,BOARD_TOP-.1,BOARD_TOP)
        assert abs(plane_overlap.intersect(pcb[0],tol=1e-7).Volume()-plane_overlap.Volume())<EPS
        assert model.intersect(landing,tol=1e-7).Volume()>EPS
        model=model.fuse(landing,tol=1e-7)
        assert model.isValid() and len(model.Solids())==1,name
        assert abs(mouth.BoundingBox().center.z-PORT_Z)<1e-6
        assert abs(model.BoundingBox().zmin-BOARD_TOP)<1e-6
        assert model.BoundingBox().zlen>model.BoundingBox().xlen
        for obj in [*routes,*host]:
            assert model.intersect(obj,tol=1e-7).Volume()<EPS,(name,'component or route')
        ports[name]=model
        dims[name]={'role':role,'rear_position':'left' if x<0 else 'right','x_mm':x,
                    'center_Z_mm':PORT_Z,'opening_XxZ_mm':[4.1,9.8],'connector_long_axis':'Z',
                    'mount':'direct_solder_to_system_pcb', 'landing_xy_bounds_mm':landing_xy,
                    'lip_Y_mm':64.2,'nominal_beyond_127mm_envelope_each_side_mm':.7}
    assert len(shell.Solids())==1 and shell.isValid()
    assert abs(ports['J2'].BoundingBox().center.x-ports['J1'].BoundingBox().center.x-PORT_PITCH)<1e-6
    for n,s in ports.items():
        assert s.intersect(shell,tol=1e-7).Volume()<EPS,n
    for n,ss in [('pd6-case-rear-two-usbc-openings.step',[shell]),('pd6-with-386H-and-rear-usbc.step',[shell,*host,*ports.values()])]:
        rb=export(cq.Compound.makeCompound(ss),out/n)
        assert len(rb.Solids())==len(ss),n
    (out/'rear-usbc-check.json').write_text(json.dumps({
        'status':'same CAD alignment verified; connectors are mechanical envelopes, no production footprints or electrical compliance',
        'processor':CPU,'cpu_power_limit_target_W':50,
        'rear_copper_clearance_reliefs_qty':2,'copper_removed_mm3':sorted(relief_mm3),
        'case_external_mm':[127,127,50.8],'ports':dims,'rear_center_spacing_mm':PORT_PITCH,
        'vertical_centerline_mm':PORT_Z,'vertical_offset_from_PCB_top_to_USB_axis_mm':round(PORT_Z-BOARD_TOP,2),'assembled_solid_count':len(host)+len(ports)+1,
        'includes_battery':False,'wall_roof_floor_mm':WALL,
        'board_width_depth_mm':127-2*(WALL+1),'usb_harness_count':0,'usb_daughterboard_count':0,'assembled_volume_check':'no intersection with shell after opening, existing package bodies, PCB, storage copper or six cable reserve volumes',
    },indent=2)+'\n')
    plot(out)

def plot(out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch, Rectangle
    from matplotlib.font_manager import FontProperties
    reg=FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
    bold=FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc')
    fg='#183645'; bg='#f6fafb'
    f=plt.figure(figsize=(11.6,6.1),dpi=158,facecolor=bg)
    ax=f.add_axes([.07,.18,.86,.66]);ax.set(xlim=(-84,76),ylim=(-6,66),aspect='equal');ax.axis('off')
    ax.add_patch(Rectangle((-63.5,0),127,HEIGHT,facecolor='#d8e3e8',edgecolor=fg,lw=1.35))
    ax.plot([-63.5,63.5],[PORT_Z,PORT_Z],color='#70939e',linestyle='--',lw=.85)
    for i,(n,(x,_)) in enumerate(PORTS.items()):
        c=['#35779f','#a75b2d'][i]
        ax.add_patch(FancyBboxPatch((x-2.05,PORT_Z-4.9),4.1,9.8,
                     boxstyle='round,pad=0,rounding_size=2.05',fc=c,ec=fg,lw=.8))
        ax.plot([x,x],[PORT_Z+6,59],c='#70939e',lw=.7)
        ax.text(x,14,['左：USB-C 数据','右：240 W PD'][i],ha='center',fontproperties=reg,color=c,fontsize=11)
    ax.annotate('',xy=(38.1,57.5),xytext=(-38.1,57.5),arrowprops=dict(arrowstyle='<->',color=fg))
    ax.text(0,57.5,'76.2 mm（3 英寸）',ha='center',va='center',fontproperties=bold,color=fg,
            bbox=dict(fc=bg,ec='none',pad=1.5),fontsize=12)
    for z in (0,PORT_Z,HEIGHT):
        ax.plot([-74,-63.5],[z,z],c='#70939e',lw=.65)
    for a,b in [(0,PORT_Z),(PORT_Z,HEIGHT)]:
        ax.annotate('',xy=(-74,b),xytext=(-74,a),arrowprops=dict(arrowstyle='<->',color=fg))
        ax.text(-77,(a+b)/2,'25.4 mm',rotation=90,ha='center',va='center',fontsize=10,color=fg)
    f.text(.08,.915,'386H 六盘版 · 后面板双竖向 USB-C',fontproperties=bold,color=fg,fontsize=23)
    f.text(.08,.093,'开口长边竖直，两口对齐半高；开孔名义宽 4.1 × 高 9.8 mm。',fontproperties=reg,color=fg,fontsize=11)
    f.text(.08,.052,'外壳 3 mm；接口中心离主板 6.8 mm，竖立直焊结构占位，无小板或 USB 线束。',fontproperties=reg,color=fg,fontsize=10)
    f.savefig(out/'PD6-386H-后面板双USB-C.png',facecolor=bg)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    build(a.out)
