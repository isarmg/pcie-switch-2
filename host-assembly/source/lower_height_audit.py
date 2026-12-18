"""Exact fc38 assembly fit screen; no design edits or production qualification."""
import argparse
import hashlib
import json
from pathlib import Path
import cadquery as cq

p=argparse.ArgumentParser()
p.add_argument("step",type=Path)
p.add_argument("--sweep",action="store_true")
a=p.parse_args()
data=a.step.read_bytes()
sha=hashlib.sha256(data).hexdigest()
blob=hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()
assert blob=="b52573eaeb8331955cb6b234c9c0e20809581399"
s=cq.importers.importStep(str(a.step)).val().Solids()
assert len(s)==50
def z(k):
 b=s[k].BoundingBox()
 return [round(b.zmin,4),round(b.zmax,4)]
assert z(2)==[25.2,26.8] and z(4)==[32.6,34.6] and z(11)==[34.715,40.485]
pcb=z(2)[1]
max_pkg=max(z(k)[1] for k in range(42,50))
tol={"seating_and_launch":.10,"formed_plate_flatness":.10,"pcb":.10,"populated_package":.15,"loaded_displacement":.15}
interface=.35
keep=.20
half_ssd=3.0
vc=2.0
middle_floor=40.6
def volume(a,b):
 return round(a.intersect(b).Volume(),5)
def calc(h,legacy=False):
 dz=h-10.8
 vc_bottom=z(4)[0] if legacy else pcb+h-half_ssd-interface-vc
 v=s[4].translate((0,0,vc_bottom-z(4)[0]))
 drives=[s[k].translate((0,0,dz)) for k in (11,12,13)]
 return {"card_height":h,"sealed_lower_vc_z":[round(vc_bottom,4),round(vc_bottom+vc,4)],
         "worst_pkg_gap":round(vc_bottom-max_pkg-sum(tol.values()),4),
         "cpu_to_vc_gap":round(vc_bottom-z(42)[1],4),
         "upper_specimen_gap":round(middle_floor-(z(11)[1]+dz),4),
         "upper_6mm_nominal_gap":round(middle_floor-(pcb+h+half_ssd),4),
         "vc_to_pkg_mm3":[volume(v,s[k]) for k in range(42,50)],
         "drive_to_shell_middle_vc_mm3":[[volume(d,x) for x in (s[0],s[5],v)] for d in drives]}
results={"step_git_blob":blob,"step_sha256":sha,"solid_count":len(s),
         "reference_positions":{"pcb":z(2),"lower_vc":z(4),"lower_drives":[z(k) for k in (11,12,13)],
                                "modeled_pkg_top":max_pkg,"cpu_top":z(42)[1],"middle_vc_bottom":middle_floor},
         "provisional_tolerances":tol,"interface_reserve":interface,"residual_keep":keep,
         "conditional_floor":round(max_pkg-pcb+half_ssd+interface+vc+sum(tol.values())+keep,4),
         "scenarios":[calc(h,h==10.8) for h in (3.05,4.05,5.045,7.75,7.8,8.8,10.8)]}
if a.sweep:
 results["directional_dry_slide"] = {
    str(h): [{"delta_x":dx,"drive_to_shell_and_middle_mm3":[
          [volume(s[i].translate((dx,0,h-10.8)),s[k]) for k in (0,5)] for i in (11,12,13)]}
     for dx in (0,-1,-2,-3,-4)]
    for h in (7.8,8.8,10.8)}
print(json.dumps(results,indent=2))
