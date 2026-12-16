"""Generate the EPR-only, downstream eFuse sheet and executable design checks."""
from hashlib import sha256
from pathlib import Path
from uuid import UUID
from itertools import product
from collections import defaultdict
import argparse
import json
import xml.etree.ElementTree as ET

PART="TPS26630RGER"
PROJECT="PD6-EPR-48V-eFuse"
TI="https://www.ti.com/lit/ds/symlink/tps2663.pdf"
S="(effects (font (size 1.27 1.27)))"
H="(effects (font (size 1.27 1.27)) (hide yes))"
PIN_NAMES={1:"IN",2:"IN",3:"B_GATE",4:"DRV",5:"IN_SYS",6:"UVLO",7:"OVP",8:"GND",
    9:"dVdT",10:"ILIM",11:"MODE",12:"SHDN",13:"IMON",14:"FLT",15:"PGTH",16:"PGOOD",
    17:"OUT",18:"OUT",25:"EP"}
PIN_NAMES.update({i:"NC" for i in range(19,25)})
TYPES={1:"power_in",2:"power_in",5:"power_in",8:"power_in",14:"open_collector",16:"open_collector",
       17:"power_out",18:"passive",25:"power_in"}
for p in (6,7,11,12,15):TYPES[p]="input"
for p in range(19,25):TYPES[p]="no_connect"
N={1:"EPR_VBUS_AUTH",2:"EPR_VBUS_AUTH",5:"EPR_VBUS_AUTH",6:"UV_BIAS",7:"OV_BIAS",8:"GND",
   9:"RAMP",10:"ILIM",12:"EPR_EN",14:"EPR_FAULT_N",15:"GND",17:"EPR_BUS_OUT",18:"EPR_BUS_OUT",25:"GND"}
