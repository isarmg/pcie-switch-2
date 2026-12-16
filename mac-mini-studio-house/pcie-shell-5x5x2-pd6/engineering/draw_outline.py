"""Read the STEP geometry, not a bounding rectangle, for both views."""
from pathlib import Path
import math, hashlib,json
import cadquery as cq
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as p
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Polygon, Rectangle
from matplotlib.lines import Line2D
import sys
root=Path(sys.argv[1])
metadata=json.loads((root/'validation.json').read_text())
name='pcie-5x5x2-g4-assembly.step'
assert hashlib.sha256((root/name).read_bytes()).hexdigest()==metadata['sha256'][name]
solids=sorted(cq.importers.importStep(str(root/name)).val().Solids(),key=lambda s:s.BoundingBox().zmax)
def face(s,z,inner=False):
    f=max((f for f in s.Faces() if abs(f.Center().z-z)<1e-5 and f.BoundingBox().zlen<1e-5),key=lambda f:f.Area())
    return f.innerWires()[0] if inner else f.outerWire()
def loop(w):
    return [v.toTuple() for v in w.positions([i/1200 for i in range(1200)])]
outside=loop(face(solids[-1],50.8))
inside=loop(face(solids[-1],2,True))
floor=loop(face(solids[0],0))
assert len(solids)==2 and max(x for x,y,z in outside)>63.49
diag=max(x+y for x,y,z in outside)
assert diag<126, diag
F=FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
B=FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc')
fg='#153446'; bg='#eff5f8'
f,axs=p.subplots(1,2,figsize=(11.0,6.1),facecolor=bg)
f.subplots_adjust(top=.80,bottom=.17,left=.055,right=.95,wspace=.23)
f.text(.055,.915,'外壳还是 Mac mini 连续圆角',fontproperties=B,fontsize=26,color=fg)
f.text(.056,.858,'以 STEP 实际曲线绘制  /  127 × 127 × 50.8 mm',fontproperties=F,fontsize=13,color='#406073')
a,b=axs
def xy(seq):return [(x,y) for x,y,z in seq]
a.add_patch(Polygon(xy(outside),closed=True,fc='#9cb9cc',ec=fg,lw=2.2))
a.add_patch(Polygon(xy(inside),closed=True,fc='#deebf2',ec='#64869e',lw=1.25))
a.add_patch(Rectangle((-55,-51),110,102,fc='#b4dace',ec='#397f71',lw=1.5,ls='--'))
a.text(0,4,'主板矩形包络',ha='center',fontproperties=B,fontsize=14,color='#23584e')
a.text(0,-9,'110 × 102 mm',ha='center',fontsize=12,color='#23584e')
a.set(xlim=(-71,71),ylim=(-71,71));a.set_aspect('equal');a.axis('off')
def iso(v):
 x,y,z=v;return (.77*(x-y),.36*(x+y)+.9*z)
a0=[iso(v) for v in outside];a1=[iso(v) for v in floor]
b.add_patch(Polygon(a1,fc='#7797ad',ec=fg,lw=1.8))
for i in sorted(range(len(a0)),key=lambda i:(outside[i][0]+outside[i][1]),reverse=True):
 if i%2:continue
 j=(i+2)%len(a0)
 s=(outside[i][0]+outside[i][1])/127
 b.add_patch(Polygon((a1[i],a1[j],a0[j],a0[i]),fc=matplotlib.colormaps['Blues'](.38+.17*(1-s)/2),ec='none'))
b.add_patch(Polygon(a0,fc='#cfe0eb',ec=fg,lw=2.2))
b.autoscale_view();b.set_aspect('equal');b.axis('off')
for ax,title in zip(axs,('俯视：方的是主板，不是外壳','斜视：实际外壳 STEP')):ax.set_title(title,fontproperties=B,fontsize=14,color=fg,pad=12)
f.text(.055,.075,'两毫米壁厚；三片铜板沿内壁轮廓内缩 0.25 mm。图中外壳尚未开接口。',fontproperties=F,fontsize=12,color='#406073')
f.savefig(sys.argv[2],dpi=155,facecolor=bg)
