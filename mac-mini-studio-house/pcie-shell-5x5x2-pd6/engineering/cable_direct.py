"""One system PCB, six cable receptacle feasibility envelopes, no side/riser PCBs."""
import argparse
from itertools import combinations
import hashlib
import json
from pathlib import Path
import cadquery as cq
from staggered_vertical import boxes, gross_space, FACE, ASSUMED_ENGAGEMENT, CLEAR, CARD_DATUM_OFFSET
from copper_core import blank, block, OUTER_Z, CORE_Z, WEB_Z, EPS
from full_contour import prism, profile, wire, export, WALL, Z, PCB_T

CABLE_WIDTH=7.0  # channel allocation, NOT an approved cable
CABLE_X=(59.10,60.45)
CABLE_Z0=Z+PCB_T
DISK_Z=((CORE_Z[0],WEB_Z[0]),(WEB_Z[1],CORE_Z[1]))
DEVICE_H=DISK_Z[0][1]-DISK_Z[0][0]
AXES=tuple((lo+hi)/2 for lo,hi in DISK_Z)
STACK_H=OUTER_Z[1]-OUTER_Z[0]

def check_alignment(drives,housings):
    assert len(drives)==len(housings)==6
    rows={-1:[],1:[]}
    for name,(_,xy,lo,hi) in drives.items():
        side=-1 if 'LEFT' in name else 1
        _,socket,sz0,sz1=housings['socket-'+name[5:]]
        y=(xy[1]+xy[3])/2
        axis=(lo+hi)/2
        assert hi-lo==DEVICE_H
        assert axis==(sz0+sz1)/2==AXES[side<0]
        assert abs((socket[1]+socket[3])/2+side*CARD_DATUM_OFFSET-y)<EPS
        rows[side].append(y)
    assert sorted(rows[-1])==sorted(rows[1])
    assert AXES[1]-AXES[0]==8 and STACK_H==18
    return sorted(rows[-1])

