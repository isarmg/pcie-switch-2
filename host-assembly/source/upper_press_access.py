"""Nominal lower press-pad access in actual upright assembly geometry."""
import argparse
import hashlib
import json
from pathlib import Path

import cadquery as cq

from lower_current_assembly_gate import SOURCE_SHA256
from step_io import read
from upper_btb_c_loop import LOWER_U
from upper_daughterboard_space import BOARD, ROWS, box
from upper_power_flex_route import EPS, flex, power_ends, signal, stiffeners
from upper_top_install import positive


def inputs(host):
    if hashlib.sha256(host.read_bytes()).hexdigest()!=SOURCE_SHA256:
        raise ValueError('STEP source hash mismatch')
    assemblies=read(host)
    assert len(assemblies)==50
    sig=signal()
    ys=[r+(-7.5 if r>0 else 7.5) for r in ROWS]
    labels=[('BK35',k,y,sig[f'signal{k}-lower'],27.55) for k,y in enumerate(ROWS,1)]
    labels += [('BM25',k,y,power_ends(y)[1],27.98) for k,y in enumerate(ys,1)]
    obstacles={f'host[{i}]':s for i,s in enumerate(assemblies) if i!=1}
    obstacles['daughterboard']=box(*BOARD)
    obstacles.update({n:s for n,s in sig.items() if n.endswith(('-flex','-upper'))})
    for k,y in enumerate(ys,1):
        obstacles.update({f'power{k}-flex':flex(y),f'power{k}-upper':power_ends(y)[0],
                          f'power{k}-upper-back':stiffeners(y)[0]})
    return labels,obstacles


def intersections(tool,obstacles):
    out={}
    for n,a in obstacles.items():
        v=positive(tool,a)
        if v>EPS:
            out[n]=round(v,6)
    return out


def run(host):
    out=[]
    labels,obstacles=inputs(host)
    for family,k,y,base,z in labels:
        b=base.BoundingBox()
        p=(b.xmin,b.xmax,b.ymin,b.ymax)
        q=(-LOWER_U-3.5,-LOWER_U+3.5,y-5.5,y+5.5)
        out.append({'family':family,'lane':k,'landing_top_z_mm':z,
                    'pad_dimensions_xy_mm':[round(p[1]-p[0],6),round(p[3]-p[2],6)],
                    'nominal_pad_local_2mm_overlap_mm3':intersections(box(*p,z,z+2),obstacles),
                    'nominal_pad_to_open_top_overlap_mm3':intersections(box(*p,z,50.8),obstacles),
                    'illustrative_7_by_11_local_2mm_overlap_mm3':intersections(box(*q,z,z+2),obstacles)})
    return {'source_sha256':SOURCE_SHA256,'lid_removed':True,'path_from_z_mm':50.8,'press_direction':'-Z',
            'upper_sockets_and_lower_ssds_in_place':True,'tool_or_mating_clearance_certified':False,
            'records':out}



def export_section(host, path):
    labels,obs=inputs(host)
    _,_,_,target,z=labels[0]
    b=target.BoundingBox()
    tool=box(b.xmin,b.xmax,b.ymin,b.ymax,z,50.8)
    clip=box(-64,-43,-42,-22,26,51.1)
    out=cq.Assembly(name='STORAGE MINI - press access check')
    for label,index,color in [('Mainboard',2,(.60,.68,.75)),('Lower SSD',11,(.15,.45,.55)),
                              ('Upper E1.S socket envelope',14,(.30,.34,.61))]:
        out.add(obs[f'host[{index}]'].intersect(clip),name=label,color=cq.Color(*color))
    out.add(obs['signal1-flex'].intersect(clip),name='Upper SSD signal C-loop envelope',color=cq.Color(.93,.62,.21))
    out.add(target,name='Lower board mated envelope',color=cq.Color(.07,.45,.35))
    out.add(tool,name='Straight press corridor',color=cq.Color(.88,.49,.16,.30))
    for i,label in [(11,'Lower SSD intersection'),(14,'Upper E1.S socket intersection')]:
        out.add(tool.intersect(obs[f'host[{i}]']),name=label,color=cq.Color(.89,.12,.15))
    out.export(str(path),exportType='STEP')
    reopened=read(path)
    assert len(reopened)==8 and all(s.isValid() for s in reopened)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('host',type=Path)
    p.add_argument('--section-step',type=Path)
    a=p.parse_args()
    if a.section_step:
        export_section(a.host,a.section_step)
    print(json.dumps(run(a.host),indent=2,sort_keys=True))
