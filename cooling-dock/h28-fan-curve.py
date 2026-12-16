"""Reproduce the catalog curve sampling + resistance screening from Sanyo PDF p88.
Usage: python h28-fan-curve.py San_Ace_E.pdf (requires PyMuPDF).
"""
import argparse
import hashlib
import json
from pathlib import Path
from bisect import bisect_left
import fitz

CATALOG_SHA = "a9dd3971db4030adab9935759c83c4ca7d6ad785ff6692113a231ea97ab4962e"
CFM_PER_M3_MIN = 35.3146667

def bezier(points,t):
    u=1-t
    return tuple(sum(c*p[k] for c,p in zip((u**3,3*u*u*t,3*u*t*t,t**3),points)) for k in (0,1))

def extract_sanyo(path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=CATALOG_SHA:
        raise ValueError("Different catalog revision: re-audit page coordinates first")
    with fitz.open(path) as pdf:
        drawing=pdf[87].get_drawings()
    curves={}
    for name,i,box_i,max_flow in [
        ("24V_100pct",47,3,1.6),("24V_60pct",49,3,1.6),("21p6V_100pct",79,51,2.0)]:
        box=drawing[box_i]["rect"]
        pts=[]
        for item in drawing[i]["items"]:
            if item[0] != "c":
                raise ValueError("Expected Bezier path")
            for j in range(101):
                x,y=bezier(item[1:],j/100)
                pts.append(((x-box.x0)/box.width*max_flow*CFM_PER_M3_MIN,
                            (box.y1-y)/box.height*700))
        pts.sort()
        curves[name]=pts
    assert abs(curves["24V_100pct"][0][1]-600)<2
    assert abs(curves["24V_100pct"][-1][0]-53)<0.5
    return curves

def pressure(pts,q):
    i=bisect_left(pts,(q,float("-inf")))
    if i==0:
        if q < pts[0][0]-0.02: raise ValueError(q)
        return pts[0][1]
    if i==len(pts): raise ValueError(q)
    qa,pa=pts[i-1]
    qb,pb=pts[i]
    return pa+(q-qa)*(pb-pa)/(qb-qa)

def crossings(pts,target,pressure_at_target):
    # Search all intersections, including in the stall part of the curve.
    loss=lambda q: pressure_at_target*(q/target)**2
    roots=[]
    for (a,pa),(b,pb) in zip(pts,pts[1:]):
        fa=pa-loss(a); fb=pb-loss(b)
        if fa*fb >= 0: continue
        lo,hi=a,b
        for _ in range(21):
            mid=(lo+hi)/2
            fm=pressure(pts,mid)-loss(mid)
            if fa*fm>0: lo=mid
            else: hi=mid
        roots.append(round((lo+hi)/2,1))
    return roots

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("catalog",type=Path)
    args=parser.parse_args()
    curves=extract_sanyo(args.catalog)
    targets={"PSU_23CFM":23,"condenser_per_fan_30CFM":30}
    pressures={k:{name:round(pressure(pts,q),1) for name,pts in curves.items()}
               for k,q in targets.items()}
    # Illustrative FULL-system losses at target flow, not component data or measurements.
    states={"PSU_23CFM":(100,220,310),"condenser_per_fan_30CFM":(150,250,315)}
    result={}
    for key,loads in states.items():
        result[key]={p:{m:crossings(pts,targets[key],p) for m,pts in curves.items()}
                     for p in loads}
    assert pressures["condenser_per_fan_30CFM"]["24V_100pct"] > pressures["condenser_per_fan_30CFM"]["21p6V_100pct"]
    assert result["condenser_per_fan_30CFM"][315]["24V_100pct"][0] < 30
    print(json.dumps({"catalog_sha256":CATALOG_SHA,"curve_Pa_at_target":pressures,
                      "flow_CFM_at_illustrative_total_resistances_Pa":result},indent=2))

if __name__=="__main__":
    main()
