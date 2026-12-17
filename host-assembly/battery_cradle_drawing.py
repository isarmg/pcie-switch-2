from pathlib import Path
from battery_cradle import PACK,CELL_D,CELL_L,CORNER_RECTS,grid_rects
from html import escape
import sys
o=Path(sys.argv[1])
s=['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="660" viewBox="0 0 1120 660"><rect width="1120" height="660" fill="#f4f7fa"/>']
def r(x,y,w,h,fill,stroke='none',rx=0,sw=1): s.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
def txt(x,y,t,fs=16,fill='#1b3446',anchor='start',weight=500): s.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{fill}" font-size="{fs}" font-weight="{weight}" font-family="Noto Sans CJK SC,sans-serif">{escape(t)}</text>')
def line(a,b,c,d,stroke='#688097',sw=2): s.append(f'<line x1="{a}" y1="{b}" x2="{c}" y2="{d}" stroke="{stroke}" stroke-width="{sw}"/>')
def circ(x,y,rad,fill,stroke): s.append(f'<circle cx="{x}" cy="{y}" r="{rad}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
r(0,0,1120,104,'#102638')
txt(36,47,'Storage Mini ｜无螺丝电池固定架',29,'#ffffff',weight=700)
txt(36,79,'8 × 18650 · 4S2P · 原 19 mm 电池舱',17,'#bcd2e3')
r(32,126,512,485,'#ffffff','#d7e2ea',14)
txt(54,164,'A    俯视布局',21,weight=700)
cx,cy,k=285,376,3.12
r(cx-63.5*k,cy-63.5*k,127*k,127*k,'#f0f4f7','#a8b9c7',43,2)
r(cx-59.5*k,cy-59.5*k,119*k,119*k,'#edf5f8','#cad6e1',36,1.5)
for x1,y1,x2,y2 in grid_rects():
    r(cx+x1*k,cy-y2*k,(x2-x1)*k,(y2-y1)*k,'#80bdc9','#087e94',1,.45)
for x1,y1,x2,y2 in CORNER_RECTS:
    r(cx+x1*k,cy-y2*k,(x2-x1)*k,(y2-y1)*k,'#f7d89a','#bd8330',5)
    txt(cx+(x1+x2)*k/2,cy-(y1+y2)*k/2+4,'BMS',11,'#755010','middle',700)
for name,x,y,axis in PACK:
    w,h=(CELL_L,CELL_D) if axis=='X' else (CELL_D,CELL_L)
    r(cx+(x-w/2)*k,cy-(y+h/2)*k,w*k,h*k,'#e5ecef','#728a9c',7,1.8)
    txt(cx+x*k,cy-y*k+5,name,15,'#23455a','middle',700)
for x in (-35.1,35.1):
    for y in (-39.2,39.2):
        r(cx+(x-1.1)*k,cy-(y+1.42)*k,2.2*k,2.84*k,'#fd8354','#a44429',2)
txt(55,586,'蓝绿：隔肋与端挡    橙色：侧插锁键    黄色：保护板预留',15)
r(566,126,521,485,'#ffffff','#d7e2ea',14)
txt(590,164,'B    两节电芯之间的截面（示意）',21,weight=700)
left,right,bot,top=625,995,364,206
line(left,top,right,top,'#7f9caf',1.5);line(left,bot,right,bot,'#7f9caf',1.5)
mid=(bot+top)/2; rad=18.6/2*(bot-top)/19
x1,x2=728,891
circ(x1,mid,rad,'#e6edf1','#728a9c');circ(x2,mid,rad,'#e6edf1','#728a9c')
s.append(f'<path d="M {x1} {top+1} L {x2} {top+1} Q {x2-43} {top+11} {x2-rad} {mid} L {x1+rad} {mid} Q {x1+45} {top+11} {x1} {top+1} Z" fill="#4eabbb" fill-opacity=".75" stroke="#087e94"/><path d="M {x1} {bot-1} L {x2} {bot-1} Q {x2-43} {bot-11} {x2-rad} {mid} L {x1+rad} {mid} Q {x1+45} {bot-11} {x1} {bot-1} Z" fill="#4eabbb" fill-opacity=".75" stroke="#087e94"/>')
line(1020,top,1020,bot);line(1013,top,1027,top);line(1013,bot,1027,bot)
txt(1043,293,'19',19,'#1b3446','middle',700); txt(1043,313,'mm',13,'#536e80','middle')
txt(728,mid+6,'Ø18.6',17,'#23455a','middle',700);txt(891,mid+6,'Ø18.6',17,'#23455a','middle',700)
txt(590,410,'支架占高 18.60 mm，上下均不跨过舱界。',17)
txt(590,446,'每端留 0.34 mm，端部中央留 Ø16.9 mm。',17)
txt(590,482,'上下托架以四枚侧插锁键合拢。',17)
txt(590,527,'首件用假电芯试装，再验止退、绝缘与跌落。',16,'#a2492f')
txt(590,562,'本图是尺寸示意，实际曲面以 STEP 为准。',14,'#597587')
txt(36,641,'主机外高 50.8 mm 不变 ｜ 不开螺丝孔 ｜ 不靠主板或电芯端子承担固定力',15,'#45667c')
s.append('</svg>')
(o/'battery-cradle-layout.svg').write_text(''.join(s))

