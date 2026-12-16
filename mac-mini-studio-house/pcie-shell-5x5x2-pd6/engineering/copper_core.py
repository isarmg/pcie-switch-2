"""Generate the one-piece, double-pocketed G4 mid-core and two removable lids."""
import argparse
import hashlib
from pathlib import Path
import json
import sys
from functools import reduce
import cadquery as cq
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from full_contour import DEPTH, WALL, extend, export
from print_models.build import wire
from print_models.profiles import boundary

OD_OFFSET = WALL + .25
YY = -0.35
COLS=(-33.5,0.0,33.5)
SIDE_MARGIN=.40
# Keep the same original nominal disk Z and lids; no new manufacturing limits claimed.
OUTER_Z=(27.5,45.5)
CORE_Z=(29.5,43.5)
WEB_Z=(35.5,37.5)
BACKPLANE=(-48.25,57.33+YY,48.25,58.53+YY)
REAR=(-48.5,BACKPLANE[1]-.25,48.5,BACKPLANE[3]+.30)
EPS=1e-5

def block(xy,lo,hi):
    l,b,r,t=xy
    return cq.Solid.makeBox(r-l,t-b,hi-lo,cq.Vector(l,b,lo))

def blank(lo,hi):
    s=wire(extend(boundary('mac-mini','g4',OD_OFFSET)[0],DEPTH),lo)
    return cq.Solid.extrudeLinear(s,[],(0,0,hi-lo))

def disk(col):
    return (col-15.75,-57.33+YY,col+15.75,54.16+YY)

def padded(xy,m):
    a,b,c,d=xy
    return a-m,b-m,c+m,d+m

def front_view_plot(path,core):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon,Rectangle
    from matplotlib.font_manager import FontProperties
    f,(a,b)=plt.subplots(1,2,figsize=(11,6.1),dpi=160,facecolor='#f7f3ee',gridspec_kw={'width_ratios':[1,1.12]})
    f.subplots_adjust(top=.80,bottom=.19,left=.045,right=.96,wspace=.18)
    ft=FontProperties(family='Noto Sans CJK JP')
    bold=FontProperties(family='Noto Sans CJK JP',weight='bold')
    color='#54372a'
    def put(x,y,t,n=12,strong=False): f.text(x,y,t,fontproperties=bold if strong else ft,fontsize=n,color=color)
    put(.055,.91,'中间一整块铜，两面各铣三个盘槽',25,True)
    put(.055,.85,'外轮廓贴合机壳内侧，上下两片 2 mm 铜盖单独拆装。',13)
    outline=wire(extend(boundary('mac-mini','g4',OD_OFFSET)[0],DEPTH),0)
    a.add_patch(Polygon([(v.x,v.y) for v in outline.positions([i/720 for i in range(720)])],fc='#c98257',ec=color,lw=1.4))
    for idx,col in enumerate(COLS,1):
        x,y,X,Y=padded(disk(col),SIDE_MARGIN)
        a.add_patch(Rectangle((x,y),X-x,Y-y,fc='#ece9e5',ec=color,lw=.9))
        a.text(col,-.5,str(idx),ha='center',va='center',fontproperties=bold,color=color,fontsize=15)
    x,y,X,Y=REAR
    a.add_patch(Rectangle((x,y),X-x,Y-y,fc='#f3eee8',ec=color,lw=.6))
    a.set(xlim=(-65,65),ylim=(-65,65));a.axis('off');a.set_aspect('equal')
    a.set_title('俯视：浅色为盘槽，周围保留铜料',fontproperties=bold,color=color,fontsize=13)
    # Section through the center of the long cavities, away from the connector.
    for lo,hi,fc in [(27.5,29.5,'#e4ad86'),(29.5,43.5,'#c98257'),(43.5,45.5,'#e4ad86')]:
        b.add_patch(Rectangle((-60.25,lo),120.5,hi-lo,fc=fc,ec=color,lw=1))
    for z in (29.5,37.5):
        for col in COLS:
            b.add_patch(Rectangle((col-16.15,z),32.30,6,fc='#f8f6ef',ec='none'))
            b.add_patch(Rectangle((col-15.75,z+.05),31.5,5.90,fc='#7e9c96',ec='none'))
    b.set(xlim=(-65,65),ylim=(26,53));b.axis('off')
    b.set_title('剖面：深棕色为整块铜芯',fontproperties=bold,color=color,fontsize=13)
    for y,t in [(50,'上盖 2 mm'),(48,'铜芯毛坯 14 mm（中隔 2 mm）'),(46,'下盖 2 mm')]:
        b.text(0,y,t,va='bottom',ha='center',fontproperties=ft,color=color,fontsize=10)
    put(.055,.117,f"铜芯约 {core['core_kg']:.3f} kg；含上下盖总计约 {core['total_copper_kg']:.3f} kg。",13,True)
    put(.055,.066,'外形及盘槽为实算；母座按预留体积，绝缘、公差和工艺还需验证。',10)
    f.savefig(path)

