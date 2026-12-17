'use strict';
const assert=require('node:assert/strict');
const {solve,sets}=require('./pd6-vc-200w.cjs');
const lossesAt=sysW=>sysW*(1/.9-1);
const modes={
  external_30W_cpu_noloadcharge:{cpu:30,ssd:25,board:15,eff:.95,store:0,batt:.25},
  external_208W_SYS_guard:{cpu:30,ssd:25,board:17.85,eff:.95,store:0,batt:.25},
  battery_100W_SYS_no_dock:{cpu:30,ssd:50/6,board:15,eff:.95,store:0,batt:2,dockCapW:0,additionalPcbW:lossesAt(100)},
  battery_70W_SYS_no_dock:{cpu:14.5,ssd:0,lowerSSD_W:22,upperSSD_W:15,board:15,eff:.95,store:0,batt:1,dockCapW:0,additionalPcbW:lossesAt(70)},
  battery_70W_SYS_powered_dock:{cpu:14.5,ssd:0,lowerSSD_W:22,upperSSD_W:15,board:15,eff:.95,store:0,batt:1,additionalPcbW:lossesAt(70)}
};
const rows=Object.fromEntries(Object.entries(modes).map(([m,p])=>[m,
 Object.fromEntries(Object.entries(sets).map(([profile,g])=>[profile,[55,75].map(rh=>{
   const o=solve(p,g,rh);return {rh,sysW:o.pd,heatW:o.heat,dockW:o.q,coldC:o.cold,residualW:o.balance,
     batteryAverageC:o.ts.battery,lowerSSDAverageC:o.ts.lower_ssd,upperSSDAverageC:o.ts.upper_ssd,
     cpuHeatSourcePlaceholderC:o.ts.cpu,pcbAndRamEquivalentBlockC:o.ts.pcb};
 })]))
]));
const row=(m,rh=0)=>rows[m].nominal[rh];
assert(Math.abs(row('external_208W_SYS_guard').sysW-208.26315789473685)<1e-8);
assert(Math.abs(row('battery_100W_SYS_no_dock').sysW-100)<1e-8);
assert(Math.abs(row('battery_70W_SYS_no_dock').sysW-70)<1e-8);
assert.equal(row('battery_100W_SYS_no_dock').dockW,0);
assert.equal(row('battery_70W_SYS_no_dock').dockW,0);
assert(row('battery_70W_SYS_powered_dock').dockW>0);
assert(row('battery_70W_SYS_powered_dock').batteryAverageC<row('battery_70W_SYS_no_dock').batteryAverageC);
for(const m of Object.values(rows))for(const p of Object.values(m))for(const o of p)
 assert(Math.abs(o.residualW)<1e-7);
console.log(JSON.stringify({loads:modes,results:rows,assertions:37},null,2));
