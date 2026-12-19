"""Check a removable tool envelope, not production STEP geometry."""
import argparse, hashlib, json, math
from pathlib import Path
import cadquery as cq
from step_io import read
from lower_current_assembly_gate import SOURCE_SHA256, BATTERY
from upper_top_install import FLEX_SHA, NAMES, route_pieces, positive
from upper_daughterboard_space import box, ROWS
from upper_btb_c_loop import FLEX_T, STACK, LOWER_U, MAIN_FACE, UPPER_FACE, UPPER_Z
from upper_power_flex_route import EPS

TRAVEL=31.0
RETRACT=.93
ALLOWANCE=.10+math.sqrt(3)*.10
TC=2e-6


def limits(s):
    b=s.BoundingBox()
    return tuple((getattr(b,k+'min'),getattr(b,k+'max')) for k in 'xyz')


def swept_box(a,b):
    # Exact union when a single coordinate of an axis-aligned box translates.
    assert sum(abs(t)>EPS for t in b)==1
    return box(*(v for (low,high),travel in zip(limits(a),b)
                  for v in (low+min(0,travel),high+max(0,travel))))


def edge(x,sgn):
    return {n:box(x-5,x+5,*sorted((sgn*y0,sgn*y1)),z0,z1) for n,(y0,y1,z0,z1) in {
        'shank':(60.30,60.51,22.96,54), 'main-toe':(59.39,60.51,24.74,25.20),
        'isolation-toe':(59.39,60.51,22.96,23.10), 'lower-vc-toe':(60.10,60.51,32.25,32.60)}.items()}


def daughter(y,sgn):
    a,b=(-60.28,-60.03) if sgn<0 else (-59.23,-58.98)
    return box(a,b,y-1.3,y+1.3,47.5,54)


def measure(probe,obstacles,skip=()):
    pb=limits(probe)
    def lb(bound):
        return math.sqrt(sum(max(0,a-c,d-b)**2 for (a,b),(d,c) in zip(pb,bound)))
    best=math.inf
    near=None
    hits={}
    for d,n,s in sorted((lb(b),n,s) for n,s,b in obstacles if n not in skip):
        if d>max(TC,best+TC):break
        v=positive(probe,s) if d<=TC else 0.
        if v>EPS:hits[n]=round(v,7)
        gap=0. if v>EPS else probe.distance(s)
        if gap<best:
            best,near=gap,n
    return {'gap_mm':round(best,7),'nearest':near,'positive_overlap_mm3':hits}


def indexed(dic):
    return [(n,s,limits(s)) for n,s in dic.items()]


def stiffeners(add):
    X=UPPER_FACE+STACK+FLEX_T
    Z=MAIN_FACE+STACK+FLEX_T
    return {f'signal{k}-{tag}-back':p for k,y in enumerate(ROWS,1) for tag,p in (
        ('upper',box(-X-add,-X,y-4.325,y+4.325,UPPER_Z-1.10,UPPER_Z+1.10)),
        ('lower',box(-LOWER_U-1.10,-LOWER_U+1.10,y-4.325,y+4.325,Z,Z+add)))}


def finger(q,lease,fixed,all_parts,contact):
    r=q.translate(lease)
    return {
        'co_travel_down_vs_fixed':measure(swept_box(q,(0,0,TRAVEL)),fixed),
        'release_sideways_vs_fixed_pack':measure(swept_box(q,lease),all_parts),
        'withdraw_up_vs_fixed_pack':measure(swept_box(r,(0,0,TRAVEL)),all_parts),
        'nominal_grip_clearance_excludes_contact':measure(q,all_parts,skip=[contact] if contact else []),
    }


