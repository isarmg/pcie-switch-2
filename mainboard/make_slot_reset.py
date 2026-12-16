"""Write the editable KiCad draft and independently check a KiCad XML export."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from uuid import UUID
import xml.etree.ElementTree as ET
from slot_reset import PARTS,PIN_NAMES,NETS

PROJECT='PD6-L1-PERST'
FONT='(effects (font (size 1.27 1.27)))'
ICS={'U2':(111.76,78.74),'U3':(266.70,78.74)}
PASS={'R21':(43.18,144.78),'R22':(101.60,144.78),'R23':(160.02,144.78),
      'R24':(218.44,144.78),'R25':(276.86,144.78),'R26':(335.28,144.78),
      'C21':(43.18,185.42),'C22':(101.60,185.42),'C23':(218.44,185.42),'C24':(276.86,185.42)}
POS={1:(-25.4,7.62),2:(-25.4,0),3:(-25.4,-7.62),
     6:(25.4,7.62),5:(25.4,0),4:(25.4,-7.62)}
SYMBOLS={'U2':PARTS['U2'][0],'U3':PARTS['U3'][0],**{r:r[0] for r in PASS}}
def q(s):return json.dumps(s)
def xy(x,y):return f'{x:.3f} {y:.3f}'
def uid(s):return str(UUID(bytes=sha256((PROJECT+s).encode()).digest()[:16],version=5))

def make(out):
    lines=[f'(kicad_sch (version 20250114) (generator "pd6_slot_reset") (uuid "{uid("sheet")}") (paper "A3")','(lib_symbols']
    for ref,pins in PIN_NAMES.items():
        part=SYMBOLS[ref]
        lines += [f'(symbol "PD6:{part}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)',
                  f'(property "Reference" "U" (at 0 17.78 0) {FONT})',
                  f'(property "Value" "{part}" (at 0 15.24 0) {FONT})',
                  f'(property "Datasheet" {q(PARTS[ref][1])} (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
                  f'(symbol "{part}_0_1" (rectangle (start -20.32 12.7) (end 20.32 -12.7) (stroke (width .254) (type default)) (fill (type background))))',
                  f'(symbol "{part}_1_1"']
        for n,(x,y) in POS.items():
            label,typ=pins[n]
            lines += [f'(pin {typ} line (at {xy(x,y)} {0 if x<0 else 180}) (length 5.08) (name {q(label)} {FONT}) (number "{n}" {FONT}))']
        lines+=['))']
    for kind in 'RC':
        shape=('(rectangle (start -1.016 2.54) (end 1.016 -2.54) (stroke (width .254) (type default)) (fill (type none)))'
               if kind=='R' else ' '.join(f'(polyline (pts (xy -2.032 {y}) (xy 2.032 {y})) (stroke (width .254) (type default)) (fill (type none)))' for y in (-.65,.65)))
        lines += [f'(symbol "PD6:{kind}" (pin_numbers hide) (pin_names hide) (in_bom yes) (on_board yes)',
                  f'(property "Reference" "{kind}" (at 3.81 1.27 0) {FONT})',
                  f'(property "Value" "{kind}" (at 3.81 -1.27 0) {FONT})',
                  f'(symbol "{kind}_0_1" {shape}) (symbol "{kind}_1_1"']
        for n,(y,rot) in enumerate([(5.08,270),(-5.08,90)],1):
            lines += [f'(pin passive line (at 0 {y} {rot}) (length {2.54 if kind=="R" else 4.43}) (name "~" {FONT}) (number "{n}" {FONT}))']
        lines+=['))']
    lines+=[')']
    for ref,(cx,cy) in (ICS|PASS).items():
        ic=ref in ICS
        dy,dv=(-17.78,-15.24) if ic else (-1.27,1.27)
        tx=cx if ic else cx+4.445
        e=FONT if ic else '(effects (font (size 1.27 1.27)) (justify left))'
        positions=POS if ic else {1:(0,5.08),2:(0,-5.08)}
        lines += [f'(symbol (lib_id "PD6:{SYMBOLS[ref]}") (at {xy(cx,cy)} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid "{uid(ref)}")',
                  f'(property "Reference" "{ref}" (at {xy(tx,cy+dy)} 0) {e})',
                  f'(property "Value" {q(PARTS[ref][0])} (at {xy(tx,cy+dv)} 0) {e})']
        for n in positions:lines += [f'(pin "{n}" (uuid "{uid(ref+str(n))}"))']
        lines += [f'(instances (project "{PROJECT}" (path "/{uid("sheet")}" (reference "{ref}") (unit 1)))))']
        for n,(rx,ry) in positions.items():
            x,y=cx+rx,cy-ry
            xt,yt=(x+(7.62 if rx>0 else -30.48),y) if ic else (x,y+(-3.81 if ry>0 else 3.81))
            rot=180 if rx<0 else 0
            lines += [f'(wire (pts (xy {xy(x,y)}) (xy {xy(xt,yt)})) (stroke (width 0) (type default)) (uuid "{uid(ref+str(n)+"w")}"))',
                      f'(label {q(NETS[ref][n])} (at {xy(xt,yt)} {rot}) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "{uid(ref+str(n)+"l")}"))']
    for n,msg in enumerate([
        'PD6 L1: E1.S socket-end 12 V undervoltage and PERST0# gating',
        'L1_12V senses the connector after the eFuse/transport drop; eFuse PG is not used.',
        'L1_HOST_READY: board 3.3 V logic, default low, refclock and platform prerequisites enforced upstream.',
        'L1_RST3V3 must stay regulated through eFuse inhibit and slot power decay; intermediate brownout is not qualified.',
        'J3 B10 = L1_PERST0_N; no hot-plug, harness or PCB sign-off. See PD6-L1-PERST.md.'
    ]):
        lines += [f'(text {q(msg)} (at 25.4 {25.4+5.08*n:.3f} 0) (effects (font (size 1.27 1.27)) (justify left)) (uuid "{uid(str(n)+"note")}"))']
    lines+=['(sheet_instances (path "/" (page "1")))',' )']
    out.write_text('\n'.join(lines)+'\n',encoding='utf-8')

def verify(path):
    doc=ET.parse(path).getroot()
    comps={c.attrib['ref']:c.findtext('value') for c in doc.findall('./components/comp')}
    if comps!={r:v[0] for r,v in PARTS.items()}:raise ValueError(comps)
    actual={n.attrib['name'].lstrip('/'):{(p.attrib['ref'],p.attrib['pin']) for p in n.findall('node')} for n in doc.findall('./nets/net')}
    expected=defaultdict(set)
    for ref,pins in NETS.items():
        for n,net in pins.items():expected[net].add((ref,str(n)))
    if actual!=expected:
        raise ValueError({k:(actual.get(k),expected.get(k)) for k in actual.keys()|expected.keys() if actual.get(k)!=expected.get(k)})
    print(f'{len(comps)} components, {len(actual)} nets, {sum(map(len,actual.values()))} pin nodes matched.')

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--verify',type=Path)
    a=a.parse_args()
    verify(a.verify) if a.verify else make(Path(PROJECT+'.kicad_sch'))
