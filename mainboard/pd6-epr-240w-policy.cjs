'use strict';

const C={normalEPR_W:225,eprRated_W:240,eprRated_A:5,eprGuard_A:.2,sprGuard_A:.2,
    nominalSysV:20,packMaxChargeW:80,packMaxChargeA:5.6,packMaxDischargeA:8,
    minGroupForAssistV:2.9,minPackForAssistV:11.6,reserveSOC:25,chargeHeadroomW:3,batteryOnlyBusW:100};
const round=x=>Math.round(1000*x)/1000;
function evaluate(p){
 const {mode="EPR",v=48,a=5,cableEPR=true,cable5A=true,contract=true,
    pathOK=true,systemW=200,packV=14.4,weak=packV/4,soc=60,
    bmsCharge=true,bmsAllow=true,adapterEff=.94,boostEff=.92,chargerEff=.94}=p;
 if(![adapterEff,boostEff,chargerEff].every(x=>x>0&&x<=1)||!(Number.isFinite(systemW)&&systemW>=0)||
    !(v>=0&&a>=0&&packV>0))throw Error("bad test input");
 const epr=pathOK&&contract&&mode==="EPR"&&cableEPR&&cable5A&&v>=45.6&&v<=50.4;
 const spr=pathOK&&contract&&mode==="SPR20"&&v>=19&&v<=21;
 // Voltage windows here are scenario gates, not USB-IF VBUS tolerances.
 const cur=epr?Math.max(0,Math.min(a,5)-C.eprGuard_A):spr?
       Math.max(0,Math.min(a,cable5A?5:3)-C.sprGuard_A):0;
 const pIn=Math.min(cur*v,epr?C.normalEPR_W:100);
 const pdBus=pIn*adapterEff;
 const allowBattery=bmsAllow&&packV>=C.minPackForAssistV&&weak>=C.minGroupForAssistV&&(soc>=C.reserveSOC||pIn===0);
 const batteryBus=allowBattery?packV*C.packMaxDischargeA*boostEff:0;
 const served=Math.min(systemW,(pIn>0?Infinity:C.batteryOnlyBusW),pdBus+batteryBus);
 const acSys=Math.min(served,pdBus), battSys=served-acSys;
 const batDC=battSys/boostEff;
 const ch=(bmsCharge&&bmsAllow&&battSys<1e-9&&systemW<=pdBus&&pIn>0)
     ?Math.min(C.packMaxChargeW,packV*C.packMaxChargeA,Math.max(0,pdBus-acSys-C.chargeHeadroomW)*chargerEff):0;
 const ac=(acSys+ch/chargerEff)/adapterEff;
 if(ac>pIn+1e-7||batDC>C.packMaxDischargeA*packV+1e-7||(ch>1e-10&&batDC>1e-10))throw Error("bounds");
 if((!epr&&!spr)&&ac>0)throw Error("invalid input gate");
 if(Math.abs(ac*adapterEff-ch/chargerEff+batDC*boostEff-served)>1e-7)throw Error("SYS balance");
 return {inputPath:epr?"EPR":spr?"SPR20":"isolated",extInputCapW:round(pIn),extInputActualW:round(ac),PD_bus_limit_W:round(pdBus),
   systemW:round(served),curtailW:round(systemW-served),batteryOutW:round(batDC),batteryOutA:round(batDC/packV),
   chargeW:round(ch),conversionW:round(ac*(1-adapterEff)+batDC-battSys+ch/chargerEff-ch)};
}

