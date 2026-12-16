"""Generate and validate the PD6 EDSFF media-side 1C connector contract.

No CPU ball coordinates or vendor harness terminals are inferred.
Source: published SNIA SFF-TA-1009 4.1a, Table 5-3 and Sections 5.1-5.3.
"""
import argparse
import csv
import json
from pathlib import Path

SLOTS = (
    ('J3', 'L1', 'G4-A',4), ('J4','L2','G5-0',5), ('J5','L3','G4-B',4),
    ('J6','R1','G4-C',4), ('J7','R2','G4-D',4), ('J8','R3','G4-E',4),
)

def contacts():
    a={i:('GND','return') for i in (1,2,3,4,5,6,13,16,19,22,25,28)}
    b={i:('GND','return') for i in (13,16,19,22,25,28)}
    b.update({i:('P12V_SLOT','to_media') for i in range(1,7)})
    a.update({7:('MGT_CLK','implementation_open'),8:('MGT_DATA','implementation_open'),
              9:('SMRST_N','implementation_open'),10:('LED','implementation_open'),
              11:('CLKREQ_N','open_drain_pending'),12:('PRSNT_N','from_media'),
              14:('REFCLK1_N','unused_single_port'),15:('REFCLK1_P','unused_single_port')})
    b.update({7:('MFG','not_connected'),8:('RFU','not_connected'),
              9:('DUALPORTEN_N','keep_deasserted_implementation_pending'),
              10:('PERST_N','to_media'),11:('P3V3_AUX_SLOT','to_media'),
              12:('PWRDIS','implementation_open'),
              14:('REFCLK_N','to_media'),15:('REFCLK_P','to_media')})
    for lane,n in enumerate((17,20,23,26)):
        for k,pol in enumerate(('N','P')):
            a[n+k]=(f'HOST_RX{lane}_{pol}','from_media')
            b[n+k]=(f'HOST_TX{lane}_{pol}','to_media')
    assert set(a)==set(b)==set(range(1,29))
    return {f'{side}{n}': value for side,group in (('A',a),('B',b)) for n,value in sorted(group.items())}

def make(out):
    out.mkdir(parents=True,exist_ok=True)
    pin=contacts()
    with (out/'PD6-EDSFF-56x6.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(('reference','physical_position','logical_root_candidate','pcie_generation_target',
                    'media_edge_contact','host_side_signal','direction_or_state','net_intent',
                    'cpu_ball','board_connector_contact'))
        for ref,pos,root,gen in SLOTS:
            for contact,(signal,direction) in pin.items():
                net='GND' if signal=='GND' else '' if direction in ('not_connected','unused_single_port') else f'{pos}_{signal}'
                w.writerow((ref,pos,root,gen,contact,signal,direction,net,'',''))
    pins=[]
    for i,(key,(signal,_)) in enumerate(pin.items()):
        left=i<28
        y=33.02-(i%28)*2.54
        x=-27.94 if left else 27.94
        pins.append(f'(pin passive line (at {x:.2f} {y:.2f} {0 if left else 180}) (length 2.54) '
                    f'(name "{signal}" (effects (font (size 1.0 1.0)))) '
                    f'(number "{key}" (effects (font (size 1.0 1.0)))))')
    symbol=[
        '(kicad_symbol_lib (version 20231120) (generator kicad_symbol_editor)',
        '(symbol "EDSFF_1C_MEDIA_SIDE" (pin_names (offset 0.7)) (exclude_from_sim yes) (in_bom no) (on_board no)',
        '(property "Reference" "J" (at 0 38.1 0) (effects (font (size 1.27 1.27))))',
        '(property "Value" "EDSFF_1C_MEDIA_SIDE" (at 0 35.56 0) (effects (font (size 1.27 1.27))))',
        '(property "Datasheet" "https://members.snia.org/document/dl/26837#page=20" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
        '(symbol "EDSFF_1C_MEDIA_SIDE_0_1" (rectangle (start -25.4 34.29) (end 25.4 -36.83) (stroke (width 0.254) (type default)) (fill (type background))))',
        '(symbol "EDSFF_1C_MEDIA_SIDE_1_1"',*pins,'))',' )','']
    (out/'PD6-EDSFF-1C.kicad_sym').write_text('\n'.join(symbol))
    result={'standard':'Published SFF-TA-1009 rev 4.1a, Table 5-3','snia':'https://members.snia.org/document/dl/26837',
            'slots':len(SLOTS),'media_contacts_each':len(pin),'total_media_contacts':len(SLOTS)*len(pin),
            'differential_pairs_each':{'tx':4,'rx':4,'common_reference_clock':1},
            'assigned_cpu_balls':0,'assigned_board_side_connector_pins':0,
            'released_for_power_on':False}
    (out/'EDSFF-contract-result.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True,type=Path)
    make(p.parse_args().out)
