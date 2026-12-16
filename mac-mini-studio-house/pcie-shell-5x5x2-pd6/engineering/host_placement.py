"""PD6 physical host placement draft. No electrical footprints, nets or layout signoff."""
import argparse
from itertools import combinations
import json
from pathlib import Path
import cadquery as cq
from full_contour import prism, export, profile, wire, WALL, Z, PCB_T, HOST_TOP
from cable_direct import make
from copper_core import block, EPS

BOARD_TOP=Z+PCB_T
# [x, y, body width, body depth, height]. Asterisk = provisional package height.
# Identifiers here are mechanical object names, not a schematic or a qualified BOM.
PLACED={
 'U1':('Core Ultra 7 265H*','CPU',(-13,-8.5,50,25,3.0),'https://www.intel.com/content/www/us/en/products/sku/241750/intel-core-ultra-7-processor-265h-24m-cache-up-to-5-30-ghz/specifications.html'),
 'U2':('LPDDR5X candidate','RAM',(-46.5,-8.5,12.4,15,1.3),'https://www.micron.com/products/memory/lpddr-components/lpddr5x/part-catalog/part-detail/mt62f4g32d8dv-023-ait-c'),
 'U3':('LPDDR5X candidate','RAM',(-29,16,12.4,15,1.3),'https://www.micron.com/products/memory/lpddr-components/lpddr5x/part-catalog/part-detail/mt62f4g32d8dv-023-ait-c'),
 'U7':('LPDDR5X candidate','RAM',(-13,16,12.4,15,1.3),'https://www.micron.com/products/memory/lpddr-components/lpddr5x/part-catalog/part-detail/mt62f4g32d8dv-023-ait-c'),
 'U8':('LPDDR5X candidate','RAM',(3,16,12.4,15,1.3),'https://www.micron.com/products/memory/lpddr-components/lpddr5x/part-catalog/part-detail/mt62f4g32d8dv-023-ait-c'),
 'U4':('TPS26750','PD',(41,43,4,4,1),'https://www.ti.com/lit/ds/symlink/tps26750.pdf'),
 'U5':('TPD4S480','PD',(42.5,50,3,3,1),'https://www.ti.com/product/TPD4S480/part-details/TPD4S480RUKR'),
 'U6':('BQ25756','PD',(34,34,6,5,1),'https://www.ti.com/lit/ds/symlink/bq25756.pdf'),
}
# These areas are reserved on the board, not introduced into STEP as actual packages.
REGIONS={
 'CPU VRM':(-49,-46,12,-25),
 'EPR FILTER / MAIN DC-DC':(19,-21,51,8),
 'DC IN / PACK POWER PATH':(20,11,51,22),
 'REAR LEFT USB-C DATA':(-44,54,-32,58),
 'REAR RIGHT USB-C EPR':(32,54,44,58),
 'DATA I/O AT REAR':(-19,48,27,57),
 'REFCLK / RESET':(-3,29,14,43),
 'EC / FLASH':(-52,9,-39,24),
}
for d,name in [(-1,'L'),(1,'R')]:
    for i,y in enumerate((-32.7,0,32.7),1):
        x0,x1=sorted((d*54,d*58))
        REGIONS[f'{name}{i} DRIVE CABLE LANDING']=(x0,y-4,x1,y+4)

def layout(out):
    out.mkdir(parents=True,exist_ok=True)
    board=prism(WALL+1,Z,BOARD_TOP)
    allowed=prism(WALL+1,BOARD_TOP,HOST_TOP)
    base=cq.importers.importStep(str(out/'pd6-one-pcb-cabled-assembly.step')).val().Solids()
    wires=cq.importers.importStep(str(out/'pd6-cable-corridors-reference.step')).val().Solids()
    assert len(base)==16 and len(wires)==6
    bodies={}
    for ref,(n,k,(x,y,w,l,h),source) in PLACED.items():
        s=block((x-w/2,y-l/2,x+w/2,y+l/2),BOARD_TOP,BOARD_TOP+h)
        assert s.cut(allowed,tol=1e-7).Volume()<EPS,(ref,'board envelope')
        for o in [*base,*wires,*bodies.values()]:
            assert s.intersect(o,tol=1e-7).Volume()<EPS,(ref,'collision')
        bodies[ref]=s
    # Intentional service landings are geometrically reserved but have no footprint yet.
    reserves={}
    for name,xy in REGIONS.items():
        shape=block(xy,BOARD_TOP,BOARD_TOP+.1)
        assert shape.cut(allowed,tol=1e-7).Volume()<EPS,(name,'board outline')
        assert all(shape.intersect(s,tol=1e-7).Volume()<EPS for s in bodies.values()),name
        reserves[name]=shape
    for (n,a),(m,b) in combinations(reserves.items(),2):
        assert a.intersect(b,tol=1e-7).Volume()<EPS,(n,m)
    for filename,parts in [('pd6-host-placement.step',[board,*bodies.values()]),('pd6-assembly-with-host-placement.step',[*base,*bodies.values()])]:
        res=export(cq.Compound.makeCompound(parts),out/filename)
        assert len(res.Solids())==len(parts)
    outline=wire(profile(WALL+1),0)
    boundary=[(p.x,p.y) for p in outline.positions([i/240 for i in range(240)])]
    draw_kicad(out,boundary)
    draw_preview(out,boundary)
    (out/'host-placement-check.json').write_text(json.dumps({
        'status':'mechanical placement candidate; no schematic, nets, qualified pinmap or power validation',
        'base_assembly_solids':len(base),'mounted_package_envelopes':len(bodies),
        'assembled_STEP_solids_after_readback':len(base)+len(bodies),
        'lpddr5x_package_candidate_qty':4,'candidate_bus_width_bits':128,'candidate_capacity_GiB':64,
        'CPU_memory_topology_and_training_verified':False,
        'cpu_package_board_power_target_W':50,'pcb_max_height_mm':HOST_TOP-Z,'actual_draft_highest_point_mm':max(s.BoundingBox().zmax for s in bodies.values()),
        'package_xywhh_and_sources':PLACED,'reserved_regions_xyxy_mm':REGIONS,
        'battery_capacity_design_target_Wh_min':100,'battery_pack_fit_verified':False,
    },indent=2)+'\n')