function dockPowerButton(p, state) {
 // Bridge-independent policy; "authenticated" is an input, not implemented here.
 if(!p.buttonEdge||!p.debounced||!p.authenticated||!p.paired||
    !p.eprStable||!p.mainStandby||p.sourceFault) return false;
 if(!Number.isInteger(p.seq)||p.seq<=state.lastSeq) return false;
 if(p.hostPower!=='OFF'){state.lastSeq=p.seq;return false}
 state.lastSeq=p.seq;return true;
}
function checkDockButton(){
 const v={buttonEdge:true,debounced:true,authenticated:true,paired:true,
 eprStable:true,mainStandby:true,sourceFault:false,seq:1,hostPower:'OFF'};
 const state={lastSeq:0};let good=0;
 for(const bad of [{buttonEdge:false},{debounced:false},{authenticated:false},
  {paired:false},{eprStable:false},{mainStandby:false},{sourceFault:true},
  {hostPower:'ON'},{hostPower:'UNKNOWN'}]) {const isolated={lastSeq:0};
   if(dockPowerButton({...v,...bad},isolated))throw Error("false PWRBTN pulse"); good++;
 }
 if(!dockPowerButton(v,state)||dockPowerButton(v,state))throw Error("one pulse/replay");good+=2;
 if(dockPowerButton({...v,seq:2,buttonEdge:false,eprStable:true},state))throw Error("no cable-only boot");good++;
 return good;
}

function run(){
 const cases={
  rated_idle_charge:{systemW:120},
  rated_200W:{},
  VBUS_low_200W:{v:45.6,adapterEff:.90},
  weak_cell_vbus_low:{v:45.6,adapterEff:.90,weak:2.8},
  policy_sustained_ceiling:{systemW:225},
  charge_hot:{systemW:125,bmsCharge:false},
  EPR_cable_missing:{cableEPR:false},
  no_contract:{contract:false},
  hard_trip:{pathOK:false,bmsAllow:false},
  drop_with_battery:{contract:false},
  low_pack_drop:{contract:false,packV:11.6,boostEff:.88},
  SPR_5A:{mode:"SPR20",v:20},
  SPR_3A:{mode:"SPR20",v:20,cable5A:false},
 };
 const rows=Object.fromEntries(Object.entries(cases).map(([k,p])=>[k,{input:p,result:evaluate(p)}]));
 const check=(n,f)=>{if(!f(rows[n].result))throw Error(n)};
 check("rated_idle_charge",x=>x.chargeW===80&&x.batteryOutW===0);
 check("rated_200W",x=>x.systemW===200&&x.extInputActualW<=225&&x.batteryOutW===0&&x.chargeW<15);
 check("VBUS_low_200W",x=>x.systemW===200&&x.batteryOutW>0&&x.extInputActualW<=219);
 check("weak_cell_vbus_low",x=>x.curtailW>0&&x.batteryOutW===0);
 check("policy_sustained_ceiling",x=>x.systemW===225&&x.batteryOutW>0);
 check("charge_hot",x=>x.chargeW===0);
 check("EPR_cable_missing",x=>x.extInputActualW===0);
 check("no_contract",x=>x.extInputActualW===0);
 check("hard_trip",x=>x.systemW===0);
 check("drop_with_battery",x=>x.systemW===100&&x.extInputActualW===0);
 check("low_pack_drop",x=>x.systemW===81.664&&x.batteryOutA===8);
 check("SPR_5A",x=>x.extInputActualW<=100);
 check("SPR_3A",x=>x.extInputActualW<=60);
 let sweeps=0;
 for(const mode of ["EPR","SPR20","none"])for(const cableEPR of [true,false])
 for(const cable5A of [true,false])for(const contract of [true,false])for(const pathOK of [true,false])
 for(const v of [5,19,20,45.6,48,50.4,55])for(const systemW of [0,20,125,200,240])
 for(const packV of [11.5,11.6,14.4,16.8])for(const bmsAllow of [true,false]){
  const x=evaluate({mode,cableEPR,cable5A,contract,pathOK,v,systemW,packV,bmsAllow});
  if(x.extInputActualW>225||(!pathOK&&x.extInputActualW>0)||x.conversionW<0)throw Error("cross-corner");
  sweeps++;
 }
 return {scope:"Engineering power-budget model and policy invariants only; no protocol waveform, thermal measurement, safety or transient qualification",C,checks:Object.keys(rows).length,dockPolicyChecks:checkDockButton(),sweeps,rows};
}

console.log(JSON.stringify(run(), null, 2));
