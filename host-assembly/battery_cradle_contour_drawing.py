import sys
from html import escape
from pathlib import Path
from full_contour import profile
from pd6_dock_mount import PACK,CELL_D,CELL_L,CORNER_RECTS

out=Path(sys.argv[1])
s=['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="680" viewBox="0 0 1120 680"><rect width="1120" height="680" fill="#eef3f7"/>']
def r(x,y,w,h,fill,stroke="none",rx=0,sw=1):
 s.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
def txt(x,y,t,fs=16,fill="#21394b",anchor="start",weight=500):
 s.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{fill}" font-size="{fs}" font-weight="{weight}" font-family="Noto Sans CJK SC,sans-serif">{escape(t)}</text>')
def line(a,b,c,d,stroke="#678295",sw=1.8):
 s.append(f'<line x1="{a}" y1="{b}" x2="{c}" y2="{d}" stroke="{stroke}" stroke-width="{sw}"/>')
def poly(pts,fill,stroke,sw=1):
 p=' '.join(f'{x:.2f},{y:.2f}' for x,y in pts)
 s.append(f'<polygon points="{p}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"/>')
r(0,0,1120,104,"#102638")
txt(36,46,"Storage Mini ｜随壳轮廓电池固定架",29,"#fff",weight=700)
txt(36,78,"8 × 18650   ·   4 个保护板卡位   ·   原 19 mm 电池舱",16,"#bcd2e3")
r(32,124,520,496,"#fff","#d7e2ea",14)
txt(54,163,"A    俯视：外圈按 G4 内侧原曲线",20,weight=700)
cx,cy,k=292,375,3.02
for inset,fill,stroke in ((0,"#dbe4ea","#95a9ba"),(3,"#ffffff","#9fb8c8"),(3.4,"#0b91a1","#0b91a1"),(5.6,"#ecf7f8","#0b91a1")):
 pts=[(cx+x*k,cy-y*k) for seg in profile(inset) for x,y in seg.xy([i/24 for i in range(24)])]
 poly(pts,fill,stroke,1.4 if inset==0 else .45)
for x1,y1,x2,y2 in CORNER_RECTS:
 r(cx+(x1-.75)*k,cy-(y2+.85)*k,(x2-x1+1.5)*k,(y2-y1+1.7)*k,"#7ac6c7","#198893",4)
 r(cx+(x1+.5)*k,cy-(y2-.5)*k,13*k,10*k,"#f7d79a","#b07b2d",4)
 txt(cx+(x1+x2)*k/2,cy-(y1+y2)*k/2+4,"BMS",10,"#6e4d19","middle",700)
for name,x,y,axis in PACK:
 w,h=(CELL_L,CELL_D) if axis=="X" else (CELL_D,CELL_L)
 r(cx+(x-w/2)*k,cy-(y+h/2)*k,w*k,h*k,"#e5edf1","#728a9c",7,1.5)
 txt(cx+x*k,cy-y*k+5,name,14,"#23455a","middle",700)
for sign in (-1,1):
 for y in (-29.4,29.4):
  x=sign*60.0
  r(cx+(x-1.3)*k,cy-(y+1.45)*k,2.6*k,2.9*k,"#f98c60","#a84824",1.0,1.2)
txt(55,593,"蓝绿：贴轮廓托环    橙色：扣入壳槽    黄色：保护板",14)
r(572,124,515,496,"#fff","#d7e2ea",14)
txt(596,163,"B    壳边截面：上下架分别扣住壳体",20,weight=700)
# Right side schematic, slot and ring engagement drawn enlarged; not machining dimensions.
poly([(906,209),(992,209),(992,451),(906,451),(906,400),(929,400),(929,366),(906,366),(906,288),(929,288),(929,254),(906,254)],"#d9e3ea","#738b9c",1.5)
for y in (284,396):
 poly([(754,y-40),(883,y-40),(883,y-26),(925,y-26),(925,y-6),(902,y+4),(754,y+4)],"#7dc8cb","#0c8295",1.5)
 line(923,y-27,962,y-27,"#ce6c3d",2.7)
line(730,330,903,330,"#88a4b7",1.3)
txt(610,260,"上托环",17);txt(610,372,"下托环",17);line(685,254,755,254);line(685,366,755,366)
txt(991,193,"3 mm 壳壁",15,"#547184","end")
txt(596,487,"外缘单侧留 0.40 mm，按原 G4 曲线取形。",16)
txt(596,523,"两片各 4 个止退扣；四角夹保护板裸板边。",16)
txt(596,558,"19 mm 舱高不变。橙色处为壳内浅槽，不穿透。",16)
txt(36,655,"不留螺丝孔 ｜ 不靠主板承载 ｜ 图 B 为放大示意，尺寸和曲线以 STEP 为准",15,"#46667e")
s.append("</svg>")
(out/"battery-contour-layout.svg").write_text("".join(s))

