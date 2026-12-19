"""Actual selected collision poses, not a continuous route clearance."""
import argparse, hashlib, json
from pathlib import Path

from lower_current_assembly_gate import SOURCE_SHA256
from step_io import read
from upper_top_install import positive, route_pieces


def run(host):
    if hashlib.sha256(host.read_bytes()).hexdigest()!=SOURCE_SHA256:
        raise ValueError('STEP source hash mismatch')
    host_model=read(host)
    assert len(host_model)==50
    routes=route_pieces()
    witnesses=[]
    for name,i,dz in [('signal1-flex',14,18.),('power1-flex',14,18.),('signal1-flex',11,10.),
                      ('signal1-lower',14,18.)]:
        volume=positive(routes[name].translate((0,0,dz)),host_model[i])
        assert volume>0
        witnesses.append({'moving':name,'fixed_step_index':i,'above_seated_mm':dz,
                          'collision_mm3':round(volume,6)})
    delayed={}
    for i in (11,12,13):
        row={}
        for mm in (2.,3.2,3.3,3.35):
            q=host_model[i].translate((-mm,0,0))
            row[str(mm)]={'shell_mm3':round(positive(q,host_model[0]),6),
                          'flex_positive_mm3':{n:round(v,6) for n,r in routes.items()
                              if n.endswith('-flex') and (v:=positive(q,r))>1e-6}}
        delayed[str(i)]=row
    return {'source_sha256':SOURCE_SHA256,'top_drop_fixed_upper_and_lower_storage':witnesses,
            'lower_ssd_unseat_in_negative_x_pose_checks':delayed,
            'sampled_poses_only':True,'connector_real_engagement_travel_given':False}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('host',type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.host),indent=2,sort_keys=True))
