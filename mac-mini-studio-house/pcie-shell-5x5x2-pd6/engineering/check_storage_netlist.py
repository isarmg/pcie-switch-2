"""Compare every labeled pin against a KiCad-exported XML netlist."""
import sys
from collections import defaultdict
import xml.etree.ElementTree as ET
from ptl386h_storage_io import rows, SLOTS

def check(filename):
    root=ET.parse(filename).getroot()
    if {n.get('ref') for n in root.findall('./components/comp')}!=set(SLOTS.values()):
        raise ValueError('Missing or unexpected media symbols')
    actual=defaultdict(set)
    for net in root.findall('./nets/net'):
        for node in net.findall('node'):
            actual[net.get('name').lstrip('/')].add((node.get('ref'),node.get('pin')))
    expected=defaultdict(set)
    for ref,_,_,_,_,pin,_,_,name,_,_,_ in rows():
        if name:
            expected[name].add((ref,pin))
    if {k:v for k,v in actual.items() if not k.startswith('unconnected-')}!=dict(expected):
        mismatch=[k for k in set(actual)|set(expected) if not k.startswith('unconnected-') and actual[k]!=expected[k]]
        raise ValueError(f'Net mismatches: {sorted(mismatch)}')
    print(f'{len(expected)} nets and {sum(map(len,expected.values()))} labeled pins match on six symbols.')

if __name__=='__main__':
    check(sys.argv[1])
