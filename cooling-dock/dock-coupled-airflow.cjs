'use strict';
// Coupled airflow + steady-state heat-rejection screen; not a CFD model.
const assert = require('node:assert/strict');
const lerp=(a,b,t)=>a+(b-a)*t;
const cfmToC=0.00047194745*1.145*1006;
const specs={psu:{q:23,area:25.2e-4},left:{q:30,area:37.2e-4},right:{q:30,area:37.2e-4}};
const sanyo={
 '24v100': [[23,300],[30,290],[32.1,250*(32.1/30)**2],[36.7,100*(36.7/23)**2],[38,150*(38/30)**2],[53,0]],
 '24v60': [[16.1,310*(16.1/23)**2],[18.7,220*(18.7/23)**2],[20.4,315*(20.4/30)**2],[22.7,250*(22.7/30)**2],[23,142],[26,100*(26/23)**2],[26.9,150*(26.9/30)**2],[30,92]],
 '21v6_100': [[20.9,310*(20.9/23)**2],[23,248],[24.3,220*(24.3/23)**2],[26.5,315*(26.5/30)**2],[29.5,250*(29.5/30)**2],[30,240],[33.8,100*(33.8/23)**2],[35,150*(35/30)**2]]
};
function curve(name) {
 const points=sanyo[name];
 if (!points) throw RangeError('no catalog profile');
 return points;
}
function aperture(q, area, free, zeta=1.7) {
 return zeta*1.145*((q*.00047194745)/(area*free))**2/2;
}
// Find all segment crossings of piecewise fan pressure minus quadratic loss.
// Retain only decreasing residual crossing: necessary quasi-static stability,
// not proof of dynamic fan stability. Never extend beyond sampled ranges.
function branch(name, resistance, commonPa) {
 if(name==='off_isolated')return 0;
 const p=curve(name), roots=[];
 for(let i=1;i<p.length;i++){
   const [lo,pl]=p[i-1], [hi,ph]=p[i];
   const residual=q=>lerp(pl,ph,(q-lo)/(hi-lo))-resistance*q*q-commonPa;
   if(residual(lo)<0||residual(hi)>=0)continue;
   let a=lo,b=hi;
   for(let j=0;j<45;j++){
     const m=(a+b)/2;if(residual(m)>=0)a=m;else b=m;
   }
   roots.push((a+b)/2);
 }
 if(roots.length!==1)throw RangeError('flow not uniquely bracketed by sampled stable curves: '+name+' ('+roots.length+')');
 return roots[0];
}
function airflow({profiles,freeArea,otherPa,commonPaAt83}){
 const names=Object.keys(specs);
 const calculate=x=>Object.fromEntries(names.map(n=>{
   const {q,area}=specs[n];
   const d=(otherPa[n]+aperture(q,area,freeArea))/q**2;
   return [n,branch(profiles[n],d,x)];
 }));
 const sum=x=>Object.values(x).reduce((a,b)=>a+b,0);
 const k=commonPaAt83/83**2;
 let lo=0, hi=k*sum(calculate(0))**2;
 for(let i=0;i<45;i++){
   const mid=(lo+hi)/2;
   if(mid<k*sum(calculate(mid))**2)lo=mid;else hi=mid;
 }
 const commonPa=(lo+hi)/2, flow=calculate(commonPa);
 return {flow,commonPa,totalCFM:sum(flow),condenserCFM:flow.left+flow.right};
}
// Interpolate the audited Aspen H28 points (3000 rpm R513A), no extrapolation.
function h28(tc,coldW){
 const t=(tc-48.9)/11.1, cap0=lerp(194,136,t),cap1=lerp(278,214,t);
 const w=(coldW-cap0)/(cap1-cap0);
 if(t < -1e-12||t>1+1e-12||w<0||w>1)return null;
 const compressorW=lerp(lerp(142,176,t),lerp(138,182,t),w);
 return {evapC:lerp(-1.1,4.4,w),compressorW,rejectW:coldW+compressorW};
}
function thermal(f,t,{uaAt60,recirc,ambient,psuHeat,coldW}){
 const map=h28(t,coldW);
 if(!map||f.condenserCFM<=0)return null;
 const c=f.condenserCFM*cfmToC;
 const ua=uaAt60*(f.condenserCFM/60)**.65;
 const eff=-Math.expm1(-ua/c);
 // Common intake mixing: recycled fraction of mean outlet stream, excluding
 // chassis heat losses; fan/motor heat must be in the guessed auxiliary load.
 const inlet=ambient+recirc/(1-recirc)*(map.rejectW+psuHeat)/(f.totalCFM*cfmToC);
 const capability=c*eff*(t-inlet);
 return {...map,inlet,eff,ua,capability,margin:capability-map.rejectW};
}
function equilibrium(f,therm){
 const lo=thermal(f,48.9,therm),hi=thermal(f,60,therm);
 if(!lo||!hi)return {state:'outside_compressor_map'};
 if(hi.margin<0)return {state:'no_balance_to_60C'};
 if(lo.margin>=0)return {state:'balance_below_sampled_range'};
 let a=48.9,b=60;
 for(let i=0;i<45;i++){const m=(a+b)/2;if(thermal(f,m,therm).margin>=0)b=m;else a=m;}
 const tc=(a+b)/2;
 return {state:'within_sampled_range',tc,...thermal(f,tc,therm)};
}
const base={profiles:{psu:'24v100',left:'24v100',right:'24v100'},freeArea:.65,
 otherPa:{psu:156,left:151,right:151},commonPaAt83:25};
