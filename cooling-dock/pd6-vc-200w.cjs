'use strict';

const names=['cpu','cpu_vc','lower_ssd','mid_vc','upper_ssd','copper_fill','lid','pcb','battery'];
const AMB=35, CAP=200, PD=240;
const goals={cpu:85,lower_ssd:70,upper_ssd:70,pcb:80,battery:45};
function dew(t,r){const a=17.62,b=243.12,g=Math.log(r/100)+a*t/(b+t);return b*g/(a-g)}
function gauss(m,v){
  let a=m.map((r,i)=>[...r,v[i]]); const n=a.length;
  for(let k=0;k<n;k++){
    let q=k;for(let i=k+1;i<n;i++)if(Math.abs(a[i][k])>Math.abs(a[q][k]))q=i;
    [a[q],a[k]]=[a[k],a[q]];if(Math.abs(a[k][k])<1e-12)throw Error('singular thermal network');
    for(let i=k+1;i<n;i++){const f=a[i][k]/a[k][k];for(let j=k;j<=n;j++)a[i][j]-=f*a[k][j];}
  }
  const x=Array(n).fill(0);for(let i=n-1;i>=0;i--){let e=a[i][n];for(let j=i+1;j<n;j++)e-=a[i][j]*x[j];x[i]=e/a[i][i];}return x;
}
const sets={
  weak:{a:2, b:3, fill:4, dock:10, board:0.45, leak:0.14, bat:0.24},
  nominal:{a:4,b:6,fill:10,dock:20,board:0.80,leak:0.07,bat:0.48},
  strong:{a:7,b:10,fill:16,dock:35,board:1.4,leak:0.04,bat:0.72}
};
const loads={
  nominal:{cpu:50,ssd:22,board:12,eff:.97,store:0,batt:.25},
  all_six_peak:{cpu:50,ssd:25,board:15,eff:.95,store:0,batt:.25},
  fast_charge_low_host:{cpu:40,ssd:14,board:12,eff:.95,store:80,batt:3},
  fast_charge_hot_pack:{cpu:40,ssd:14,board:12,eff:.95,store:80,batt:6}
};
function solve(p,g,rh){
  const cap=p.dockCapW??CAP;
  if(!(cap>=0&&cap<=CAP))throw RangeError('dock heat limit');
  const n=names.length,K=Array.from({length:n},()=>Array(n).fill(0)),E=Array(n).fill(0),H=Array(n).fill(0);
  const idx=k=>names.indexOf(k), lid=idx('lid');
  function link(x,y,c){const i=idx(x),j=idx(y);K[i][i]+=c;K[j][j]+=c;K[i][j]-=c;K[j][i]-=c}
  // Effective W/K estimates represent interfaces and spreading, not measured hardware.
  link('cpu','cpu_vc',5);
  link('cpu_vc','mid_vc',g.a);
  link('lower_ssd','mid_vc',g.b);
  link('mid_vc','copper_fill',g.fill);
  link('copper_fill','lid',g.fill);
  link('upper_ssd','lid',9);
  link('pcb','lid',g.board);
  link('pcb','battery',g.leak);
  link('cpu_vc','pcb',.14);
  E[idx('lid')]=.15;E[idx('pcb')]=.17;E[idx('battery')]=g.bat;
  E[idx('mid_vc')]=.17;
  for(let i=0;i<n;i++)K[i][i]+=E[i];
  const lower=p.lowerSSD_W??3*p.ssd, upper=p.upperSSD_W??3*p.ssd;
  const rail=p.cpu+lower+upper+p.board, primaryLoss=rail*(1/p.eff-1);
  const chargerOutput=p.store>0?p.store+p.batt:0;
  const chargerLoss=chargerOutput*(1/.94-1);
  H[idx('cpu')]=p.cpu;H[idx('lower_ssd')]=lower;H[idx('upper_ssd')]=upper;
  H[idx('pcb')]=p.board+primaryLoss+chargerLoss+(p.additionalPcbW??0);H[idx('battery')]=p.batt;
  const cold=Math.max(28,dew(AMB,rh)+3);
  const v=H.map((w,i)=>w+E[i]*AMB), tOff=gauss(K,v);
  let T=tOff,q=0,mode='off';
  if(cap>0&&tOff[lid]>cold){
    const Kx=K.map(x=>[...x]),vx=[...v];Kx[lid][lid]+=g.dock;vx[lid]+=g.dock*cold;
    T=gauss(Kx,vx);q=g.dock*(T[lid]-cold);mode='linear';
    if(q>cap){q=cap;mode='cap';v[lid]-=q;T=gauss(K,v)}
  }
  const heat=H.reduce((a,b)=>a+b,0), ambient=E.reduce((a,g,i)=>a+g*(T[i]-AMB),0);
  const pd=rail+primaryLoss+chargerOutput+chargerLoss;
  const balance=heat-ambient-q;if(!Number.isFinite(balance)||Math.abs(balance)>1e-7||q<0||q>cap+1e-8)throw Error('thermal balance');
  const allowableCharge=Math.max(0, Math.min(80,(PD-(rail+primaryLoss))*.94));
  const ts=Object.fromEntries(names.map((k,i)=>[k,T[i]]));
  return {ts,heat,pd,ambient,q,mode,cold,dew:dew(AMB,rh),balance,
          chargerOutput,stored_W:p.store,primaryLoss,chargerLoss,allowableCharge};
}
function worstFactor(p,g,rh){
  const okay=k=>{const e=solve({...p,cpu:k*p.cpu,ssd:k*p.ssd},g,rh);return Object.keys(goals).every(n=>e.ts[n]<=goals[n])};
  if(okay(1))return 1;if(!okay(0))return null;
  let lo=0,hi=1;for(let i=0;i<48;i++){const k=(lo+hi)/2;if(okay(k))lo=k;else hi=k;}
  if(!okay(lo)||okay(Math.min(1,lo+1e-7)))throw Error('bisection');
  return lo;
}
function driveFactorAtCpu50(p,g,rh){
  const okay=k=>{const e=solve({...p,ssd:k*p.ssd},g,rh);return Object.keys(goals).every(n=>e.ts[n]<=goals[n])};
  if(okay(1))return 1;if(!okay(0))return null;
  let lo=0,hi=1;for(let i=0;i<48;i++){const k=(lo+hi)/2;if(okay(k))lo=k;else hi=k;}return lo;
}
function minimumBatteryG(p,g,rh){
  let lo=g.bat,hi=4;
  if(solve(p,g,rh).ts.battery<=goals.battery)return g.bat;
  if(solve(p,{...g,bat:hi},rh).ts.battery>goals.battery)return null;
  for(let i=0;i<48;i++){const m=(lo+hi)/2;
    if(solve(p,{...g,bat:m},rh).ts.battery<=goals.battery)hi=m;else lo=m;
  }
  return hi;
}
function run(){
 const rows=[];
 for(const [name,p] of Object.entries(loads))for(const [thermal,g] of Object.entries(sets))for(const rh of [55,75]){
   const x=solve(p,g,rh);
   if(Math.abs(x.heat-x.pd+x.stored_W-(p.store>0?0:p.batt))>1e-8)throw Error('stored energy budget');
   rows.push({name,thermal,rh, ...x, k:worstFactor(p,g,rh), drive_W_each_at_same_CPU: driveFactorAtCpu50(p,g,rh)===null?null:p.ssd*driveFactorAtCpu50(p,g,rh), minimumBatteryG:minimumBatteryG(p,g,rh)});
 }
 const peak=loads.all_six_peak,g=sets.nominal;
 if(solve(peak,g,75).ts.lid<solve(peak,g,55).ts.lid-1e-9)throw Error('humidity monotonicity');
 if(!(solve(peak,sets.weak,55).ts.mid_vc>solve(peak,sets.strong,55).ts.mid_vc))throw Error('conductance sensitivity');
 if(!rows.some(s=>s.mode==='cap')) throw Error('cold cap is unexercised');
 return {ambient_C:AMB,cooling_cap_W:CAP,pd_rating_W:PD, screens_C:goals, loads, sets, rows};
}

if(require.main===module) console.log(JSON.stringify(run(), null, 2));
module.exports={solve,sets};
