"""Verify actual PCB against the source XML; estimate cropped trace DC loss."""
from pathlib import Path
import json
import math
import sys
import xml.etree.ElementTree as ET
import pcbnew as k

here=Path(__file__).resolve().parent
input_xml=Path(sys.argv[1])
b=k.LoadBoard(str(here/'PD6-eFuse-coupon.kicad_pcb'))
assert b.GetCopperLayerCount()==2
items={f.GetReference(): f for f in b.GetFootprints()}
pads={(ref,p.GetNumber()):p for ref,f in items.items() for p in f.Pads() if p.GetNumber()}
expected={}
for rule in ET.parse(input_xml).findall('./nets/net'):
    name=rule.attrib['name'].lstrip('/')
    for node in rule.findall('node'):
        ref,pin=node.attrib['ref'],node.attrib['pin']
        if name.startswith('unconnected-') or ref.startswith('#'):continue
        if ref=='U1' or ref[:1] in {'R','C'}:expected[(ref,pin)]=name
assert len(expected)==34 and len(set(expected.values()))==10,expected
actual={key:p.GetNetname() for key,p in pads.items() if p.GetNetname() and not key[0].startswith('J')}
assert actual==expected,(set(actual.items())-set(expected.items()),set(expected.items())-set(actual.items()))
jmap={'J1':'EPR_VBUS_AUTH','J2':'EPR_BUS_OUT','J3':'GND','J4':'GND','J5':'EPR_EN','J6':'EPR_FAULT_N','J7':'AON_3V3'}
assert {ref:p.GetNetname() for (ref,n),p in pads.items() if ref.startswith('J')}==jmap
def point(p):return p.x,p.y
segs={}
for t in b.GetTracks():
    if t.GetLayer()!=k.F_Cu or isinstance(t,k.PCB_VIA):continue
    key=(t.GetNetname(),frozenset((point(t.GetStart()),point(t.GetEnd()))))
    assert key not in segs,key
    segs[key]=(t.GetLength()/1e6,t.GetWidth()/1e6)
def pos(x,y):return(round((50+x)*1e6),round((50+y)*1e6))
def pp(ref,n):return point(pads[ref,str(n)].GetPosition())
def resistance(n,points,rho):
    return sum(rho*L/W for p,q in zip(points,points[1:]) for L,W in [segs[n,frozenset((p,q))]])
def eval_one(n,sgn,j,a,c,rho):
    m=pos(sgn*3.3,-.65)
    r1=resistance(n,[pp('U1',a),pos(sgn*2.65,-1.25),m],rho)
    r2=resistance(n,[pp('U1',c),pos(sgn*2.65,-.75),m],rho)
    trunk=resistance(n,[m,pos(sgn*4,-.65),pos(sgn*5,-.65),pos(sgn*5.65,0),pp(j,1)],rho)
    total=trunk+(r1*r2)/(r1+r2)
    return {'copper_mOhm':round(total*1e3,5),'branch_currents_A_at_4p8A':[round(4.8*r2/(r1+r2),5),round(4.8*r1/(r1+r2),5)],'copper_W_at_4p8A':round(total*4.8**2,5)}
corners=[]
for C in (20,70,100):
    for um in (35,28):
        rho=.01724*(1+.00393*(C-20))/(um/1000)/1000 # Ohm/square, 20°C copper
        bands={n:eval_one(n,sg,j,a,c,rho) for n,sg,j,a,c in [('EPR_VBUS_AUTH',-1,'J1',1,2),('EPR_BUS_OUT',1,'J2',18,17)]}
        total=sum(v['copper_mOhm'] for v in bands.values())
        corners.append({'temperature_C':C,'assumed_finished_copper_um':um,'nets':bands,
            'trace_only_total_drop_V_at_4p8_A':round(total*4.8/1e3,5),'trace_only_total_W_at_4p8_A':round(total*4.8**2/1e3,5)})
f=b.GetBoardEdgesBoundingBox()
assert abs(f.GetWidth()/1e6-28)<.06 and abs(f.GetHeight()/1e6-20)<.06
r={'pcb_pad_overlay':{'matched_original_pins':len(expected),'nets':len(set(expected.values())),'bench_lands':len(jmap)},
   'copper_tracks':len([t for t in b.GetTracks() if not isinstance(t,k.PCB_VIA)]),
   'vias':len([t for t in b.GetTracks() if isinstance(t,k.PCB_VIA)]),
   'outline_mm':[28,20],
   'estimation_only':'Centre-line sheet resistance; equal electrical potentials at two same-package terminals, no pad/current crowding, copper temperature presumed, no package/contact/ground terms.',
   'dc_path':corners}
assert corners[0]['trace_only_total_W_at_4p8_A']<corners[-1]['trace_only_total_W_at_4p8_A']
print(json.dumps(r,indent=2))
