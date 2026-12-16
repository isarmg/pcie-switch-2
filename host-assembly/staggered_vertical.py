"""Opposing high/low E1.S sideboards, based on drawing envelope, not verified mating CAD."""
import argparse, hashlib, json
from pathlib import Path
from itertools import combinations
import cadquery as cq
from copper_core import blank, block, OUTER_Z, CORE_Z, WEB_Z, EPS
from full_contour import prism, profile, wire, export, WALL, DEPTH, HEIGHT, Z, HOST_TOP

PITCH=32.7
CHANNELS=(-PITCH,0.0,PITCH)
LENGTH=111.64 # 111.49 + 0.15, SNIA 1006 C1
WIDTH=31.70 # 31.5 + 0.2
DEVICE_H=5.9
# Amphenol ME6G05610101011 product drawing rev B, worst case housing:
CONNECTOR_AXIAL=9.35
CONNECTOR_ALONG_EDGE=24.18
CONNECTOR_ACROSS_EDGE=6.22
CARD_DATUM_OFFSET=31.5/2-11.23
ASSUMED_ENGAGEMENT=4.0 # not a vendor dimension
FACE=58.25 # faces of the two vertical backplanes, inboard
BOARD_T=1.2
CLEAR=.3
Z_BOARD_LOW=26.0

def bbox(xy,lo,hi):
    return block(xy,lo,hi)

def boxes(engagement=ASSUMED_ENGAGEMENT, *, device_h=DEVICE_H, row_y_bias=.30, face=FACE, channels=CHANNELS):
    all={}
    for side,name,z,edge in ((-1,'LEFT-HIGH',40.5,45.5),(1,'RIGHT-LOW',32.5,36.5)):
        thickness=sorted((side*face,side*(face+BOARD_T)))
        all['sideboard-'+name]=('sideboard',(thickness[0],-50.9,thickness[1],50.9),36.2 if side<0 else Z_BOARD_LOW,edge)
        for i, nominal_y in enumerate(channels,1):
            cy=nominal_y+side*row_y_bias
            part=name+str(i)
            x_end=side*(face-CONNECTOR_AXIAL+engagement)
            a,b=sorted((x_end,x_end-side*LENGTH))
            all['disk-'+part]=('disk',(a,cy-WIDTH/2,b,cy+WIDTH/2),z-device_h/2,z+device_h/2)
            a,b=sorted((side*face,side*(face-CONNECTOR_AXIAL)))
            yc=cy-side*CARD_DATUM_OFFSET
            all['socket-'+part]=('socket',(a,yc-CONNECTOR_ALONG_EDGE/2,b,yc+CONNECTOR_ALONG_EDGE/2),
                                z-CONNECTOR_ACROSS_EDGE/2,z+CONNECTOR_ACROSS_EDGE/2)
    return all

def gross_space():
    cavity=prism(WALL,WALL,HEIGHT-WALL)
    return cavity