def draw_kicad(out,edge):
    def pos(x,y):return f'{x+90:.5f} {85-y:.5f}'
    s=['(kicad_pcb (version 20240108) (generator pd6_mech_placement)',
       '(general (thickness 1.6)) (paper "A4")',
       '(layers (0 "F.Cu" signal) (31 "B.Cu" signal) (37 "F.SilkS" user) (44 "Edge.Cuts" user) (49 "F.Fab" user) (45 "Margin" user))',
       '(setup (pad_to_mask_clearance 0))']
    for (x,y),(X,Y) in zip(edge,edge[1:]+edge[:1]):
        s.append(f'(gr_line (start {pos(x,y)}) (end {pos(X,Y)}) (stroke (width 0.05) (type default)) (layer "Edge.Cuts"))')
    def rect(x,y,X,Y,layer):
        s.append(f'(gr_rect (start {pos(x,y)}) (end {pos(X,Y)}) (stroke (width 0.15) (type default)) (fill none) (layer "{layer}"))')
    def txt(t,x,y,layer,size):
        s.append(f'(gr_text "{t}" (at {pos(x,y)} 0) (layer "{layer}") (effects (font (size {size} {size}) (thickness 0.14))))')
    for ref,(n,k,(x,y,w,l,h),url) in PLACED.items():
        rect(x-w/2,y+l/2,x+w/2,y-l/2,'F.Fab')
        txt(ref+' '+n,x,y,'F.Fab',.8)
    for n,(x,y,X,Y) in REGIONS.items():
        rect(x,Y,X,y,'Margin');txt(n,(x+X)/2,(y+Y)/2,'Margin',.66)
    txt('MECHANICAL PLACEMENT ONLY - NO COPPER OR PADS',0,63,'F.Fab',1.05)
    (out/'PD6-host-mechanical.kicad_pcb').write_text('\n'.join(s+[')'])+'\n')

def draw_preview(out,edge):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, Rectangle
    C={'CPU':'#5274a7','RAM':'#72488b','PD':'#ad642e'}
    fig,ax=plt.subplots(figsize=(8.8,8.4),dpi=155)
    fig.subplots_adjust(top=.86,bottom=.13)
    ax.add_patch(Polygon(edge,facecolor='#eaf2ef',edgecolor='#1a4e3d',lw=2))
    for n,(x,y,X,Y) in REGIONS.items():
        ax.add_patch(Rectangle((x,y),X-x,Y-y,fill=False,ec='#58706a',ls='--',lw=.7))
        label=n.replace(' DRIVE CABLE LANDING','').replace(' / ',' /\n')
        ax.text((x+X)/2,(y+Y)/2,label,ha='center',va='center',fontsize=7,color='#375a50')
    for ref,(n,k,(x,y,w,l,h),url) in PLACED.items():
        ax.add_patch(Rectangle((x-w/2,y-l/2),w,l,facecolor=C[k],edgecolor='none'))
        if k=='PD':
            offsets={'U4':(46,38),'U5':(24,45),'U6':(36,29)}
            ax.annotate(n,(x,y),xytext=offsets[ref],fontsize=7,arrowprops={'arrowstyle':'-','lw':.55})
        else:
            ax.text(x,y,ref+'\n'+('265H' if k=='CPU' else 'LPDDR5X'),ha='center',va='center',fontsize=8,color='white')
    ax.set(xlim=(-65,65),ylim=(-65,65),aspect='equal');ax.axis('off')
    fig.text(.11,.935,'PD6  |  265H motherboard placement',fontsize=22,weight='bold',color='#204049')
    fig.text(.11,.891,'Four LPDDR5X x32 candidates · G4 full outline · no switch or daughterboard',fontsize=10,color='#375a50')
    fig.text(.11,.068,'Solid: package bodies   Dashed: allocated but unselected functions',fontsize=10,color='#375a50')
    fig.text(.11,.044,'Mechanical only. CPU height provisional. No netlist, routing or fabrication release.',fontsize=9,color='#4e5d59')
    fig.savefig(out/'PD6-host-placement.png',facecolor='white')

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--out',type=Path,required=True)
    a=a.parse_args()
    make(a.out)
    layout(a.out)
