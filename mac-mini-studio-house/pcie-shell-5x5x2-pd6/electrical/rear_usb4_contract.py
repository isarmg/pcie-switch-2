"""PD6 two-rear-port CPU-side signal audit; no harness or connector pinout guessed."""
import argparse
import csv
import json
from pathlib import Path
from intel_ballmap import source

def make(xlsx,out):
    balls,_,_=source(xlsx)
    signatures={signal:(ball,direction,group) for ball,(signal,direction,group,_,_) in balls.items()
                if signal.startswith(('TCP0_','USB2P_','USB2N_','TCP_RCOMP'))}
    expected_tcp0={f'TCP0_{s}_{p}' for s in ('TX0','TX1','TXRX0','TXRX1','AUX') for p in ('P','N')}
    assert {k for k in signatures if k.startswith('TCP0_')}==expected_tcp0
    results=[]
    for n in sorted(expected_tcp0|{'TCP_RCOMP'}):
        ball,io,group=signatures[n]
        k='retimer_or_CC_configuration_pending'
        if '_AUX' in n:k='DP_AUX_SBU_orientation_and_bias_pending'
        if n=='TCP_RCOMP':k='PHY_compensation_not_a_receptacle_wire'
        results.append(('J1','data',n,ball,io,k,''))
    for i in range(1,11):
        for polarity in ('P','N'):
            n=f'USB2{polarity}_{i}'
            ball,io,group=signatures[n]
            results.append(('J1','data',n,ball,io,'candidate_usb2_pair_not_assigned',''))
    for n in ('CC1','CC2','VBUS_EPR','GND','CONNECTOR_SHELL'):
        results.append(('J2','EPR_sink',n,'','','no_CPU_HS_path_assigned',''))
    out.mkdir(parents=True,exist_ok=True)
    with (out/'PD6-rear-USB-cpu-boundary.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(('port','role','signal_or_net_intent','cpu_ball','cpu_default_io','validation_gate','harness_pin'))
        w.writerows(results)
    assert len({r[3] for r in results if r[3]})==31
    with (out/'rear-usb4-audit.json').open('w') as f:
        json.dump({'status':'reference only; no USB4 / EPR certification',
                   'tcp0_differential_pairs':5,'usb2_pair_candidates':10,
                   'J2_CPU_direct_ball_count':0,'harness_pins_frozen':0,
                   'position_from_host_CAD':{'USB-C_X_mm':[-38.1,38.1],'USB-C_Z_mm':25.4,'orientation':'vertical'},
                   'source':'https://cdrdv2-public.intel.com/842704/842704-002.pdf#page=172'},f,indent=2)
        f.write('\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('workbook',type=Path)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();make(a.workbook,a.out)