def run(out,diagram):
    out.mkdir(parents=True,exist_ok=True)
    inner_part=blank(*CORE_Z)
    full=inner_part.cut(block(REAR,CORE_Z[0]-.01,CORE_Z[1]+.01),tol=1e-7)
    protected=[]
    for lo,hi,z in [(CORE_Z[0],WEB_Z[0],29.55),(WEB_Z[1],CORE_Z[1],37.55)]:
        delta=.01 if lo==CORE_Z[0] else 0
        upper=.01 if hi==CORE_Z[1] else 0
        for col in COLS:
            full=full.cut(block(padded(disk(col),SIDE_MARGIN),lo-delta,hi+upper),tol=1e-7)
            # Reference socket from baseline shifted with disk, reserved electrically and mechanically.
            sock=(col-14-.35,48.28+YY-.35,col+14+.35,57.33+YY+.35)
            full=full.cut(block(sock,lo-delta,hi+upper),tol=1e-7)
            protected.extend([block(disk(col),z,z+5.9),block(sock,lo,hi)])
    assert full.isValid() and len(full.Solids())==1
    for v in protected:
        assert full.intersect(v,tol=1e-7).Volume()<EPS
    # Every drive must fit the G4 insert envelope without encountering the shell.
    for col in COLS:
        assert block(disk(col),29.55,35.45).cut(inner_part,tol=1e-7).Volume()<EPS, col
    low=blank(27.5,29.5).cut(block(REAR,27.49,29.51),tol=1e-7)
    high=blank(43.5,45.5).cut(block(REAR,43.49,45.51),tol=1e-7)
    assert abs(full.intersect(low,tol=1e-7).Volume())<EPS and abs(full.intersect(high,tol=1e-7).Volume())<EPS
    rear_pcb=block(BACKPLANE,28.3,45.7)
    for piece in (full,low,high):
        assert piece.intersect(rear_pcb,tol=1e-7).Volume()<EPS
    z0=CORE_Z[0]
    outer=wire(extend(boundary('mac-mini','g4',OD_OFFSET)[0],DEPTH),z0)
    def rim_gap(xy):
        x,y,X,Y=xy
        w=cq.Wire.makePolygon([cq.Vector(a,b,z0) for a,b in ((x,y),(X,y),(X,Y),(x,Y))],close=True)
        return outer.distance(w)
    front_web=min(rim_gap(padded(disk(col),SIDE_MARGIN)) for col in COLS)
    rear_web=rim_gap(REAR)
    paths=[out/"pd6-G4-one-piece-core.step",out/"pd6-G4-core-and-removable-lids.step"]
    shapes=[full,cq.Compound.makeCompound([full,low,high])]
    for i,(s,path) in enumerate(zip(shapes,paths)):
        r=export(s,path)
        assert len(r.Solids())==(1 if i==0 else 3) and abs(r.Volume()-s.Volume())<.05
    web = 33.5 -31.5-2*SIDE_MARGIN
    result={"status":"mechanical reference only; NOT FOR FAB",
        "disk_pitch_mm":33.5,"original_pitch_mm":32.5,
        "per_side_lateral_allowance_mm":SIDE_MARGIN,"inter_pocket_web_mm":round(web,3),
        "minimum_outer_pocket_ligament_mm":round(front_web,3),
        "rear_slot_ligament_mm":round(rear_web,3),
        "total_stack_nominal_mm":18,"outer_lids_thickness_each_mm":2,
        "core_blank_mm":14,"pocket_depth_per_side_mm":6,"integral_midplane_mm":2,
        "core_kg":round(full.Volume()*8.96e-6,4),
        "total_copper_kg":round(shapes[1].Volume()*8.96e-6,4),
        "relative_to_three_original_lids_extra_kg":round((full.Volume()-low.Volume())*8.96e-6,4),
        "assumptions":"6 mm pocket depth is nominal for 5.9 mm drives; tool radii, insulation, tolerances, insertion/assembly and heat-flow not verified",
        "asset_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
    (out/"copper-core-validation.json").write_text(json.dumps(result,indent=2)+"\n")
    if diagram: front_view_plot(out/"copper-core.png",result)
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--diagram",action="store_true")
    a=p.parse_args()
    run(a.out,a.diagram)
