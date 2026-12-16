"""Build an editable KiCad storage media-side electrical sheet; no footprint implied."""
import json
from hashlib import sha256
from pathlib import Path
from uuid import UUID
from ptl386h_storage_io import rows, SLOTS, contacts

def uid(s):
    return str(UUID(bytes=sha256(('386H_PD6_EDSFF_'+s).encode()).digest()[:16],version=5))

def q(s):
    return json.dumps(s,ensure_ascii=False)

def f(x):
    return f'{x:.3f}'

def make(out):
    project='PD6-386H-Storage-Media'
    path=f'/{uid("sheet")}'
    lib='PD6:EDSFF1C'
    font='(effects (font (size 1.27 1.27)))'
    lines=[f'(kicad_sch (version 20250114) (generator "pd6_storage_io") (uuid "{uid("sheet")}") (paper "A2")',
           f'(lib_symbols (symbol "{lib}" (pin_names (offset 0.8)) (exclude_from_sim yes) (in_bom no) (on_board no)',
           f'(property "Reference" "J" (at 0 40.64 0) {font})',
           f'(property "Value" "EDSFF1C" (at 0 38.1 0) {font})',
           '(symbol "EDSFF1C_0_1" (rectangle (start -19.05 34.29) (end 19.05 -36.83) (stroke (width 0.254) (type default)) (fill (type background))))',
           '(symbol "EDSFF1C_1_1"']
    for (side,i),(signal,_) in contacts():
        x=-21.59 if side=='A' else 21.59
        y=33.02-(i-1)*2.54
        lines.append(f'(pin passive line (at {f(x)} {f(y)} {0 if side=="A" else 180}) (length 2.54) (name {q(signal)} {font}) (number "{side}{i}" {font}))')
    lines += [')))']
    grouped=list(rows())
    for index,(slot,ref) in enumerate(SLOTS.items()):
        cx=(101.6,299.72,497.84)[index%3]
        cy=(114.3,254.0)[index//3]
        lines.extend([f'(symbol (lib_id "{lib}") (at {f(cx)} {f(cy)} 0) (unit 1) (in_bom no) (on_board no) (dnp no) (uuid "{uid(ref)}")',
          f'(property "Reference" "{ref}" (at {f(cx)} {f(cy-40.64)} 0) {font})',
          f'(property "Value" "{slot} EDSFF1C media edge" (at {f(cx)} {f(cy-38.1)} 0) {font})'])
        for group in grouped:
            if group[0]==ref:
                pin=group[5]
                lines.append(f'(pin "{pin}" (uuid "{uid(ref+pin)}"))')
        lines.extend([f'(instances (project "{project}" (path "{path}" (reference "{ref}") (unit 1)))))'])
        for group in grouped:
            if group[0]!=ref:
                continue
            pin,kind,net=group[5],group[7],group[8]
            left=pin[0]=='A'
            edge=cx+(-21.59 if left else 21.59)
            tip=edge+(-10.16 if left else 10.16)
            y=cy-33.02+(int(pin[1:])-1)*2.54
            if net:
                lines += [f'(wire (pts (xy {f(edge)} {f(y)}) (xy {f(tip)} {f(y)})) (stroke (width 0) (type default)) (uuid "{uid(ref+pin+"wire")}"))',
                          f'(label "{net}" (at {f(tip)} {f(y)} {180 if left else 0}) (effects (font (size 1 1)) (justify left bottom)) (uuid "{uid(ref+pin+"label")}"))']
            elif kind.startswith('no_connect'):
                lines.append(f'(no_connect (at {f(edge)} {f(y)}) (uuid "{uid(ref+pin+"nc")}"))')
    lines += [f'(text "MEDIA EDGE ONLY. CPU BGA / cable terminals and pending power & sideband circuits not released." (at 50.8 25.4 0) (effects (font (size 2 2)) (justify left)) (uuid "{uid("note")}"))',
              '(sheet_instances (path "/" (page "1")))',')']
    out.write_text('\n'.join(lines)+'\n')

if __name__=='__main__':
    make(Path('PD6-386H-Storage-Media.kicad_sch'))
