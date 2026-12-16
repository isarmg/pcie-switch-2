"""Write a KiCad single-slot eFuse circuit and validate its exported XML netlist."""
from hashlib import sha256
from pathlib import Path
from uuid import UUID
import json
import sys
import xml.etree.ElementTree as ET
from slot_efuse import BOM, NETS

PART='TPS259474LRPWR'
PROJECT='PD6-L1-12V-eFuse'
PINS={
 1:('EN/UVLO','input'),2:('OVLO','input'),3:('PG','open_collector'),
 4:('PGTH','input'),5:('IN','power_in'),6:('OUT','power_out'),
 7:('dVdT','passive'),8:('GND','power_in'),9:('ILM','passive'),10:('ITIMER','passive')
}
# Layout in the drawing only; no impedance or routing is implied.
PLACEMENTS={
 'U1':(137.16,88.90),
 'R1':(25.4,62.23),'R2':(55.88,62.23),'R3':(25.4,86.36),'R4':(55.88,86.36),
 'R5':(210.82,62.23),'R6':(241.30,62.23),'R7':(210.82,86.36),'R8':(241.30,86.36),
 'C1':(25.4,110.49),'C2':(55.88,110.49),'C3':(210.82,110.49),'C4':(241.30,110.49)
}
FONT='(effects (font (size 1.27 1.27)))'
def q(s):return json.dumps(s)
def xyz(x,y):return f'{x:.3f} {y:.3f}'
def uid(s):return str(UUID(bytes=sha256((PROJECT+s).encode()).digest()[:16],version=5))

def pin_positions():
    return {i:(-22.86 if i<=5 else 22.86,(2-((i-1)%5))*5.08) for i in PINS}

