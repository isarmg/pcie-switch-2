#!/usr/bin/env python3
"""Static two-branch constant-power calculation for the routed feed.
No source impedance, switching converter, inductance, vias, pad/contact loss or thermal solver.
"""
import itertools
import json
import math
from make_vrm_feed import PATHS

def length(points):
    return sum(math.dist(a,b) for a,b in zip(points,points[1:]))

def resistances(temp_c, copper_um):
    sums=[0.,0.,0.]
    for key in ("SYS20_VRM_FEED","SYS_VRM_RETURN"):
        _,w,(cpu,mem)=PATHS[key]
        rho=1.724e-8*(1+.00393*(temp_c-20))
        r_mm=rho/(w*1e-3*copper_um*1e-6)*1e-3
        sums[0]+=length(cpu[:2])*r_mm
        sums[1]+=length(cpu[1:])*r_mm
        sums[2]+=length(mem)*r_mm
    return tuple(sums)

def run(source_v,temp_c,copper_um,cpu_w,mem_w):
    rc,r1,r2=resistances(temp_c,copper_um)
    v1=v2=source_v
    for _ in range(100):
        i1=cpu_w/v1
        i2=mem_w/v2
        bus=source_v-(i1+i2)*rc
        a,b=bus-i1*r1,bus-i2*r2
        if min(a,b)<=0:
            raise ValueError("voltage collapse outside model window")
        if max(abs(a-v1),abs(b-v2))<1e-12:
            loss=(i1+i2)**2*rc+i1**2*r1+i2**2*r2
            assert abs(source_v*(i1+i2)-(cpu_w+mem_w+loss))<1e-8
            return dict(src_V=source_v,temp_C=temp_c,copper_um=copper_um,cpu_W=cpu_w,mem_W=mem_w,
                cpu_V=v1,mem_V=v2,copper_loss_W=loss,cpu_A=i1,mem_A=i2,copper_R_ohm=[rc,r1,r2])
        v1,v2=a,b
    raise ValueError("no high-voltage equilibrium")

if __name__=="__main__":
    sweep=[run(v,t,c,p,q) for v,t,c,p,q in itertools.product(
        (19.,20.,21.),(25.,85.),(35.,70.),(30/.88,50/.85),(6/.88,12/.85))]
    assert len(sweep)==48
    assert run(20,25,35,0,0)["copper_loss_W"]==0
    assert run(20,85,35,36,14)["cpu_V"]<run(20,25,35,36,14)["cpu_V"]
    assert run(20,85,35,36,14)["mem_V"]<run(20,85,70,36,14)["mem_V"]
    print(json.dumps(dict(sweeps=len(sweep),nominal=run(20,25,35,30/.88,6/.88),
        worst_drop=max(sweep,key=lambda r:r["src_V"]-min(r["cpu_V"],r["mem_V"])),
        worst_loss=max(sweep,key=lambda r:r["copper_loss_W"])),indent=2,sort_keys=True))
