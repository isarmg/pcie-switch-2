"""Open-top assembly screening; does not modify the STEP."""
import hashlib
import json
import sys
from pathlib import Path
import cadquery as cq

path=Path(sys.argv[1])
raw=path.read_bytes()
sha=hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()
assert sha=="b52573eaeb8331955cb6b234c9c0e20809581399"
s=cq.importers.importStep(str(path)).val().Solids()
assert len(s)==50
def z(i): 
    b=s[i].BoundingBox()
    return round(b.zmin,5),round(b.zmax,5)
assert z(2)==(25.2,26.8) and z(4)==(32.6,34.6) and z(11)==(34.715,40.485)

def vol(a,b):
    return round(a.intersect(b).Volume(),5)
def slide(i,dz,dx=0):
    return s[i].translate((dx,0,dz))
def samples(ids,fixed,z_offsets,x=0):
    return {str(dz):{str(i):{str(k):vol(slide(i,dz,x),s[k])
                           for k in fixed if k==0 or z(k)[1]>=z(i)[0]+dz-1e-7}
                    for i in ids}
            for dz in z_offsets}

battery={str(i):z(i) for i in range(20,42)}
lower=(2,3,4,11,12,13,17,18,19,*range(42,50))
upper=(5,6,7,8,9,10,14,15,16)
unseated=(.115,.25,.5,1,2,4)
upmove=(0,.115,.25,.5,1,2,4,6,8.25,12,15)
result={
    "step_blob":sha,
    "battery_fixed_bbox_z":battery,
    "battery_to_underlayer_dz_mm":round(z(3)[0]-max(v[1] for v in battery.values()),5),
    "battery_to_pcb_dz_mm":round(z(2)[0]-max(v[1] for v in battery.values()),5),
    "lower_rigid_unit_shell_0_to_30":samples(lower,[0],[0,.5,1,2,4,6,8,10,12,16,20,23,26,30]),
    "middle_to_lower_seated_mm":{str(k):round(s[5].distance(s[k]),5) for k in (0,4,11,12,13,17,18,19)},
    "upper_subassembly_vs_fixed_lower":samples(upper,[0,*lower],upmove),
    "why_upper_goes_after_lower":samples((4,11,12,13),[5],unseated),
    "condition_only_with_lower_board_fixed":{str(dx):samples((11,12,13),[0],[0],x=dx)["0"] for dx in (-2,-3,-4)},
    "finite_z_sample_not_complete_geometry":True,
    "no_unmodeled_harness_real_connector_tool_or_orientations":True,
}
result["board_positive_x_vs_shell_condition_only"] = {str(dx):samples((2,3,4,17,18,19),[0],[0],x=dx)["0"] for dx in (2,3,4)}
if "--exact-shell-envelope" in sys.argv[2:]:
    envelope={}
    for i in lower:
        faces=[f for f in s[i].Faces() if f.geomType()=="PLANE" and abs(f.normalAt().z)>.999999]
        assert all(abs(f.normalAt().z)<=.000001 for f in s[i].Faces() if f not in faces)
        sweep=[s[i]]+[cq.Solid.extrudeLinear(f.outerWire(),f.innerWires(),cq.Vector(0,0,30)) for f in faces]
        envelope[str(i)]={"max_face_prism_intersection_mm3":max(vol(p,s[0]) for p in sweep),
                          "minimum_nominal_face_prism_distance_mm":min(p.distance(s[0]) for p in sweep)}
    result["z0_to_z30_shell_sweep_lower"] = envelope
print(json.dumps(result,indent=2))
