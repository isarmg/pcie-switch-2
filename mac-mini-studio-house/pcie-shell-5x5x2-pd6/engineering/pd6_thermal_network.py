#!/usr/bin/env python3
"""Uncalibrated host thermal RC model. Requires Python 3.10+ and NumPy.
Run: python pd6_thermal_network.py --output pd6-thermal-network.json
Temperatures are representative node temperatures, NOT certified junction/pack limits.
"""
from __future__ import annotations
import argparse, json
from dataclasses import dataclass, replace
from pathlib import Path
import numpy as np

NAMES = ('cpu_package','cpu_copper','lower_1','lower_2','lower_3',
         'middle_copper','upper_1','upper_2','upper_3','ssd_lid',
         'pcb','back_copper','battery_avg','battery_outer_shell','side_shell')
IDX = {s:i for i,s in enumerate(NAMES)}
# Heat capacities J/K are nominal proxies; separate bare parts may differ substantially.
C = np.array([16,95,15,15,15,95,15,15,15,110,55,50,370,110,100.])
LOW=('lower_1','lower_2','lower_3')
UP=('upper_1','upper_2','upper_3')

@dataclass(frozen=True)
class Params:
    ambient: float=35
    dock: float=28
    dock_cap: float=240
    cpu: float=50
    ssd: float=25
    pcb: float=20
    cell: float=0.5
    cpu_package_g: float=5
    upper_g: float=3
    lower_g: float=3
    cpu_rail_g: float=4
    mid_rail_g: float=6
    dock_g: float=22
    battery_heat_g: float=.25
    pcb_to_cold_lid_g: float=0.0
    extra_battery_to_ambient_g: float=0.0
    battery_shell_g: float=.8

def network(p):
    # W/K effective contact plus spreading, NOT bulk-material conductivities.
    links={
       ('cpu_package','cpu_copper'):p.cpu_package_g,
       ('cpu_package','pcb'):.15,
       ('cpu_copper','ssd_lid'):p.cpu_rail_g,
       ('middle_copper','ssd_lid'):p.mid_rail_g,
       ('cpu_copper','side_shell'):.20,
       ('middle_copper','side_shell'):.20,
       ('ssd_lid','side_shell'):.30,
       ('cpu_copper','pcb'):.20,
       ('pcb','back_copper'):.65,
       ('pcb','side_shell'):.25,
       ('pcb','ssd_lid'):p.pcb_to_cold_lid_g,
       ('back_copper','battery_avg'):p.battery_heat_g,
       ('back_copper','side_shell'):.10,
       ('battery_avg','battery_outer_shell'):p.battery_shell_g,
       ('battery_outer_shell','side_shell'):.30,
    }
    links.update({(s,'middle_copper'):p.lower_g for s in LOW})
    links.update({(s,'ssd_lid'):p.upper_g for s in UP})
    # Capacitor side is not represented as a solid thermal contact to copper.
    # Air-side effective natural convection+radiation; lid is largely dock-covered.
    amb_links={'ssd_lid':.015,'side_shell':.22,'battery_outer_shell':.20,
               'battery_avg':p.extra_battery_to_ambient_g}
    ana=np.zeros((len(NAMES),len(NAMES)))
    ga=np.zeros(len(NAMES))
    heat=np.zeros(len(NAMES))
    for (a,b),g in links.items():
        ia,ib=IDX[a],IDX[b]
        ana[ia,ia]+=g; ana[ib,ib]+=g; ana[ia,ib]-=g; ana[ib,ia]-=g
    for s,g in amb_links.items():
        i=IDX[s];ga[i]=g;ana[i,i]+=g
    for s,v in dict(cpu_package=p.cpu,pcb=p.pcb,battery_avg=p.cell).items():
        heat[IDX[s]]=v
    for s in LOW+UP: heat[IDX[s]]=p.ssd
    return ana,ga,heat

def dock_heat(p,t):
    return min(p.dock_cap,max(0.,p.dock_g*(t[IDX['ssd_lid']]-p.dock)))

def stationary(p):
    m,ga,heat=network(p); v=heat+ga*p.ambient; i=IDX['ssd_lid']
    # Piecewise bottom sink: disabled, linear cooling, or capacity limited.
    t0=np.linalg.solve(m,v)
    if p.dock_cap==0 or p.dock_g==0 or t0[i]<=p.dock: return t0
    w=m.copy(); s=v.copy();w[i,i]+=p.dock_g;s[i]+=p.dock_g*p.dock
    lin=np.linalg.solve(w,s)
    if p.dock_g*(lin[i]-p.dock)<=p.dock_cap:return lin
    s=v.copy();s[i]-=p.dock_cap
    return np.linalg.solve(m,s)

def check_stationary(p,t):
    m,ga,heat=network(p); qdock=dock_heat(p,t)
    err=m@t-(ga*p.ambient+heat);err[IDX['ssd_lid']]+=qdock
    assert np.max(np.abs(err))<1e-8
    assert abs(heat.sum()-qdock-ga@(t-p.ambient))<1e-8
    return float(heat.sum()-qdock-ga@(t-p.ambient))

def dynamics(p, initial, dt=0.25, end=180):
    m,ga,heat=network(p);source=heat+ga*p.ambient
    prev=initial.copy(); i=IDX['ssd_lid']
    if p.dock_cap or p.dock_g:raise ValueError('fault integration expects no dock')
    step=np.linalg.inv(m+np.diag(C/dt))
    answer=[]; total_err=0
    for j in range(1,round(end/dt)+1):
        t=step@(source+C/dt*prev)
        rate=C@(t-prev)/dt
        balance=rate-(heat.sum()-ga@(t-p.ambient))
        total_err=max(total_err,abs(balance))
        if j%round(15/dt)==0:answer.append((j*dt,t.tolist(),balance))
        prev=t
    assert total_err<1e-7
    return answer,total_err