PASSIVES={
"R1": ("332k 1%", "EPR_VBUS_AUTH","UV_BIAS"),
"R2": ("10k 1%", "UV_BIAS","GND"),
"R3": ("442k 1%", "EPR_VBUS_AUTH","OV_BIAS"),
"R4": ("10k 1%", "OV_BIAS","GND"),
"R5": ("3.32k 0.1%", "ILIM","GND"),
"R6": ("10k 1% default OFF","EPR_EN","GND"),
"R7": ("10k 1%", "AON_3V3","EPR_FAULT_N"),
"C1": ("1u 100V effective >=0.1u","EPR_VBUS_AUTH","GND"),
"C2": ("10n 25V X7R effective 8-12n","RAMP","GND"),
"C3": ("1u 100V effective >=0.1u","EPR_BUS_OUT","GND")}
FLAGS={"#FLG01":"EPR_VBUS_AUTH","#FLG02":"GND","#FLG03":"AON_3V3"}
PLACEMENTS={r: (41.91+(i%3)*52.07,77.47+(i//3)*30.48) for i,r in enumerate(PASSIVES)}

def uid(s):return str(UUID(bytes=sha256((PROJECT+s).encode()).digest()[:16],version=5))
def js(s):return json.dumps(s)
def xy(x,y):return f"{x:.3f} {y:.3f}"
def pinpos(i):return (-27.94,30.48-5.08*(i-1)) if i<=13 else (27.94,30.48-5.08*(i-14))
def line(obj,s,x,y,rot,justify=""):
    obj.append(f'(property {js(s[0])} {js(s[1])} (at {xy(x,y)} {rot}) (effects (font (size 1.27 1.27)){justify}))')
def wire(lines,ref,pt,tail,net,rot):
    x,y=pt; xt,yt=tail
    lines.append(f'(wire (pts (xy {xy(x,y)}) (xy {xy(xt,yt)})) (stroke (width 0) (type default)) (uuid "{uid(ref+"w")}"))')
    lines.append(f'(label {js(net)} (at {xy(xt,yt)} {rot}) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "{uid(ref+"l")}"))')

def draw(out):
    pts=range(1,26)
    lines=[f'(kicad_sch (version 20250114) (generator "pd6_epr_front") (uuid "{uid("sheet")}") (paper "A3")',
       '(lib_symbols',
       f'(symbol "PD6_EPR:{PART}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)',
       f'(property "Reference" "U" (at 0 36 0) {S}) (property "Value" "{PART}" (at 0 34 0) {S})',
       f'(property "Datasheet" "{TI}" (at 0 0 0) {H})',
       f'(symbol "{PART}_0_1" (rectangle (start -22.86 32.5) (end 22.86 -32.5) (stroke (width .254) (type default)) (fill (type background))))',
       f'(symbol "{PART}_1_1"']
    for i in pts:
        x,y=pinpos(i)
        lines.append(f'(pin {TYPES.get(i,"passive")} line (at {xy(x,y)} {0 if x<0 else 180}) (length 5.08) (name {js(PIN_NAMES[i])} {S}) (number "{i}" {S}))')
    lines+=["))"]
    for typ in "RC":
        g='(rectangle (start -1.016 2.54) (end 1.016 -2.54) (stroke (width .254) (type default)) (fill (type none)))'
        if typ=="C":
            g=' '.join(f'(polyline (pts (xy -2.032 {y}) (xy 2.032 {y})) (stroke (width .254) (type default)) (fill (type none)))' for y in (-.65,.65))
        lines += [f'(symbol "PD6_EPR:{typ}" (pin_numbers hide) (pin_names hide) (in_bom yes) (on_board yes)',
                  f'(property "Reference" "{typ}" (at 3.81 1.27 0) {S}) (property "Value" "{typ}" (at 3.81 -1.27 0) {S})',
                  f'(symbol "{typ}_0_1" {g}) (symbol "{typ}_1_1"']
        for n,(y,rot) in enumerate([(5.08,270),(-5.08,90)],1):
            lines.append(f'(pin passive line (at 0 {y} {rot}) (length {2.54 if typ=="R" else 4.43}) (name "~" {S}) (number "{n}" {S}))')
        lines+=["))"]
    lines += [f'(symbol "PD6_EPR:UPSTREAM_FLAG" (pin_numbers hide) (pin_names hide) (in_bom no) (on_board no)',
      f'(property "Reference" "#FLG" (at 0 0 0) {H}) (property "Value" "UPSTREAM_FLAG" (at 0 3 0) {S})',
      '(symbol "UPSTREAM_FLAG_0_1" (polyline (pts (xy 0 0) (xy 0 2) (xy 2 2) (xy 0 4) (xy -2 2) (xy 0 2)) (stroke (width .254) (type default)) (fill (type none))))',
      f'(symbol "UPSTREAM_FLAG_1_1" (pin power_out line (at 0 0 90) (length 0) (name "~" {S}) (number "1" {S}))))',')']
    lib=[x.replace('(symbol "PD6_EPR:', '(symbol "') if x.startswith('(symbol "PD6_EPR:') else x for x in lines[2:-1]]
    out.with_name("PD6_EPR.kicad_sym").write_text(chr(10).join(["(kicad_symbol_lib (version 20250114) (generator pd6_epr_front)",*lib,")"])+chr(10))
    out.with_name("sym-lib-table").write_text('(sym_lib_table (version 7) (lib (name "PD6_EPR")(type "KiCad")(uri "${KIPRJMOD}/PD6_EPR.kicad_sym")(options "")(descr "PD6 EPR native symbols")))'+chr(10))
    cx,cy=245.11,104.14
    def inst(ref,lib,value,x,y,pins,flag=False):
        f="no" if flag else "yes"
        lines.append(f'(symbol (lib_id "PD6_EPR:{lib}") (at {xy(x,y)} 0) (unit 1) (in_bom {f}) (on_board {f}) (dnp no) (uuid "{uid(ref)}")')
        if flag:
            lines.append(f'(property "Reference" "{ref}" (at {xy(x,y)} 0) {H})')
            line(lines,("Value",value),x,y-5,0)
        else:
            line(lines,("Reference",ref),x+(0 if ref=="U1" else 4.4),y-(36 if ref=="U1" else 1.27),0)
            line(lines,("Value",value),x+(0 if ref=="U1" else 4.4),y-(34 if ref=="U1" else -1.27),0)
        for n in pins:lines.append(f'(pin "{n}" (uuid "{uid(ref+str(n))}"))')
        lines.append(f'(instances (project "{PROJECT}" (path "/{uid("sheet")}" (reference "{ref}") (unit 1)))))')
    inst("U1",PART,PART,cx,cy,pts)
    for i in pts:
        rx,ry=pinpos(i); x,y=cx+rx,cy-ry
        if i in N:wire(lines,"U1"+str(i),(x,y),(x+(12.7 if rx>0 else -12.7),y),N[i],0 if rx>0 else 180)
        else:lines.append(f'(no_connect (at {xy(x,y)}) (uuid "{uid("nc"+str(i))}"))')
    for ref,(value,a,b) in PASSIVES.items():
        x,y=PLACEMENTS[ref]
        inst(ref,ref[0],value,x,y,[1,2])
        wire(lines,ref+"1",(x,y-5.08),(x,y-8.89),a,0)
        wire(lines,ref+"2",(x,y+5.08),(x,y+8.89),b,0)
    for k,(ref,net) in enumerate(FLAGS.items()):
        x,y=326.39,69.85+k*22.86
        inst(ref,"UPSTREAM_FLAG","UPSTREAM_SUPPLY",x,y,[1],True)
        wire(lines,ref,(x,y),(x+11.43,y),net,0)
    notes=[
      "PD6 EPR 48 V: post-contract eFuse / OV-UV / controlled ramp; ONLY feeds main EPR buck",
      "EPR_VBUS_AUTH: upstream certified-candidate isolation and reverse blocking are NOT in this sheet.",
      "EPR_EN must be driven high by trusted AON supervisor only after EPR and fault checks; hardware default OFF.",
      "Mode open latches faults. PGTH grounded disables fast recovery. EPR_FAULT_N is telemetry.",
      "This sheet is not the requested 5 A regulator, and is not a USB interface compliance release."]
    for i,n in enumerate(notes):lines.append(f'(text {js(n)} (at 23 {20+i*5.08:.3f} 0) (effects (font (size 1.27 1.27)) (justify left)) (uuid "{uid("note"+str(i))}"))')
    lines+=['(sheet_instances (path "/" (page "1")))',' )']
    out.write_text(chr(10).join(lines)+chr(10))

def check_netlist(xml):
    root=ET.parse(xml).getroot()
    expected=defaultdict(set)
    for i,n in N.items():expected[n].add(("U1",str(i)))
    for r,(_,a,b) in PASSIVES.items():
        expected[a].add((r,"1"));expected[b].add((r,"2"))
    raw={n.attrib['name'].lstrip('/'):{(p.attrib['ref'],p.attrib['pin']) for p in n.findall('node') if not p.attrib['ref'].startswith('#')} for n in root.findall('./nets/net')}
    actual={n:v for n,v in raw.items() if v and not n.startswith("unconnected-")}
    if actual!=expected:raise AssertionError((actual,dict(expected)))
    return {'nets':len(actual),'pins':sum(map(len,actual.values()))}

def divider(rt,rb,th):
    return [v*(1+(rt*(1+x))/(rb*(1+y)))+i*rt*(1+x)
            for v,x,y,i in product(th,[-.01,.01],[-.01,.01],[-150e-9,150e-9])]
def limits():
    bounds=lambda t:[round(min(t),3),round(max(t),3)]
    uv=divider(332000,10000,(1.176,1.224)); ov=divider(442000,10000,(1.176,1.224))
    uf=divider(332000,10000,(1.09,1.15)); of=divider(442000,10000,(1.09,1.15))
    # Interpolated engineering spread, not a TI guarantee at exactly 3.32 kOhm.
    il=[18/r*f for r,f in product([3.32*.999,3.32*1.001],[.92,1.08])]
    slews=[g*i/c for g,i,c in product([23.5,26],[1.775e-6,2.225e-6],[8e-9,12e-9])]
    assert max(uv)<45.6<50.4<min(ov) and max(ov)<60
    assert max(uf)<45.6 and min(of)>45.6
    assert 1.15<1.176 # hysteresis holds on the same unit; population corners can overlap
    assert min(il)>4.8 and max(il)<6
    assert max(slews)*22e-6<.17
    return {'uvlo_rise_V':bounds(uv),'uvlo_fall_V':bounds(uf),'ovp_rise_V':bounds(ov),'ovp_fall_V':bounds(of),
     'efuse_current_A_engineering_spread_not_PD_limit':bounds(il),
     'ramp_48V_ms':bounds([48000/v for v in slews]),'max_inrush_A_for_22uF_and_load_off':round(max(slews)*22e-6,3),
     'hot_fet_conduction_W_at_4p8A_using_53mOhm':round(4.8**2*.053,3)}
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--verify");r=a.parse_args()
    if r.verify:print(json.dumps({'netlist':check_netlist(r.verify),'corners':limits()},indent=2))
    else:draw(Path(PROJECT+".kicad_sch"))
