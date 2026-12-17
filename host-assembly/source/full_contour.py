"""Geometry-only near-wall G4 motherboard envelopes. Run from host-assembly/."""
import argparse
from itertools import combinations
import hashlib
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "mac-mini-studio-house"))
sys.path.insert(0, str(REPO_ROOT / "mainboard"))
import cadquery as cq
from build_pcie_shell import DEPTH, HEIGHT, extend, export
from print_models.build import planar_face, verify_wire, wire
from print_models.profiles import boundary

WALL = 3.0  # Applies only to the 386H mechanical engineering variant.
GAP = 1.0
PCB_T = 1.6 # nominal CAD reserve, not an approved electrical stack-up
Z = 17.0
HOST_TOP = 25.5
EPS = 1e-5

# XY allocation only: boxes mean available area, not routed boards or validated components.
ZONES = dict(
    CPU_386H_PACKAGE=(-38, -21, 12, 4),
    SOLDERED_LPDDR5X_LEFT=(-53, -22, -40, 5),
    SOLDERED_LPDDR5X_REAR=(-36, 8, -10, 28),
    EC_AND_FLASH=(-53, 10, -39, 26),
    STORAGE_REFCLK_AND_SIDEBANDS=(-6, 10, 15, 32),
    STORAGE_CORRIDOR_A=(-48, 38, -19, 49),
    STORAGE_CORRIDOR_B=(-14, 38, 14, 49),
    STORAGE_CORRIDOR_C=(19, 38, 48, 49),
    CPU_LOW_PROFILE_VRM=(-55, -47, 15, -26),
    INTEGRATED_PD_EPR_DC_DC=(19, -50, 53, 22),
    REAR_DATA_IO_SIDEBAND=(31, 25, 55, 34),
    FRONT_FILTERS_AND_TEST=(-42, -56, 16, -49),
    LEFT_SENSOR_AND_TEST=(-58, -21, -54, 25),
    RIGHT_EDGE_SERVICE=(55, 23, 58, 41),
    REAR_IO_PANEL_ALIGNMENT=(-40, 51, 40, 57),
)

def profile(inset):
    return extend(boundary("mac-mini","g4",inset)[0], DEPTH)

def prism(inset, lo, hi):
    return cq.Solid.extrudeLinear(wire(profile(inset), lo), [], (0,0,hi-lo))

def rect(r, lo=Z, hi=Z+PCB_T):
    a,b,c,d=r
    return cq.Solid.makeBox(c-a,d-b,hi-lo,cq.Vector(a,b,lo))

def faces(inset):
    return cq.Face.makeFromWires(wire(profile(inset), Z))

def check(out):
    out.mkdir(parents=True, exist_ok=True)
    inner=prism(WALL,WALL,HEIGHT-WALL)
    board=prism(WALL+GAP,Z,Z+PCB_T)
    envelope=prism(WALL+GAP,Z,HOST_TOP)
    assert envelope.cut(inner,tol=1e-7).Volume() < EPS
    b=board.BoundingBox()
    assert abs(b.xlen-(DEPTH-2*(WALL+GAP)))<EPS and abs(b.ylen-b.xlen)<EPS
    assert inner.BoundingBox().zmax-HOST_TOP>0
    gaps=[]
    for name,r in ZONES.items():
        s=rect(r)
        assert s.cut(board,tol=1e-7).Volume()<EPS, name
        gaps.append(s)
    for (a,a_s),(b_n,b_s) in combinations(zip(ZONES,gaps), 2):
        assert a_s.intersect(b_s,tol=1e-7).Volume()<EPS, (a,b_n)
    # Below-board compartment and upper disk-bank height unchanged.
    assert Z-15 == 2 and abs(27.5-HOST_TOP-2)<EPS
    path=out/"pd6-full-contour-host.step"
    rb=export(board,path)
    assert len(rb.Solids())==1
    assert abs(rb.Volume()-board.Volume())<.005
    c=verify_wire(profile(WALL+GAP),planar_face(rb,Z+PCB_T).outerWire(),Z+PCB_T,4)
    area=faces(WALL+GAP).Area()
    old=110*102
    result={"status":"CAD placement study; not a fab outline",
            "shell_mm":[DEPTH,DEPTH,HEIGHT],
            "board_bounds_mm":[round(b.xlen,3),round(b.ylen,3)],
            "board_area_mm2":round(area,2),
            "old_rect_area_mm2":old,"area_gain_percent":round((area/old-1)*100,2),
            "fraction_of_inner_plan_area_percent":round(100*area/faces(WALL).Area(),2),
            "nominal_normal_wall_clearance_mm":GAP,"board_reserved_height_mm":HOST_TOP-Z,
            "z_clearance_battery_to_mobo_and_mobo_to_disks_mm":[2,2],
            "plate_contour_unchanged_offset_mm":0.25,
            "zones_validated":len(ZONES),"zone_xyxy_mm":ZONES,"g4_step_readback":c,
            "step_sha256":hashlib.sha256(path.read_bytes()).hexdigest()}
    (out/"full-contour-validation.json").write_text(json.dumps(result,indent=2)+"\n")
    return result