def run(host,power):
    assert hashlib.sha256(host.read_bytes()).hexdigest()==SOURCE_SHA256
    assert hashlib.sha256(power.read_bytes()).hexdigest()==FLEX_SHA
    h=read(host)
    assert len(h)==50 and len(read(power))==16
    taken={NAMES.get(i,f'host[{i}]'):s for i,s in enumerate(h) if i!=1}
    routed=route_pieces()
    fixed=indexed({'shell':h[0]}|{f'host[{i}]':h[i] for i in BATTERY})
    checked_back={}
    for add in (.22,.32):
        st=stiffeners(add)
        checked_back[str(add)]={n:measure(s,indexed(taken|{k:v for k,v in (routed|st).items()
                   if k not in (n,n.split('-')[0]+'-flex')}))
                   for n,s in st.items()}
        for n,s in st.items():
            flex_name=n.split('-')[0]+'-flex'
            assert positive(s,routed[flex_name])<EPS,(n,add)
    st=stiffeners(.32)
    st_shell={str(a):{n:measure(swept_box(s,(0,0,TRAVEL)),fixed) for n,s in stiffeners(a).items()} for a in (.22,.32)}
    all_parts=indexed(taken|routed|st)
    contact_table={'main-toe':'mainboard','isolation-toe':'isolation-copper','lower-vc-toe':'lower-vapor-chamber'}
    records={}
    tools={}
    for x in (-26,26):
        for side in (-1,1):
            for name,q in edge(x,side).items():
                id=f'edge{x:+d}_{side:+d}_{name}'
                contact=contact_table.get(name)
                r=finger(q,(0,RETRACT*side,0),fixed,all_parts,contact)
                r['bearing_nominal_area_mm2']=round(positive(q.translate((0,0,.01)),taken[contact])/.01,7) if contact else None
                records[id]=r; tools[id]=q
    for y in (-18,18):
        for side in (-1,1):
            q=daughter(y,side); id=f'daughter{y:+d}_{side:+d}'
            r=finger(q,(side*.15,0,0),fixed,all_parts,'upper-daughterboard')
            r['bearing_nominal_area_mm2']=round(positive(q.translate((-.01*side,0,0)),routed['upper-daughterboard'])/.01,7)
            records[id]=r; tools[id]=q
    misses=[(n,stage,v['positive_overlap_mm3']) for n,r in records.items() for stage,v in r.items()
            if isinstance(v,dict) and v['positive_overlap_mm3']]
    bench={}
    board_components={'mainboard':h[2],'upper-daughterboard':routed['upper-daughterboard']}|{NAMES.get(i,f'host[{i}]'):h[i] for i in range(42,50)}
    # Free-vector directional path is only for mated-pad-outline proxy, not supplier insertion stroke.
    for n,back in (st|{n:s for n,s in routed.items() if n.startswith('power') and n.endswith('-back')}).items():
        b=limits(back)
        d=8.
        if '-upper-' in n:
            p=box(b[0][0]-.001,b[0][0],*b[1],*b[2]); travel=(-d,0,0)
        else:
            p=box(*b[0],*b[1],b[2][1],b[2][1]+.001); travel=(0,0,d)
        obs=board_components|{k:v for k,v in (routed|st|tools).items() if k!='upper-daughterboard' and k!=n and not k.startswith('edge')}
        bench[n]=measure(swept_box(p,travel),indexed(obs))
    nominal_shank=edge(26,1)['shank']
    shell_jitter={}
    for y in (0.,.05,.10,.15):
        p=swept_box(nominal_shank.translate((0,RETRACT+y,0)),(0,0,TRAVEL))
        shell_jitter[str(y)]=measure(p,indexed({'shell':h[0]}))
    assert shell_jitter['0.1']['positive_overlap_mm3']['shell']>0
    return {'host_sha256':SOURCE_SHA256,'power_reference_sha256':FLEX_SHA,
            'fixture_solids_are_component_envelopes_not_shop_drawings':True,
            'tool_component_records':records,'tool_trajectory_positive_hits':misses,
            'upper_jaw_retract_x_mm':.15,'outer_fingers_retract_y_mm':RETRACT,'lower_and_withdraw_z_mm':TRAVEL,
            'existing_reference_motion_clearance_allowance_mm':round(ALLOWANCE,6),
            'signal_stiffener_geometric_thickness_with_example_adhesive_mm':checked_back,
            'signal_backing_sweep_vs_battery_and_shell':st_shell,
            'positive_y_position_error_witness_at_plus26_mm_site':shell_jitter,
            'shell_out_without_six_drives_or_vcs_nominal_8mm_pad_approach':bench,
            'tool_extraction_after_fixture_removal_host_supported_by_fasteners_verified':False,
            'complete_pack_independent_mechanical_load_path_verified':False,
            'manufacturing_released':False},tools,st


def export(tool,st,path,centers=(-26,26)):
    asm=cq.Assembly(name='Storage Mini removable fixture envelopes - not manufacturing')
    physical={n:s for n,s in tool.items() if n.startswith('daughter')}
    for x in centers:
        for side in (-1,1):
            prefix=f'edge{x:+d}_{side:+d}'
            pieces=[s for n,s in tool.items() if n.startswith(prefix)]
            assert len(pieces)==4
            solid=pieces[0].fuse(*pieces[1:],tol=1e-7).clean()
            assert solid.isValid() and len(solid.Solids())==1
            physical[prefix]=solid.Solids()[0]
    for n,s in (physical|st).items():
        asm.add(s,name=n,color=cq.Color(*( (.84,.57,.20) if n.startswith('edge') else (.22,.58,.70) if n.startswith('daughter') else (.30,.53,.27))))
    asm.export(str(path),exportType='STEP')
    opened=read(path)
    assert len(opened)==len(physical)+len(st)==14 and all(s.isValid() for s in opened)


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('host',type=Path);a.add_argument('power',type=Path)
    a.add_argument('--step',type=Path)
    a=a.parse_args()
    report,tools,st=run(a.host,a.power)
    if a.step:export(tools,st,a.step)
    print(json.dumps(report,sort_keys=True,indent=2))
