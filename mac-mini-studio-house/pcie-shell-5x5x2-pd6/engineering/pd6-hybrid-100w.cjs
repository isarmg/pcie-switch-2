'use strict';

const RATING={pdV:20,pdA:5,guardA:.2,packChargeA:5.6,packChgW:80,
  peakPackA:12,sustainedPackA:8,peakTimeS:60,batteryOnlySysW:100,assistReserveSoc:25,
  assistMinV:11.6,assistMinGroupV:2.90,chargeReserveW:3};
const rnd=x=>Math.round(x*1000)/1000;
function solve(p){
  const {desiredW, portV=20, negotiatedA=5, cable5A=true, pdReady=true,
    packV=14.4, weakestV=packV/4, soc=60, bmsCharge=true, bmsDischarge=true,
    peakSecondsUsed=0, adapterEff=.98, assistEff=.92, chargeEff=.94}=p;
  if(![adapterEff,assistEff,chargeEff].every(x=>x>0&&x<=1)||
       !Number.isFinite(packV)||packV<=0||!Number.isFinite(desiredW)||desiredW<0)
     throw Error("invalid engineering input");
  if(!Number.isFinite(negotiatedA)||negotiatedA<0||!Number.isFinite(portV)||portV<0)
     throw Error("invalid PD input");
  // This model accepts only a verified 20 V fixed-PDO path. 19V models
  // delivered cable/connector droop of a valid 20V contract, not another PDO.
  const acA=pdReady&&portV>=19&&portV<=21
    ? Math.max(0,Math.min(negotiatedA,cable5A?5:3)-RATING.guardA):0;
  const acBus=portV*acA*adapterEff;
  const batAllowed=bmsDischarge&&packV>=RATING.assistMinV&&weakestV>=RATING.assistMinGroupV;
  const peak=acA>0&&soc>=RATING.assistReserveSoc&&peakSecondsUsed<RATING.peakTimeS;
  const packLimit=batAllowed ? (peak?RATING.peakPackA:RATING.sustainedPackA):0;
  const supplementAllowed=batAllowed&&(acA===0||soc>=RATING.assistReserveSoc);
  const battBusCap=supplementAllowed?packV*packLimit*assistEff:0;
  const req=acA>0?desiredW:Math.min(desiredW,RATING.batteryOnlySysW);
  const served=Math.min(req,acBus+battBusCap);
  const acForLoad=Math.min(served,acBus);
  const battForLoad=Math.max(0,served-acForLoad);
  const batOut=battForLoad/assistEff;
  // Charging is disabled when assistance is requested or the budget is exhausted.
  const charge=(acA>0&&bmsCharge&&bmsDischarge&&battForLoad<1e-9&&desiredW<=acBus)
    ?Math.min(RATING.packChgW,packV*RATING.packChargeA,
      Math.max(0,acBus-acForLoad-RATING.chargeReserveW)*chargeEff):0;
  const acIn=(acForLoad+charge/chargeEff)/adapterEff;
  if(acIn>portV*acA+1e-8||batOut>packLimit*packV+1e-8||
     (batOut>1e-10&&charge>1e-10))throw Error("source/battery policy violation");
  if(Math.abs(served-(acIn*adapterEff-charge/chargeEff+batOut*assistEff))>1e-8)
     throw Error("system power balance");
  return {mode:served===0?'off':acA===0?'battery_only':batOut>0?'hybrid':charge>0?'charging':'pd_only',
    acLimitA:rnd(acA),portInputW:rnd(acIn),packChargeW:rnd(charge),packChargeA:rnd(charge/packV),
    packOutW:rnd(batOut),packOutA:rnd(batOut/packV),SYS_W:rnd(served),
    unservedW:rnd(desiredW-served),chargeLossW:rnd(charge/chargeEff-charge),
    assistLossW:rnd(batOut-battForLoad)};
}
function run(){
 const cases={
  idle_fast_charge:{desiredW:20,packV:14.4},
  sleep_fast_charge:{desiredW:5,packV:14.4},
  normal_200:{desiredW:200},
  low_pack_200:{desiredW:200,portV:19,packV:11.6,assistEff:.88},
  low_pack_200_after_peak_window:{desiredW:200,portV:19,packV:11.6,assistEff:.88,peakSecondsUsed:60},
  cable_3A:{desiredW:200,cable5A:false},
  only_9V_contract:{desiredW:200,portV:9},
  no_charge_bms:{desiredW:20,bmsCharge:false},
  overtemperature_bms_discharge_inhibit:{desiredW:200,bmsDischarge:false},
  reserve_SOC:{desiredW:200,soc:23},
  PD_loss_nominal:{desiredW:200,pdReady:false},
  PD_loss_low:{desiredW:200,pdReady:false,packV:11.6,assistEff:.88},
  weak_group_even_with_pack_voltage:{desiredW:200,packV:13.3,weakestV:2.80}
 };
 const out=Object.fromEntries(Object.entries(cases).map(([k,x])=>[k,{input:x,output:solve(x)}]));
 const check=(k,f)=>{if(!f(out[k].output))throw Error(k)};
 check('normal_200',x=>x.mode==='hybrid'&&x.SYS_W===200&&x.packOutW>110&&x.packOutW<120);
 check('low_pack_200',x=>x.packOutA>10&&x.packOutA<12&&x.SYS_W===200);
 check('low_pack_200_after_peak_window',x=>x.SYS_W<180&&x.packOutA<=8);
 check('idle_fast_charge',x=>x.packChargeW<80&&x.packChargeW>60);
 check('sleep_fast_charge',x=>x.packChargeA<=5.6&&x.packChargeW===80);
 check('cable_3A',x=>x.acLimitA<=3&&x.portInputW<=60&&x.packOutA>10);
 check('only_9V_contract',x=>x.portInputW===0&&x.SYS_W<=100);
 check('no_charge_bms',x=>x.packChargeW===0);
 check('overtemperature_bms_discharge_inhibit',x=>x.packOutW===0&&x.SYS_W<100);
 check('reserve_SOC',x=>x.packOutW===0&&x.SYS_W<100);
 check('PD_loss_nominal',x=>x.mode==='battery_only'&&x.portInputW===0&&x.SYS_W===100);
 check('PD_loss_low',x=>x.SYS_W<100&&x.packOutA<=8);
 check('weak_group_even_with_pack_voltage',x=>x.packOutW===0&&x.SYS_W<100);
 let n=0,maxUnservedAssist=0;
 for(const portV of [19,20,21])for(const desiredW of [0,20,80,94,100,150,200,240])
 for(const packV of [11.5,11.6,14.4,16.8])for(const cable5A of [true,false])
 for(const pdReady of [true,false])for(const bmsDischarge of [true,false]){
   const x=solve({portV,desiredW,packV,cable5A,pdReady,bmsDischarge});
   if(x.packChargeW<0||x.packOutW<0||x.SYS_W<0||x.assistLossW<0)throw Error("negative power");
   if(x.mode==='hybrid') maxUnservedAssist=Math.max(maxUnservedAssist,x.unservedW);
   n++;
 }
 return {scope:"Power-path contract and arithmetic; not transient simulation, hardware firmware, schematic, or electrical qualification.",
 RATING, checks:Object.keys(out).length, cross_cases:n, maxUnservedAssist, out};
}

console.log(JSON.stringify(run(), null, 2));