def make(out):
    lines=[f'(kicad_sch (version 20250114) (generator "pd6_slot_efuse") (uuid "{uid("sheet")}") (paper "A3")',
           '(lib_symbols',
           f'(symbol "PD6:{PART}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)',
           f'(property "Reference" "U" (at 0 17.78 0) {FONT})',
           f'(property "Value" "{PART}" (at 0 15.24 0) {FONT})',
           f'(property "Datasheet" "https://www.ti.com/lit/ds/symlink/tps25947.pdf" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
           f'(symbol "{PART}_0_1" (rectangle (start -17.78 12.7) (end 17.78 -12.7) (stroke (width .254) (type default)) (fill (type background))))',
           f'(symbol "{PART}_1_1"']
    for num,(x,y) in pin_positions().items():
        name,kind=PINS[num]
        lines.append(f'(pin {kind} line (at {xyz(x,y)} {0 if x<0 else 180}) (length 5.08) (name {q(name)} {FONT}) (number "{num}" {FONT}))')
    lines+=['))']
    for typ in 'RC':
        if typ=='R':
            g='(rectangle (start -1.016 2.54) (end 1.016 -2.54) (stroke (width .254) (type default)) (fill (type none)))'
        else:
            g=' '.join(f'(polyline (pts (xy -2.032 {y}) (xy 2.032 {y})) (stroke (width .254) (type default)) (fill (type none)))' for y in (-.65,.65))
        lines += [f'(symbol "PD6:{typ}" (pin_numbers hide) (pin_names hide) (in_bom yes) (on_board yes)',
                  f'(property "Reference" "{typ}" (at 3.81 1.27 0) {FONT}) (property "Value" "{typ}" (at 3.81 -1.27 0) {FONT})',
                  f'(symbol "{typ}_0_1" {g}) (symbol "{typ}_1_1"']
        for n,(y,rot) in enumerate([(5.08,270),(-5.08,90)],1):
            lines += [f'(pin passive line (at 0 {y} {rot}) (length {2.54 if typ=="R" else 4.43}) (name "~" {FONT}) (number "{n}" {FONT}))']
        lines+=['))']
    lines+=[')']
    for ref,(cx,cy) in PLACEMENTS.items():
        isl=ref=='U1'
        kind=PART if isl else ref[0]
        value=PART if isl else BOM[ref][1]
        pins={str(n):xys for n,xys in pin_positions().items()} if isl else {'1':(0,5.08),'2':(0,-5.08)}
        nets={n:NETS[ref][n] for n in pins} if isl else dict(zip(pins,NETS[ref],strict=True))
        dx=0 if isl else 4.445
        justify='' if isl else ' (justify left)'
        lines += [f'(symbol (lib_id "PD6:{kind}") (at {xyz(cx,cy)} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid "{uid(ref)}")',
                  f'(property "Reference" "{ref}" (at {xyz(cx+dx,cy-(17.78 if isl else 1.27))} 0) (effects (font (size 1.27 1.27)){justify}))',
                  f'(property "Value" "{value}" (at {xyz(cx+dx,cy-(15.24 if isl else -1.27))} 0) (effects (font (size 1.27 1.27)){justify}))']
        for n in pins:
            lines += [f'(pin "{n}" (uuid "{uid(ref+n)}"))']
        lines += [f'(instances (project "{PROJECT}" (path "/{uid("sheet")}" (reference "{ref}") (unit 1)))))']
        for n,(rx,ry) in pins.items():
            x,y=cx+rx,cy-ry
            if isl:
                xt,yt=x+(10.16 if rx>0 else -10.16),y
                rot=0 if rx>0 else 180
            else:
                xt,yt=x,y+(-3.81 if ry>0 else 3.81)
                rot=0
            lines += [f'(wire (pts (xy {xyz(x,y)}) (xy {xyz(xt,yt)})) (stroke (width 0) (type default)) (uuid "{uid(ref+n+"w")}"))',
                      f'(label "{nets[n]}" (at {xyz(xt,yt)} {rot}) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "{uid(ref+n+"l")}"))']
    for n,msg in enumerate([
        'E1.S L1 / 25 W: 12 V overcurrent, OVLO and controlled ramp',
        'L1_12V joins the six B1–B6 contacts of the separate media sheet via the unselected harness.',
        'L1_PG_MON is telemetry only. A fail-safe reset supervisor and hardware default inhibit belong to the top-level design.',
        'No hot-plug, harness pinout, independent A/B rail sign-off or power-on release. See PD6-L1-EFUSE.md.'
    ]):
        lines += [f'(text {q(msg)} (at 25.4 {25.4+6.35*n:.3f} 0) (effects (font (size 1.27 1.27)) (justify left)) (uuid "{uid(str(n)+"note")}"))']
    lines+=['(sheet_instances (path "/" (page "1")))',' )']
    out.write_text('\n'.join(lines)+'\n')

def expected():
    e={}
    for ref,pins in NETS.items():
        pins=pins if isinstance(pins,dict) else {str(i):net for i,net in enumerate(pins,1)}
        for n,net in pins.items():e.setdefault(net,set()).add((ref,n))
    return e

def verify(filepath):
    root=ET.parse(filepath).getroot()
    comps={c.attrib['ref']:c.findtext('value') for c in root.findall('./components/comp')}
    vals={r:v[1] for r,v in BOM.items()}|{'U1':PART}
    if comps!=vals:raise ValueError((comps,vals))
    act={n.attrib['name'].lstrip('/'):{(p.attrib['ref'],p.attrib['pin']) for p in n.findall('node')} for n in root.findall('./nets/net')}
    e=expected()
    if act!=e:raise ValueError([(k,act.get(k),e.get(k)) for k in set(e)|set(act) if act.get(k)!=e.get(k)])
    print(f'{len(comps)} components and {len(act)} nets match all {sum(map(len,act.values()))} pin nodes.')

if __name__=='__main__':
    if len(sys.argv)>1:
        verify(sys.argv[1])
    else:
        make(Path(PROJECT+'.kicad_sch'))