def diagram(path,result):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon,Rectangle
    from matplotlib.font_manager import FontProperties
    preferred="Noto Sans CJK JP"
    font=FontProperties(family=preferred)
    bold=FontProperties(family=preferred,weight="bold")
    def contour(level):
        w=wire(profile(level),0)
        return [(v.x,v.y) for v in w.positions([i/720 for i in range(720)])]
    f,a=plt.subplots(figsize=(8.2,8),dpi=160,facecolor='#eff4f7')
    f.subplots_adjust(left=.04,right=.96,top=.83,bottom=.15)
    fig=f.text
    fg='#193845'
    fig(.068,.94,'主板沿整圈 G4 内壁展开',fontproperties=bold,fontsize=26,color=fg)
    fig(.069,.891,'虚线是旧矩形；新板形保留原来的连续圆角。',fontproperties=font,fontsize=12,color=fg)
    for inset, color in [(0,'#728da2'),(WALL,'#eef4f7'),(WALL+GAP,'#c4dce0')]:
        a.add_patch(Polygon(contour(inset),facecolor=color,edgecolor=fg,linewidth=1.4))
    a.add_patch(Rectangle((-55,-51),110,102,fill=False,edgecolor='#31585f',linewidth=1.1,linestyle='--'))
    labels={'CPU_225H_PACKAGE':'225H / 50 W','SOLDERED_LPDDR5X_LEFT':'内存','SOLDERED_LPDDR5X_REAR':'内存','CPU_LOW_PROFILE_VRM':'CPU 供电',
            'EC_AND_FLASH':'固件','STORAGE_REFCLK_AND_SIDEBANDS':'时钟 / 盘控','INTEGRATED_PD_EPR_DC_DC':'PD 240 W\n及 DC-DC\n36 × 74 mm',
            'BACKPLANE_COLUMN_A_LINKS':'背板 A','BACKPLANE_COLUMN_B_LINKS':'背板 B','BACKPLANE_COLUMN_C_LINKS':'背板 C','REAR_DATA_IO_SIDEBAND':'数据口',
            'FRONT_FILTERS_AND_TEST':'滤波 / 测试','REAR_IO_PANEL_ALIGNMENT':'后缘接口 / 机壳接地'}
    for k,(x,y,X,Y) in ZONES.items():
        color=('#efd4aa' if 'PD_EPR' in k else '#9cc8cf' if 'CPU_225' in k else '#dcebea')
        a.add_patch(Rectangle((x,y),X-x,Y-y,fc=color,ec='#678f97',lw=.55))
        if k in labels:a.text((x+X)/2,(y+Y)/2,labels[k],fontproperties=font,fontsize=9,ha='center',va='center',color=fg)
    a.set(xlim=(-66,66),ylim=(-66,66));a.set_aspect('equal');a.axis('off')
    fig(.07,.102,f"板形最大宽深 119 × 119 mm  /  平面面积 +{result['area_gain_percent']:.1f}%",fontproperties=bold,fontsize=14,color=fg)
    fig(.07,.062,'底层仍只放电池和保护板；铜板按壳厚重算。此图为机械占位，非 PCB 布线。',fontproperties=font,fontsize=10,color=fg)
    f.savefig(path)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--diagram",action="store_true")
    a=p.parse_args()
    r=check(a.out)
    if a.diagram: diagram(a.out/"full-contour.png",r)
    print(json.dumps(r,ensure_ascii=False,indent=2))
