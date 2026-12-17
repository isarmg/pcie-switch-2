#!/usr/bin/env node
"use strict";
// Reference host replay only. One point = direction-resolved interval average.
function replay(rows, opts={}) {
  const { learnedAh=null, initialSocPct=null, chargeEfficiency=null, maxSec=1 }=opts;
  if (!Number.isFinite(maxSec)||maxSec<=0) throw Error("maxSec");
  const seeded=Number.isFinite(learnedAh)&&learnedAh>0 &&
    Number.isFinite(initialSocPct)&&initialSocPct>=0&&initialSocPct<=100 &&
    Number.isFinite(chargeEfficiency)&&chargeEfficiency>0&&chargeEfficiency<=1;
  let socAh=seeded?initialSocPct/100*learnedAh:null;
  const out={chargeAh:0, dischargeAh:0, chargeWh:0, dischargeWh:0,
    incomplete:false, rejected:0, socPct:null, remainingWh:null, remainingMinutes:null};
  for (const v of rows) {
    if (!v || ![v.seconds,v.amps,v.watts].every(Number.isFinite) ||
        v.seconds<=0 || v.seconds>maxSec ||
        Math.sign(v.amps)!==Math.sign(v.watts)) {
      out.incomplete=true; out.rejected++; socAh=null; continue;
    }
    const ah=v.amps*v.seconds/3600, wh=v.watts*v.seconds/3600;
    if (ah>0) {out.chargeAh+=ah; out.chargeWh+=wh;}
    if (ah<0) {out.dischargeAh-=ah; out.dischargeWh-=wh;}
    if(socAh!==null) socAh=Math.max(0,Math.min(learnedAh,
      socAh + (ah>0?ah*chargeEfficiency:ah)));
  }
  if(socAh!==null)out.socPct=100*socAh/learnedAh;
  return out;
}
const near=(a,b)=>Math.abs(a-b)<1e-8;
let tests=0;
function check(ok){if(!ok)throw Error("check "+(tests+1));tests++;}
const opts={learnedAh:2,initialSocPct:50,chargeEfficiency:0.9,maxSec:3600};
const up={seconds:3600,amps:1,watts:13};
const down={seconds:3600,amps:-1,watts:-12};
const a=replay([up,down],opts);
check(near(a.chargeAh,1)&&near(a.dischargeAh,1));
check(near(a.chargeWh,13)&&near(a.dischargeWh,12));
check(near(a.socPct,45));
check(replay([up]).socPct===null);
check(replay([up,up],opts).socPct===100);
check(replay([down,down],opts).socPct===0);
check(replay([up,{...down,seconds:3601},down],opts).socPct===null);
check(replay([up,{...down,watts:12}],opts).rejected===1);
check(replay([up],opts).remainingWh===null&&replay([up],opts).remainingMinutes===null);
const g=replay([up,null,down],opts);
check(g.incomplete && g.chargeWh===13 && g.dischargeWh===12);
check(replay([{seconds:1,amps:0,watts:0}],opts).socPct===50);
console.log(JSON.stringify({tests, example:a, gap:g},null,2));
