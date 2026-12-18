"""Fan/geometry loss sensitivity. Never a pressure-drop or heat-rejection test."""
import math,json
from pathlib import Path
# Sanyo catalog C1152B001 p88 48 V / 100% PWM plotted curve hand-read at
# discrete CFM. Rounded ±20 Pa; not vendor tabulated data.
curve=[(0,600),(10,457),(20,328),(23,302),(25,294),(30,290),(35,263),
       (40,208),(45,129),(50,49),(53,0)]
CFM=.00047194745; rho=1.127; mu=1.92e-5; cp=1007
def fan(q):
 for (a,b),(c,d) in zip(curve,curve[1:]):
  if a<=q<=c:return b+(d-b)*(q-a)/(c-a)
 return 0
def loss(q,lane,severity,psu23=0):
 n,width,floor,count,baffle= (1,64,3660,27,1) if lane=='psu' else (2,119,8475,49,1)
 h=(56 if lane=='psu' else 61)*1e-3; pitch=2.45e-3;gap=(2.45-.28)*1e-3;depth=19e-3
 areas=[floor*1e-6*.65,n*math.pi*(.0275**2-.0175**2),width*1e-3*h*gap/pitch]
 D=2*gap*h/(gap+h)
 vs=[q*CFM/A for A in areas]; vv=vs[2];re=max(rho*vv*D/mu,1e-9)
 ff=max(96/re,.3164*re**-.25) # narrow parallel channels; turbulent correlation bound
 k={'low_loss_envelope':(1.4,.8,2.6),'obstructed':(1.8,5.5,11),'severe':(5,12,20)}[severity]
 increments=[.5*rho*v*v*g for v,g in zip(vs,(k[0],k[1],k[2]+ff*depth/D))]
 return sum(increments)+((q/23)**2*psu23 if lane=='psu' else 0)
def root(lane,severity,psu23=0):
 n=1 if lane=='psu' else 2
 a,b=0.,53.*n
 for _ in range(50):
  m=(a+b)/2.0
  if fan(m/n)>loss(m,lane,severity,psu23):a=m
  else:b=m
 return round((a+b)/2,2)
def thermal(q,ps,dT,hcoef,active_psu):
 # isothermal-tube upper bound, no losses through tube wall/copper braze
 c=rho*cp*CFM*q;cps=rho*cp*CFM*ps
 holes=3*math.pi*2.45**2
 coldA=(2*49*(19*61-holes)+3*math.pi*4.8*119)*1e-6
 frontA=(2*(14*(19*53-holes)+13*(19*59-holes))+3*math.pi*4.8*64)*1e-6
 term=lambda c,UA,dT:c*dT*(1-math.exp(-UA/c))
 return (term(c,hcoef*coldA,dT),
  term(cps,hcoef*frontA,max(dT-45/cps,0)) if active_psu else 0)
cases={}
for sev in ['low_loss_envelope','obstructed','severe']:
 cold=root('cold',sev)
 psu={str(p):root('psu',sev,p) for p in (40,90,160,250)}
 q=psu['90'];heat={}
 for h in (65,100,150,220):
  a,b=thermal(cold,q,54.4-40,h,True)
  heat[str(h)]={'cold_W':round(a,1),'psu_fin_refrigerant_optional_W':round(b,1),'sum_W':round(a+b,1)}
 a,b=1.,3000.
 for _ in range(40):
  h=(a+b)/2
  if sum(thermal(cold,q,14.4,h,True))<360:a=h
  else:b=h
 cases[sev]={'cold_both_fans_CFM':cold,'required_uniform_h_to_reach_360_even_ideal_isothermal_W_m2K':None if b>2999 else round(b),'cold_fan_head_Pa':round(fan(cold/2),1),'cold_bare_360W_air_rise_C':round(360/(rho*cp*CFM*cold),1),
             'psu_route_CFM_by_assumed_PSU_drop_Pa_at23CFM':psu,
             'PSU_max_device_drop_at23_CFM_Pa':round(fan(23)-loss(23,'psu',sev,0),1),
             '48V_sensitivity_40C_intake_Tcond54p4_C_45W_PSU_waste':heat}
info={'status':'geometry/p-q screen only, coefficients assumptions not calibrated',
      'manufacturer_fan_graph_48V_100pct_DUTY_CFM_PA_approx':curve,
      'fan_graph':'https://publish.sanyodenki.com/library/books/San_Ace_E/book/data/San_Ace_E.pdf#page=88',
      'power_supply_Lop_600_48_600W_CFM_minimum':23,'cases':cases,
      'note':'48 V fan candidate same 60x60x38 footprint, three units. Native power compatibility under transients, in-device PSU loss, fan straightening, circuit leaks and cold-plate / tube transfer have not been measured. Cold air alone must not be declared capable of 360W based on its heat capacity rate.'}
Path('studio-dock-full-face-airflow.json').write_text(json.dumps(info,indent=2)+'\n')
print(json.dumps(info,indent=2))
