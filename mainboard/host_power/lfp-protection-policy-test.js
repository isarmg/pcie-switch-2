"use strict";
// Host-side interlock reference. The pack hardware must enforce all hard cutoffs.
const chargeOnly=new Set(["cellOV","chargeOC","chargeCold","chargeHot","chargerOV","chargeTimeout","chargeTerminationFault"]);
const dischargeOnly=new Set(["cellUV","dischargeOC","dischargeCold","dischargeHot"]);
const latch=new Set(["shortCircuit","fetHot","sensorFault","senseOpen","fetMismatch","reverseCurrent","hardwareSafetyFault","unknownFault"]);
const known=new Set([...chargeOnly,...dischargeOnly,...latch]);
function evaluate(prev, frame, recoveryOK=false){
  const inputs=["packPresent","telemetryFresh","sensorValid","hardwareChargePermit","hardwareDischargePermit"];
  const valid=!!frame&&inputs.every(k=>typeof frame[k]==="boolean")&&Array.isArray(frame.faults);
  const faults=new Set(valid?frame.faults:[]);
  if(!valid||!frame.packPresent||!frame.telemetryFresh||!frame.sensorValid)faults.add("sensorFault");
  if([...faults].some(f=>!known.has(f)))faults.add("unknownFault");
  const critical=[...faults].filter(f=>latch.has(f));
  const memo=new Set(Array.isArray(prev?.latched)?prev.latched:["startup"]);
  critical.forEach(f=>memo.add(f));
  // Caller must establish fresh, stable, pack-verified safety before explicit re-arm.
  if(recoveryOK===true&&faults.size===0&&frame.hardwareChargePermit&&frame.hardwareDischargePermit)memo.clear();
  const healthy=memo.size===0;
  return {latched:[...memo].sort(),faults:[...faults].sort(),
    allowCharge:healthy&&frame.hardwareChargePermit&&![...faults].some(f=>chargeOnly.has(f)),
    allowDischarge:healthy&&frame.hardwareDischargePermit&&![...faults].some(f=>dischargeOnly.has(f))};
}
let n=0;
function check(x){if(!x)throw Error("fault injection "+(n+1));n++;}
const f={packPresent:true,telemetryFresh:true,sensorValid:true,hardwareChargePermit:true,hardwareDischargePermit:true,faults:[]};
const armed=evaluate(null,f,true);
check(!evaluate(null,f).allowDischarge);
check(armed.allowCharge&&armed.allowDischarge);
for(const flag of chargeOnly){const x=evaluate(armed,{...f,faults:[flag]});check(!x.allowCharge&&x.allowDischarge);}
for(const flag of dischargeOnly){const x=evaluate(armed,{...f,faults:[flag]});check(x.allowCharge&&!x.allowDischarge);}
for(const flag of ["shortCircuit","fetHot","senseOpen","fetMismatch","reverseCurrent","future-code"]){
  const x=evaluate(armed,{...f,faults:[flag]});check(!x.allowCharge&&!x.allowDischarge);
  check(!evaluate(x,f).allowCharge);
}
check(!evaluate(armed,{...f,sensorValid:false}).allowDischarge);
check(!evaluate(armed,{...f,telemetryFresh:false}).allowCharge);
check(!evaluate(armed,{...f,packPresent:false}).allowCharge);
check(!evaluate(armed,null).allowCharge);
check(!evaluate(armed,{...f,hardwareChargePermit:false}).allowCharge);
check(!evaluate(armed,{...f,hardwareDischargePermit:false},true).allowDischarge);
const x=evaluate(armed,{...f,faults:["shortCircuit"]},true);
check(!x.allowCharge&&!x.allowDischarge);
check(evaluate(x,f,true).allowCharge);
console.log(n+" fault-policy checks passed");