def make(out):
    out.mkdir(parents=True, exist_ok=True)
    cavity=gross_space()
    original=boxes(device_h=DEVICE_H,row_y_bias=0)
    drives={n:s for n,s in original.items() if s[0]=='disk'}
    housings={n:s for n,s in original.items() if s[0]=='socket'}
    rows=check_alignment(drives,housings)
    main=prism(WALL+1,Z,Z+PCB_T)
    parts={n:block(xy,z0,z1) for n,(k,xy,z0,z1) in (drives|housings).items()}
    corridors={}
    cuts=[]
    for _,(kind,(a,b,c,d),lo,hi) in (drives|housings).items():
        if kind=='disk':
            z0,z1= DISK_Z[lo>=WEB_Z[1]]
            cuts.append(block((a-.32,b-.32,c+.32,d+.32),z0,z1))
        else:
            cuts.append(block((a-CLEAR,b-CLEAR,c+CLEAR,d+CLEAR),lo-CLEAR,hi+CLEAR))
    routes={}
    for n,(_,xy,lo,hi) in housings.items():
        side=-1 if 'LEFT' in n else 1
        cy=(xy[1]+xy[3])/2
        z=(lo+hi)/2
        a,c=sorted(i*side for i in CABLE_X)
        y0,y1=cy-CABLE_WIDTH/2,cy+CABLE_WIDTH/2
        v=block((a,y0,c,y1),CABLE_Z0,z+.60)
        a0,c0=sorted((FACE*side,CABLE_X[1]*side))
        h=block((a0,y0,c0,y1),z-.60,z+.60)
        corridors[n]=v.fuse(h)
        routes[n]=(side,cy,z)
        # Only route slots are milled; open to edge so there is no foil-thin closed outer strip.
        inner=CABLE_X[0]-.18
        x0,x1= (inner,64) if side>0 else (-64,-inner)
        cuts.append(block((x0,y0-.25,x1,y1+.25),CABLE_Z0,z+.85))
        cuts.append(block((a0-.15,y0-.25,c0+.15,y1+.25),z-.85,z+.85))
    for n, solid in parts.items():
        assert solid.cut(cavity,tol=1e-7).Volume()<EPS,n
    for n, solid in corridors.items():
        assert solid.cut(cavity,tol=1e-7).Volume()<EPS,(n,'wall')
        assert solid.intersect(main,tol=1e-7).Volume()<EPS,(n,'mainboard copper')
        for m,s in parts.items():
            assert solid.intersect(s,tol=1e-7).Volume()<EPS,(n,m)
    for (na,a),(nb,b) in combinations(corridors.items(),2):
        assert a.intersect(b,tol=1e-7).Volume()<EPS,(na,nb)
    copper={}
    for name,lo,hi in [('lower',OUTER_Z[0],CORE_Z[0]),('integral-core',*CORE_Z),('upper',CORE_Z[-1],OUTER_Z[-1])]:
        body=blank(lo,hi)
        for cut in cuts:
            body=body.cut(cut,tol=1e-7)
        assert body.isValid() and len(body.Solids())==1,name
        for other in [*parts.values(),*corridors.values(),main]:
            assert body.intersect(other,tol=1e-7).Volume()<EPS,name
        copper[name]=body
    # Pair mates only: housing envelope intentionally includes the overlapping plug tongue.
    for (na,a),(nb,b) in combinations(parts.items(),2):
        if na.startswith("disk-") and nb=="socket-"+na[5:]:
            assert a.intersect(b,tol=1e-7).Volume()>0
        else:
            assert a.intersect(b,tol=1e-7).Volume()<EPS,(na,nb)
    shapes={
        "pd6-one-pcb-cabled-assembly.step":(cq.Compound.makeCompound([main,*parts.values(),*copper.values()]),16),
        "pd6-integral-copper-core.step":(copper["integral-core"],1),
        "pd6-cable-corridors-reference.step":(cq.Compound.makeCompound(list(corridors.values())),6),
    }
    hashes={}
    for name,(s,count) in shapes.items():
        path=out/name
        rb=export(s,path)
        assert len(rb.Solids())==count
        assert abs(rb.Volume()-s.Volume())<.1
        hashes[name]=hashlib.sha256(path.read_bytes()).hexdigest()
    r={"status":"mechanical feasibility only; no chosen production cable, bend-radius or bracket verification",
       "system_pcb_qty":1,"independent_daughterboards_qty":0,
       "disk_receptacle_qty":6,"copper_core_qty":1,"copper_lid_qty":2,
       "left_high_axis_center_mm":AXES[1],"right_low_axis_center_mm":AXES[0],
       "mating_axis_delta_z_mm":AXES[1]-AXES[0],
       "left_right_device_row_y_mm":rows,
       "device_nominal_thickness_mm":DEVICE_H,"copper_stack_nominal_height_mm":STACK_H,
       "reserved_thermal_interface_and_stack_tolerance_mm":0,
       "mating_alignment_note":"Disk rows share Y datums. Opposite orientations mirror the asymmetric reference housing; its envelope center is not the mating datum.",
       "cable_corridor_count":6,"corridor_nominal_xy_mm":[round(CABLE_X[1]-CABLE_X[0],2),CABLE_WIDTH],
       "corridor_terminal_height_mm":CABLE_Z0,
       "connector_limits":"reference geometry from previous sockets only; a real cable receptacle must be dimensioned separately",
       "assumed_not_approved_mating_depth_mm":ASSUMED_ENGAGEMENT,
       "step_sha256":hashes}
    (out/"pd6-no-daughterboards.json").write_text(json.dumps(r,indent=2)+"\n")
    return original,routes