def model(out):
    out.mkdir(parents=True,exist_ok=True)
    cavity=gross_space()
    board=prism(WALL+1,Z,HOST_TOP)
    reserves=boxes()
    parts={}
    cut=[]
    for n,(part,xy,lo,hi) in reserves.items():
        s=bbox(xy,lo,hi)
        if part=='sideboard':
            # Use actual curved available strip, rather than a rectangular PCB with corners through the wall.
            s=s.intersect(prism(WALL+.35,lo-.1,hi+.1),tol=1e-7)
        if s.cut(cavity,tol=1e-7).Volume()>EPS:
            raise ValueError((n,'out of actual cavity',s.cut(cavity,tol=1e-7).Volume()))
        assert s.intersect(board,tol=1e-7).Volume()<EPS,n
        parts[n]=s
        a,b,c,d=xy
        if part=='disk':
            # Same copper stack stays; open down to the original pocket floor.
            z0,z1=(29.5,35.5) if lo<34 else (37.5,43.5)
            cut.append(bbox((a-.32,b-.32,c+.32,d+.32),z0,z1))
        if part=='socket':
            cut.append(bbox((a-CLEAR,b-CLEAR,c+CLEAR,d+CLEAR),lo-CLEAR,hi+CLEAR))
        if part=='sideboard':
            # Open those two side reliefs to the perimeter, eliminating foil-thin exterior webs.
            a,c=(-64,c+CLEAR) if c<0 else (a-CLEAR,64)
            cut.append(bbox((a,b-CLEAR,c,d+CLEAR),lo-CLEAR,hi+CLEAR))
    copper={}
    for n,lo,hi in [('lower-lid',OUTER_Z[0],CORE_Z[0]),('integral-core',*CORE_Z),('upper-lid',CORE_Z[1],OUTER_Z[1])]:
        s=blank(lo,hi)
        for removal in cut:
            s=s.cut(removal,tol=1e-7)
        if not s.isValid() or len(s.Solids())!=1:
            raise ValueError((n,'shape disconnected or invalid'))
        for k,t in parts.items():
            assert s.intersect(t,tol=1e-7).Volume()<EPS,(n,k)
        copper[n]=s
    for n in parts:
        if n.startswith('socket-'):
            matching='disk-'+n[7:]
            insertion=parts[n].intersect(parts[matching],tol=1e-7).Volume()
            assert insertion>0,(n,'missing card-edge mate')
            ends=parts[n].BoundingBox()
            side='LEFT-HIGH' if 'LEFT' in n else 'RIGHT-LOW'
            # PCB is clipped to the rounded shell. Check housing face has adequate backing after clipping.
            foot=parts['sideboard-'+side].BoundingBox()
            assert abs((foot.xmax if 'LEFT' in n else foot.xmin)-(ends.xmin if 'LEFT' in n else ends.xmax))<EPS,n
            mxy=reserves[n][1]
            thick=block(((-FACE-.03 if 'LEFT' in n else FACE),mxy[1],(-FACE if 'LEFT' in n else FACE+.03),mxy[3]),reserves[n][2],reserves[n][3])
            missing=thick.cut(parts['sideboard-'+side],tol=1e-7).Volume()
            assert missing<EPS,(n,'socket SMT face not supported',missing)
    for (na,a),(nb,b) in combinations(parts.items(),2):
        if na.startswith("disk-") and nb=="socket-"+na[5:]:
            continue # designated host connector bounding box intentionally contains tongue
        assert a.intersect(b,tol=1e-7).Volume()<EPS,(na,nb)
    sensitivity={}
    for depth in (3.75,4.0,4.25):
        missing=[n for n,(kind,xy,lo,hi) in boxes(depth).items() if kind=='disk' and
                 bbox(xy,lo,hi).cut(cavity,tol=1e-7).Volume()>EPS]
        sensitivity[str(depth)]={"disk_envelopes_outside_shell":missing}
    all_pieces=cq.Compound.makeCompound([*parts.values(),*copper.values()])
    step=out/'pd6-vertical-staggered.step'
    reb=export(all_pieces,step)
    assert len(reb.Solids())==len(parts)+len(copper)
    corefile=out/'pd6-vertical-staggered-integral-core.step'
    assert len(export(copper['integral-core'],corefile).Solids())==1
    stats={"status":"static envelope only, not for production",
           "number_solid_STEP":len(reb.Solids()),
           "layout":{"left":{"z_mating_axis":40.5,"qty":3},"right":{"z_mating_axis":32.5,"qty":3}},
           "vertical_stagger_mm":8,
           "fixture_assumed_disk_engagement_sensitivity_mm":sensitivity,
           "drawing_housing_max_mm":[CONNECTOR_ALONG_EDGE,CONNECTOR_ACROSS_EDGE,CONNECTOR_AXIAL],
           "assumed_not_specified_mating_depth_mm":ASSUMED_ENGAGEMENT,
           "pocket_web_in_straight_run_mm":round(PITCH-WIDTH-.64,3),
           "SSD_worst_planform_mm":[LENGTH,WIDTH],
           "copper_core_kg":round(copper['integral-core'].Volume()*8.96e-6,4),
           "total_copper_kg":round(sum(p.Volume() for p in copper.values())*8.96e-6,4),
           "step_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (step,corefile)}}
    (out/'vertical-staggered-validation.json').write_text(json.dumps(stats,indent=2)+"\n")
    return stats,reserves

def plot(out,reserves):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as p
    from matplotlib.patches import Rectangle,Polygon
    from matplotlib.font_manager import FontProperties
    font=FontProperties(family='Noto Sans CJK JP')
    bold=FontProperties(family='Noto Sans CJK JP',weight='bold')
    f,axes=p.subplots(1,3,figsize=(13,6),dpi=150,facecolor='#f2f5f6')
    f.subplots_adjust(left=.045,right=.96,bottom=.19,top=.80,wspace=.16)
    fg='#1c414b'
    f.text(.055,.924,'左侧高、右侧低｜两块竖背板，各接 3 块平放的 E1.S',fontproperties=bold,color=fg,fontsize=23)
    for ax,key,title in zip(axes,('LEFT-HIGH','RIGHT-LOW'),('上层俯视：左侧母座','下层俯视：右侧母座')):
        for i,c in [(0,'#8da9b1'),(2,'#e3ad86')]:
            w=wire(profile(i),0)
            ax.add_patch(Polygon([(v.x,v.y) for v in w.positions([j/600 for j in range(600)])],fc=c,ec=fg,lw=1.2))
        for n,(k,(x,y,X,Y),lo,hi) in reserves.items():
            if key not in n: continue
            style=dict(fc=('#f8faf5' if k=='disk' else '#427e8d' if k=='socket' else '#234954'),ec=fg,lw=.75)
            ax.add_patch(Rectangle((x,y),X-x,Y-y,**style))
        ax.set(xlim=(-65,65),ylim=(-65,65));ax.set_aspect('equal');ax.axis('off')
        ax.set_title(title,fontproperties=bold,color=fg,fontsize=13)
    b=axes[-1]
    b.set_title('侧剖：母座轴线相差 8 mm',fontproperties=bold,color=fg,fontsize=13)
    b.add_patch(Rectangle((-63.5,0),127,50.8,fc='#cbd8dd',ec=fg))
    b.add_patch(Rectangle((-60.5,WALL),121,HEIGHT-2*WALL,fc='#f7fafb',ec=fg,lw=.7))
    for z in (27.5,35.5,43.5):
        b.add_patch(Rectangle((-58.2,z),116.4,2,fc='#d99e73',ec='#875c44',lw=.75))
    for k,(part,(x,y,X,Y),lo,hi) in reserves.items():
        if not (k.endswith('2') or part=='sideboard'):continue
        b.add_patch(Rectangle((x,lo),X-x,hi-lo,fc='#e3eece' if part=='disk' else '#397583',ec=fg,lw=.75))
    b.add_patch(Rectangle((-60,17),120,4,fc='#9cc2b3',ec=fg,lw=.8))
    b.add_patch(Rectangle((-53,3),49,12,fc='#cbd8bc',ec=fg,lw=.75))
    b.text(0,18.7,'主板 / PD 再与两侧背板互联',ha='center',va='center',fontproperties=font,fontsize=8)
    b.text(-28,8,'底层电池 + 保护板',ha='center',va='center',fontproperties=font,fontsize=8)
    b.set(xlim=(-67,67),ylim=(-9,59.5));b.axis('off')
    f.text(.055,.112,'采用直立 SMT 母座，插合轴垂直于侧背板；硬盘本体不竖起来。',fontproperties=bold,color=fg,fontsize=13)
    f.text(.055,.068,'按原厂母座外形和标准盘体上限检查静态空间。插合深度为占位假设，非原厂确认。',fontproperties=font,color=fg,fontsize=10)
    f.savefig(out/'vertical-staggered.png')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--diagram',action='store_true')
    a=p.parse_args()
    stats,rs=model(a.out)
    if a.diagram:plot(a.out,rs)
    print(json.dumps(stats,indent=2))
