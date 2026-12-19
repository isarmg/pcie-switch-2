"""BK35 backside material/adhesive depth sensitivity on the current assembly; no STEP writes."""
import argparse
import hashlib
import json
from pathlib import Path

from lower_current_assembly_gate import SOURCE_SHA256
from step_io import read
from upper_daughterboard_space import ROWS,box
from upper_top_install import positive,route_pieces,vertical_prisms
from upper_power_flex_route import EPS

MATERIALS={"stainless":0.20,"glass-epoxy":0.30}
ADHESIVE_MM=(0.00,0.02,0.05)
TRAVEL_MM=31.0
SHELL_RESERVE_MM=.55

def backs(thickness,adhesive):
    if thickness<=0 or adhesive<0:
        raise ValueError("Layer thickness must be positive; adhesive cannot be negative")
    for row,y in enumerate(ROWS,1):
        spans=[("stiffener",adhesive,adhesive+thickness)]
        if adhesive:
            spans.insert(0,("adhesive",0,adhesive))
        for kind,lo,hi in spans:
            yield f"signal-{row}-upper-{kind}",box(-60.78-hi,-60.78-lo,y-4.50,y+4.50,44.35,46.55)
            yield f"signal-{row}-lower-{kind}",box(-58.15,-55.95,y-4.50,y+4.50,27.55+lo,27.55+hi)

def matrix(host):
    digest=hashlib.sha256(host.read_bytes()).hexdigest()
    if digest!=SOURCE_SHA256: raise ValueError("Unexpected host STEP")
    layout=read(host)
    if len(layout)!=50: raise ValueError("Expected 50 actual host solids")
    routes=route_pieces()
    collision_objects={**{f"host-solid-{n}":s for n,s in enumerate(layout)},**routes}
    variants={}
    for material,t in MATERIALS.items():
        for g in ADHESIVE_MM:
            new=dict(backs(t,g))
            for n,shape in new.items():
                if len(shape.Solids())!=1 or not shape.isValid(): raise ValueError(n)
            installed={}
            for n,shape in new.items():
                hits={k:round(v,6) for k,ob in collision_objects.items() if (v:=positive(shape,ob))>EPS}
                if hits: installed[n]=hits
            sweep=vertical_prisms(new,{"shell":layout[0]},dz=TRAVEL_MM,reserve=SHELL_RESERVE_MM)
            variants[f"{material}/{g:.2f}"]={
                "stiffener_mm":t,"adhesive_mm":g,"installed_overlaps_mm3":installed,
                "sweeps":sweep,
                "minimum_shell_mm":min(r["within_reserve_distance_mm"] for r in sweep.values() if r["within_reserve_distance_mm"] is not None)
            }
    return {"host_sha256":digest,"host_count":len(layout),"existing_route_solids":len(routes),
            "travel_mm":TRAVEL_MM,"adhesive_is_sensitivity_only":True,"variants":variants}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("host",type=Path)
    a=p.parse_args()
    print(json.dumps(matrix(a.host),indent=2,sort_keys=True))

if __name__=="__main__": main()