def draw(out,reserves,routes):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as p
    from matplotlib.patches import Rectangle,Polygon
    from matplotlib.font_manager import FontProperties
    font=FontProperties(family='Noto Sans CJK JP')
    bold=FontProperties(family='Noto Sans CJK JP',weight='bold')
    bg='#eff4f7'; fg='#153847'
    f,(a,b)=p.subplots(1,2,figsize=(12,6.3),dpi=155,facecolor=bg,gridspec_kw={'width_ratios':[1,1.25]})
    f.subplots_adjust(top=.80,bottom=.16,left=.045,right=.96,wspace=.17)
    f.text(.055,.927,'只有一块主板，六个 E1.S 母座用线直连',fontproperties=bold,fontsize=25,color=fg)
    f.text(.056,.869,'左侧接上层，右侧接下层；盘位纵向对齐，母座插合高度相差 8 mm。',fontproperties=font,fontsize=13,color=fg)
    pth=wire(profile(0),0)
    a.add_patch(Polygon([(v.x,v.y) for v in pth.positions([i/850 for i in range(850)])],fc='#dcE9ec',ec=fg,lw=1.65))
    a.set(xlim=(-68,68),ylim=(-70,68));a.set_aspect('equal');a.axis('off')
    for n,(_,(x,y,X,Y),lo,hi) in reserves.items():
        if not n.startswith('socket-'):continue
        left='LEFT' in n
        a.add_patch(Rectangle((x,y),X-x,Y-y,fc='#286f83' if left else '#ba743f',ec='none',alpha=.28))
    for y in sorted({round((xy[1]+xy[3])/2,5) for n,(_,xy,_,_) in reserves.items() if n.startswith('disk-')}):
        a.plot([-54,54],[y,y],ls='--',lw=.9,color=fg,alpha=.45)
        a.scatter([-54,54],[y,y],c=['#286f83','#aa5b30'],s=31,zorder=4)
    for x,name,col in [(-30,'左高 · 上层 ×3','#286f83'),(30,'右低 · 下层 ×3','#aa5b30')]:
        a.text(x,3,name,ha='center',va='center',fontproperties=bold,fontsize=10,color=col)
    a.set_title('俯视：圆点为插合基准，浅色为母座占位',fontproperties=bold,color=fg,fontsize=14)
    b.add_patch(Rectangle((-63.5,0),127,50.8,fc='#f8fafb',ec=fg,lw=1.35))
    b.add_patch(Rectangle((-58.4,27.5),116.8,18,fc='#e3b293',ec='#906149',lw=1))
    for n,(k,(x,y,X,Y),lo,hi) in reserves.items():
        if not n.endswith('2') or k not in ('disk','socket'):continue
        clr='#e6ede9' if k=='disk' else '#286f83' if 'LEFT' in n else '#ba743f'
        b.add_patch(Rectangle((x,lo),X-x,hi-lo,fc=clr,ec='#5d7379',lw=.65))
    b.add_patch(Rectangle((-60.5,17),121,1.6,fc='#418775',ec='#206453',lw=1.0))
    b.add_patch(Rectangle((-53,3),49,12,fc='#c5dcbf',ec='#5b7f57',lw=.8))
    for side,z,col in [(-1,40.5,'#286f83'),(1,32.5,'#ba743f')]:
        b.plot([side*58.3,side*59.8,side*59.8,side*52],[z,z,21,18.6],color=col,lw=1.75)
    for x,z,s in [(0,46.9,'两层盘平放，中间一体铜芯'),(0,21.5,'唯一主板 · PD 在主板上'),(-28,8.8,'电池 + 保护板')]:
        b.text(x,z,s,ha='center',va='center',fontproperties=font,fontsize=10,color=fg)
    b.annotate('',xy=(2,AXES[1]),xytext=(2,AXES[0]),arrowprops=dict(arrowstyle='<->',color=fg,lw=1))
    b.text(5,sum(AXES)/2,'8 mm',va='center',color=fg,fontsize=10,bbox=dict(fc=bg,ec='none',pad=1))
    b.set(xlim=(-67,67),ylim=(-5,56));b.axis('off')
    b.set_title('横剖：线缆沿两侧下到主板',fontproperties=bold,color=fg,fontsize=14)
    f.text(.055,.081,'6 mm 盘体 ×2 + 2 mm 铜板 ×3 = 18 mm；未计绝缘导热层和装配公差。母座外形仍为参考。',fontproperties=font,color=fg,fontsize=11)
    f.savefig(out/'no-daughterboards.png')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--diagram',action='store_true')
    a=p.parse_args()
    xs,rs=make(a.out)
    if a.diagram: draw(a.out,xs,rs)