def out(p,t):
    r=lambda x: round(float(x),3)
    out={s:r(v) for s,v in zip(NAMES,t)}
    out.update(dock_W=r(dock_heat(p,t)), source_W=r(p.cpu+6*p.ssd+p.pcb+p.cell),
               balance_W=r(check_stationary(p,t)))
    return out

def dew_point(t,rh):
    if not 0<rh<=100: raise ValueError('RH out of range')
    a,b=17.62,243.12
    gamma=np.log(rh/100.)+a*t/(b+t)
    return b*gamma/(a-gamma)

def required_battery_path(p, target=45.):
    """Effective cold-side battery node to 35 C intake, not just a TIM coefficient."""
    i=IDX['battery_avg']
    if target<=p.ambient:
        raise ValueError('passive path needs a warmer target than intake air')
    if stationary(p)[i]<=target: return 0.
    lo,hi=0.,1.
    while stationary(replace(p,extra_battery_to_ambient_g=hi))[i]>target: hi*=2
    for _ in range(36):
        mid=(lo+hi)/2
        if stationary(replace(p,extra_battery_to_ambient_g=mid))[i]>target: lo=mid
        else: hi=mid
    assert abs(stationary(replace(p,extra_battery_to_ambient_g=hi))[i]-target)<1e-6
    return hi


def run():
    base=Params(cell=2.0)
    conditions={
       'baseline_35C_55RH':base,
       'six_drives_CPU_10W':replace(base,cpu=10),
       'humid_35C_75RH':replace(base,dock=max(base.dock,dew_point(35,75)+3)),
       'weak_CPU_lateral_link':replace(base,cpu_rail_g=2),
       'weak_middle_lateral_link':replace(base,mid_rail_g=3),
       'weak_upper_SSD_contact':replace(base,upper_g=1.5),
       'reduced_dock_capacity_180W':replace(base,dock_cap=180),
       'weak_dock_contact':replace(base,dock_g=11),
       'strong_warm_battery_coupling':replace(base,battery_heat_g=.75),
       'proposed_pcb_lid_path_and_battery_break':replace(base,pcb_to_cold_lid_g=.8,battery_heat_g=.05),
       'light_load':replace(base,cpu=20,ssd=5,pcb=10,cell=0.5)
    }
    improved=conditions['proposed_pcb_lid_path_and_battery_break']
    conditions['proposed_plus_independent_battery_air_path']=replace(improved,extra_battery_to_ambient_g=.3)
    # Add one coupled pessimistic comparison to avoid implying independent errors.
    conditions['weak_links_and_humid']=replace(conditions['humid_35C_75RH'],
      cpu_rail_g=2,mid_rail_g=3,upper_g=1.5,lower_g=1.5,dock_g=11,battery_heat_g=.75)
    state=stationary(base)
    fault=replace(base,dock_cap=0,dock_g=0)
    mitigate=replace(fault,cpu=10,ssd=1.5,pcb=10,cell=0.75)
    f,err=dynamics(fault,state)
    fm,errm=dynamics(mitigate,state)
    # time-discretization check, report max deviation after refining by 2×.
    finer,_=dynamics(fault,state,dt=.125)
    conv=max(np.max(np.abs(np.array(s[1])-np.array(fine[1]))) for s,fine in zip(f,finer))
    assert conv < .3, conv
    assert base.dock>=dew_point(35,55)+3
    assert abs(dock_heat(conditions['reduced_dock_capacity_180W'],stationary(conditions['reduced_dock_capacity_180W'])) -180)<1e-8
    # Higher contact or lateral resistance must warm corresponding measured node.
    assert stationary(conditions['weak_CPU_lateral_link'])[IDX['cpu_package']]>state[IDX['cpu_package']]
    assert stationary(conditions['weak_upper_SSD_contact'])[IDX['upper_1']]>state[IDX['upper_1']]
    return {
        'scope':'first-order, uncalibrated host-only lumped thermal resistance/capacitance; not CAD FEA or CFD',
        'temperature_points_C':'representative nodes, SSD node not controller/NAND hotspot; battery average not hot-cell limit',
        'assumptions':vars(base),'node_heat_capacity_J_per_K':dict(zip(NAMES,C.tolist())),
        'dew_point_C_35C':{str(rh):float(dew_point(35,rh)) for rh in (55,75)},
        'cases':{key:{'inputs':vars(p),'result_C_unless_W':out(p,stationary(p))} for key,p in conditions.items()},
        'battery_screen':{
           'target_C':45.,
           'scope':'Model average node; 35 C separate passive intake path, not refrigerant cold side or a pack operating/charging limit.',
           'minimum_additional_W_per_K':{
              key:{str(load):required_battery_path(replace(p,cell=load)) for load in (2,5,10)}
              for key,p in [('baseline',base),('mitigated',improved)]
            },
        },
        'fault':{
          'scope':'lost compressor; assumed zero dock heat removal even initially; starts at baseline steady state. Immediate ideal power limiting is a contrast, not a tested firmware outcome.',
          'dt_s':.25,'max_step_energy_residual_W':float(max(err,errm)),
          'max_step_refinement_difference_K':float(conv),
          'node_order':NAMES,
          'full_load_rows_t_T_balance':f,'immediate_limit_rows_t_T_balance':fm,
        }
    }

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--output',type=Path,required=True)
    r=run();a.parse_args().output.write_text(json.dumps(r,indent=2)+'\n')
