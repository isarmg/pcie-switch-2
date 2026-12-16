"""Electrical boundary: named Intel signals to known EDSFF contacts. No ball/connector invention."""
import csv
import re
import sys
from pathlib import Path
from ptl386h_contract import validate

SLOTS = {'L1':'J3','L2':'J4','L3':'J5','R1':'J6','R2':'J7','R3':'J8'}
FIELDS = ('ref','slot','root_port','port_width','pcie_generation','edsff_pin','edsff_signal',
          'direction','design_net','intel_logical_signal','cpu_ball','board_connector_pin')

def contacts():
    pins = {('A',n):('GND','return') for n in (1,2,3,4,5,6,13,16,19,22,25,28)}
    pins |= {('B',n):('GND','return') for n in (13,16,19,22,25,28)}
    pins |= {('B',n):('12V','to_media') for n in range(1,7)}
    A={7:('SMBCLK/I3CCLK','open'),8:('SMBDATA/I3CDATA','open'),9:('SMRST#','open'),
       10:('LED','open'),11:('CLKREQ#','sideband_pending'),12:('PRSNT0#','from_media'),
       14:('REFCLKn1','no_connect'),15:('REFCLKp1','no_connect')}
    B={7:('MFG','no_connect'),8:('RFU','no_connect'),9:('DUALPORTEN#','keep_deasserted_pending'),
       10:('PERST0#','to_media'),11:('3.3Vaux','to_media'),12:('PWRDIS','open'),
       14:('REFCLKn0','to_media'),15:('REFCLKp0','to_media')}
    pins |= {(s,n):v for s,group in [('A',A),('B',B)] for n,v in group.items()}
    for l,start in enumerate((17,20,23,26)):
        for offset,pol in enumerate(('n','p')):
            pins['A',start+offset]=(f'PER{pol}{l}','from_media')
            pins['B',start+offset]=(f'PET{pol}{l}','to_media')
    assert set(pins)=={(s,n) for s in 'AB' for n in range(1,29)}
    return sorted(pins.items())

def rows():
    targets=validate()
    for slot,ref in SLOTS.items():
        link=targets[slot]
        for (s,n),(edsff,kind) in contacts():
            intel=''
            net='GND' if kind=='return' else ''
            pair=re.fullmatch(r'PE([RT])([np])(\d)',edsff)
            if pair:
                side,pol,media_lane=pair.groups()
                lane=int(media_lane)
                if lane<len(link['wire_lane_subset']):
                    direction={'R':'RX','T':'TX'}[side]
                    intel=f"PCIE_{link['wire_lane_subset'][lane]}_{direction}_{pol.upper()}"
                    net=f'{slot}_{direction}{lane}_{pol.upper()}'
                else:
                    kind='no_connect_unused_x2'
            elif kind not in ('return','open','no_connect','keep_deasserted_pending'):
                net=f'{slot}_'+edsff.replace('#','_N').replace('.','V')
            yield ref,slot,link['root_port'],link['target_width'],link['generation'],f'{s}{n}',edsff,kind,net,intel,'',''

if __name__=='__main__':
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow(FIELDS)
    w.writerows(rows())