const th={uaAt60:32,recirc:.05,ambient:35,psuHeat:55,coldW:200};
const cases={
 baseline:{air:base,heat:th},
 shared_inlet_restriction:{air:{...base,commonPaAt83:70},heat:th},
 fine_grille_and_return:{air:{...base,freeArea:.45},heat:{...th,recirc:.12}},
 fan_supply_low:{air:{...base,profiles:{psu:'21v6_100',left:'21v6_100',right:'21v6_100'}},heat:th},
 low_pwm:{air:{...base,profiles:{psu:'24v60',left:'24v60',right:'24v60'}},heat:th},
 one_condenser_fan_isolated:{air:{...base,profiles:{...base.profiles,right:'off_isolated'}},heat:th},
 higher_ambient:{air:base,heat:{...th,ambient:40}},
};
const all=Object.fromEntries(Object.entries(cases).map(([n,c])=>{
 const air=airflow(c.air), mid=thermal(air,55,c.heat), eq=equilibrium(air,c.heat);
 return [n,{air,mid,eq,thresholds:{
   psu:air.flow.psu>=23,condenserAir:air.condenserCFM>=60,
   condenserHeatAt55:mid!==null&&mid.margin>=0
 }}];
}));
assert.equal(h28(61,200),null);
assert(Math.abs(h28(55,200).rejectW-361.4)<.2);
const b=all.baseline;
assert(Math.abs(b.air.commonPa-base.commonPaAt83*(b.air.totalCFM/83)**2)<1e-9);
assert(all.shared_inlet_restriction.air.totalCFM < b.air.totalCFM);
assert(all.fine_grille_and_return.mid.margin < b.mid.margin);
assert(all.one_condenser_fan_isolated.air.flow.right===0);
assert(all.one_condenser_fan_isolated.mid.margin<0);
assert(all.higher_ambient.mid.margin<b.mid.margin);
for(const v of Object.values(all))if(v.eq.state==='within_sampled_range')assert(Math.abs(v.eq.margin)<1e-8);
const result={assertions:8+Object.values(all).filter(v=>v.eq.state==='within_sampled_range').length,airCases:cases,results:all,hostPowerBoundary:{
 externalSysStressW:208.27,coldPlateDesignW:200,minimumOtherPathIfAllSysBecomesHeatW:8.27,
 batterySysW:100,dockAssumedPowered:false,nominalCpuHeatPlaceholderW:30,
 ramAndOtherElectronicsIncludedInOtherDCW:15}};
console.log(JSON.stringify(result,null,2));
