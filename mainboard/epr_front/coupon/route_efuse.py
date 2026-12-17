"""Generate standalone routed TPS26630 evaluation coupon, KiCad v10."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pcbnew as k
from epr_front_design import N,PASSIVES,PART

HERE=Path(__file__).resolve().parent
lib='/usr/share/kicad/footprints'
b=k.BOARD()
b.SetCopperLayerCount(2)
nets={}
T=k.F_Cu; B=k.B_Cu
mm=k.FromMM
def v(p):return k.VECTOR2I(mm(p[0]+50),mm(p[1]+50))
def net(n):
 if n not in nets:
  nets[n]=k.NETINFO_ITEM(b,n); b.Add(nets[n])
 return nets[n]
def gnd():return net('GND')
def addfp(ref,folder,name,xy,padnets,a=0,value=None):
 f=k.FootprintLoad(f'{lib}/{folder}.pretty',name)
 if not f:raise RuntimeError(name)
 f.SetFPID(k.LIB_ID(folder,name))
 f.SetReference(ref);f.SetValue(value or name)
 f.SetOrientationDegrees(a);f.SetPosition(v(xy))
 f.Reference().SetVisible(False);f.Value().SetVisible(False)
 b.Add(f)
 for p in f.Pads():
  p.SetNet(net(padnets[p.GetNumber()])) if p.GetNumber() in padnets else None
  if p.GetNumber() in padnets: pins[(ref,p.GetNumber())]=p
 return f
def xy(pin):
 z=pins[pin.split(':')[0],pin.split(':')[1]].GetPosition()
 return ((z.x-mm(50))/1e6,(z.y-mm(50))/1e6)
def t(n,pts,w=.2,layer=T):
 for p,q in zip(pts,pts[1:]):
  if isinstance(p,str):p=xy(p)
  if isinstance(q,str):q=xy(q)
  if p==q:continue
  s=k.PCB_TRACK(b);s.SetStart(v(p));s.SetEnd(v(q));s.SetWidth(mm(w));s.SetLayer(layer);s.SetNet(net(n));b.Add(s)
def via(n,p,w=.6,dr=.3):
 s=k.PCB_VIA(b);s.SetPosition(v(p));s.SetWidth(mm(w));s.SetDrill(mm(dr));s.SetViaType(k.VIATYPE_THROUGH);s.SetLayerPair(T,B);s.SetNet(net(n));b.Add(s)
pins={}
u=addfp('U1','Package_DFN_QFN','QFN-24-1EP_4x4mm_P0.5mm_EP2.65x2.65mm',(0,0),{str(p):n for p,n in N.items()},value=PART)
# Use manufacturer RGE0024H example geometry (TI drawing 4219016/A)
u.SetFPID(k.LIB_ID('Local_eFuse','TI_RGE0024H'))
for p in u.Pads():
 no=p.GetNumber()
 if no=='25':
  p.SetSize(k.VECTOR2I(mm(2.7),mm(2.7)))
 elif no:
  x,y=p.GetPosition().x/1e6-50,p.GetPosition().y/1e6-50
  if abs(x)>abs(y):x=1.9125 if x>0 else -1.9125; a,c=.58,.24
  else:y=1.9125 if y>0 else -1.9125; a,c=.24,.58
  p.SetPosition(v((x,y)));p.SetSize(k.VECTOR2I(mm(a),mm(c)))
  p.SetRoundRectCornerRadius(mm(.05))
coords={
 'R1':(-8.,3.,0),'R2':(-6.45,5.8,180),
 'R3':(-7.,9.0,90),'R4':(-3.1,6.0,0),
 'R5':(1.0,5.2,-90),'R6':(3.9,6,0),'R7':(6,3.5,90),
 'C1':(-7,-3.8,0),'C2':(-.55,4.65,-90),'C3':(7,-3.8,0)}
for ref,(value,n1,n2) in PASSIVES.items():
 x,y,a=coords[ref];fam='Resistor_SMD' if ref[0]=='R' else 'Capacitor_SMD'
 # 1206 high-voltage resistors/capacitors; remaining 0603 references.
 sz='1206_3216Metric' if ref in ('R1','R3','C1','C3') else '0603_1608Metric'
 addfp(ref,fam,ref[0]+'_'+sz,(x,y),{'1':n1,'2':n2},a,value)
I= 'EPR_VBUS_AUTH'; O='EPR_BUS_OUT'; G='GND'; UV='UV_BIAS'; OV='OV_BIAS'; E='EPR_EN'; F='EPR_FAULT_N'; A='AON_3V3'
for ref,n,p in [('J1',I,(-12,0)),('J2',O,(12,0)),('J3',G,(-12,-5.5)),('J4',G,(12,-5.5)),('J5',E,(1.5,9.5)),('J6',F,(9,6)),('J7',A,(9,9.5))]:
 addfp(ref,'TestPoint','TestPoint_THTPad_D2.0mm_Drill1.0mm',p,{'1':n},value=n)
# High-current path, no vias along input/output, same-net copper join close to package.
t(I,['U1:1',(-2.65,-1.25),(-3.3,-.65),(-4,-.65)],.30)
t(I,['U1:2',(-2.65,-.75),(-3.3,-.65)],.30)
t(I,[(-4,-.65),(-5,-.65),(-5.65,0),'J1:1'],1.5)
t(I,['U1:5',(-3.1,.75),(-4.3,.75),(-5.1,0),(-5.65,0)],.23)
t(I,['C1:1',(-8.55,-2.75),(-8.55,-.15),(-8.4,0)],.8)
t(I,['R1:1',(-10,3),(-10,0)],.26)
vra=(-9,5.6);via(I,vra)
t(I,['R1:1',vra],.26)
vrb=(-8.35,10.25);via(I,vrb)
t(I,[vra,(-8,7.1),(-8,9.1),vrb],.26,B)
t(I,[vrb,'R3:1'],.26)
t(O,['U1:18',(2.65,-1.25),(3.3,-.65),(4,-.65)],.30)
t(O,['U1:17',(2.65,-.75),(3.3,-.65)],.30)
t(O,[(4,-.65),(5,-.65),(5.65,0),'J2:1'],1.5)
t(O,['C3:1',(5.45,-2.6),(5.45,-1.2),(5.65,0)],.65)
# Local signals.
t(UV,['U1:6',(-2.8,1.25),(-3.6,2.0),(-5.0,2.0),'R1:2'],.22)
t(UV,['R1:2',(-6.45,3.3),(-6.45,3.65),'R2:1'],.22)
t(OV,['U1:7',(-1.75,2.7),(-3.2,3.8),(-4.225,5),'R4:1'],.22)
t(OV,['R4:1',(-4.7,7.45),(-5.7,7.45),'R3:2'],.22)
t('RAMP',['U1:9',(-.17,2.9),(-.17,3.1),'C2:1'],.20)
t('ILIM',['U1:10',(.25,2.82),(.95,3.65),'R5:1'],.20)
t(E,['U1:12',(1.25,2.7),(2.5,3.95),(2.5,5.45),'R6:1'],.22)
t(E,['R6:1',(3.075,8.0),'J5:1'],.22)
t(F,['U1:14',(2.26,.75),(2.72,1.21),(3.5,1.21),(4.2,1.8),(5.0,1.8),(6,2.5),'R7:2'],.22)
t(F,['R7:2',(7.2,2.725),(8.0,3.5),(8,5),'J6:1'],.22)
t(A,['R7:1',(6,7.6),(6.9,8.5),'J7:1'],.22)
# Kelvin/control ground necks to reference plane, and four reference EP vias.
for pin,pt in [('U1:8',(-.82,2.79)),('U1:15',(2.74,.24)),('R2:2',(-7.9,5.85)),('R4:2',(-2.28,6.75)),('R5:2',(1.0,6.75)),('R6:2',(5.25,6.0)),('C1:2',(-5.1,-4.4)),('C2:2',(-.55,6.1)),('C3:2',(8.5,-4.45))]:
 t(G,[pin,pt],.20 if not pin.startswith(('C1','C3')) else .6);via(G,pt)
for x in [-.55,.55]:
 for y in [-.55,.55]:via(G,(x,y),.6,.3)
# Two-layer compact ground-return coupon; fills are generated and saved.
outline=[(-14,-8),(14,-8),(14,12),(-14,12)]
for p,q in zip(outline,outline[1:]+outline[:1]):
 l=k.PCB_SHAPE();l.SetShape(k.SHAPE_T_SEGMENT);l.SetStart(v(p));l.SetEnd(v(q));l.SetLayer(k.Edge_Cuts);l.SetWidth(mm(.05));b.Add(l)
z=k.ZONE(b); z.SetLayer(B);z.SetNet(gnd());z.SetLocalClearance(mm(.28));z.SetPadConnection(k.ZONE_CONNECTION_FULL)
z.SetMinThickness(mm(.25))
o=z.Outline();o.NewOutline()
for p in outline:o.Append(v(p))
b.Add(z)
local=HERE/'Local_eFuse.pretty'
local.mkdir(exist_ok=True)
fp=k.FOOTPRINT(u)
fp.SetPosition(k.VECTOR2I(0,0))
for p in fp.Pads(): p.SetNetCode(0)
k.PCB_IO_MGR.FindPlugin(k.PCB_IO_MGR.KICAD_SEXP).FootprintSave(str(local),fp)

k.ZONE_FILLER(b).Fill(b.Zones())
k.SaveBoard(str(HERE/'PD6-eFuse-coupon.kicad_pcb'),b)
