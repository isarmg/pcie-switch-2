#!/usr/bin/env python3
"""Repeatable RC coupon simulation with libngspice; no BQ76942 model."""
import ctypes as c
import ctypes.util
import itertools
import json
import re

CALL=c.CFUNCTYPE(c.c_int,c.c_char_p,c.c_int,c.c_void_p)
log=[]
@CALL
def output(s,_id,_data):
    log.append(s.decode())
    return 0
lib=c.CDLL(ctypes.util.find_library("ngspice"))
lib.ngSpice_Init.argtypes=[CALL]+[c.c_void_p]*6
lib.ngSpice_Circ.argtypes=[c.POINTER(c.c_char_p)]
lib.ngSpice_Command.argtypes=[c.c_char_p]
assert lib.ngSpice_Init(output,None,None,None,None,None,None)==0

def simulate(rp,rn,cap,amplitude):
    log.clear()
    lines=[
        "Storage Mini BQ76942 differential RC coupon",
        f"VP KP 0 PULSE(0 {amplitude/2} 1u 10n 10n 1m 2m)",
        f"VN KN 0 PULSE(0 {-amplitude/2} 1u 10n 10n 1m 2m)",
        f"RP KP SRP {rp}",f"RN KN SRN {rn}",f"C1 SRP SRN {cap}",
        "RLOAD SRP SRN 1G",
        "EDELTA VD 0 SRP SRN 1",
        ".tran 100n 200u",
        f".meas tran t99 WHEN v(VD)={amplitude*.99} {'rise' if amplitude>0 else 'fall'}=1",
        ".meas tran vend FIND v(VD) AT=200u",
        ".end",
    ]
    arr=(c.c_char_p*(len(lines)+1))(*(l.encode() for l in lines),None)
    if lib.ngSpice_Circ(arr)!=0 or lib.ngSpice_Command(b"run")!=0:
        raise RuntimeError(log)
    report="\n".join(log)
    def read(key):
        m=re.search(rf"\b{key}\s*=\s*([+-.eE0-9]+)",report)
        if m is None:
            raise RuntimeError(report)
        return float(m[1])
    t99=read("t99")-1e-6
    vend=read("vend")
    assert abs(t99-4.60517*(rp+rn)*cap)<.25e-6
    assert abs(vend-amplitude)<.01*abs(amplitude)
    return {"r_plus_ohm":rp,"r_minus_ohm":rn,"c_nF":round(cap*1e9,4),
            "step_mV":round(amplitude*1e3,6),"t99_us":round(t99*1e6,4),"end_mV":round(vend*1e3,6)}

if __name__=="__main__":
    # A 1 mΩ shunt is MODEL ONLY; no battery/load current flows in the coupon.
    # 100 W SYS at 10 V and 90% assumed path efficiency gives 11.11 A.
    amps=100/10/.9
    r=[99,101]
    rows=[simulate(100,100,100e-9,amps/1000)]
    rows.extend(simulate(a,b,cval,d) for a,b,cval,d in
                itertools.product(r,r,[90e-9,110e-9],[amps/1000,-.003]))
    times=[j["t99_us"] for j in rows]
    print(json.dumps({"model":"differential RC; no parasitics or monitor protection timing",
          "cases":len(rows),"nominal_t99_us":times[0],"range_t99_us":[min(times),max(times)],
          "results":rows},indent=2))
