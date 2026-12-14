import json, csv, numpy as np
from pathlib import Path
p=Path(__file__).parent
routes=json.loads((p/'route.json').read_text())
f=np.array([1.,4.,8.,12.,16.])*1e9
w=2*np.pi*f
z=42.5 # illustrative odd-mode ohms
rows=[]
def mat(a,b,c,d):
 return np.stack([a+0*w,b+0*w,c+0*w,d+0*w],axis=-1).reshape(len(f),2,2)
def series(x):return mat(1,x,0,1)
def shunt(x):return mat(1,0,x,1)
for name,e,l8,Lv,Cv,Lcap in [('low',3.2,.15,.20,.10,.10),('mid',3.8,.30,.40,.18,.20),('high',4.4,.60,.65,.30,.35)]:
  hs=[]
  for pol in ('P','N'):
    legs=[routes[f'/UPSTREAM/CPU_TX0_{pol}_{x}'] for x in ('TX','RX')]
    def line(mm):
      g=l8/8.685889638*(f/8e9)**.7*mm/10+1j*w*mm*1e-3*np.sqrt(e)/299792458
      return mat(np.cosh(g),z*np.sinh(g),np.sinh(g)/z,np.cosh(g))
    via=series(1j*w*Lv*1e-9/2)@shunt(1j*w*Cv*1e-12)@series(1j*w*Lv*1e-9/2)
    tl=[]
    for leg in legs:
      hs_length=max(leg['layers_mm'].values())
      end=(sum(leg['layers_mm'].values())-hs_length)/2
      v=np.linalg.matrix_power(via,leg['via_count']//2)
      tl.append(line(end)@v@line(hs_length)@v@line(end))
    m=tl[0]@series(.03+1j*w*Lcap*1e-9+1/(1j*w*220e-9))@tl[1]
    a,b,c,d=m[:,0,0],m[:,0,1],m[:,1,0],m[:,1,1]
    hs.append(2/(a+b/z+c*z+d))
  diff=(hs[0]+hs[1])/2
  common=(hs[0]-hs[1])/2
  for freq,h,k in zip(f,diff,common): rows.append([name,freq/1e9,-20*np.log10(abs(h)),20*np.log10(abs(k))])
with (p/'sensitivity.csv').open('w') as fobj:
 writer=csv.writer(fobj, lineterminator="\n"); writer.writerow(['assumption_case','frequency_GHz','dd_insertion_loss_dB','dc_conversion_dB']); writer.writerows(rows)
for row in rows:
 if row[1]==8.: print(row)
