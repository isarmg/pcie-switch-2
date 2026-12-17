"use strict";
// Supervisory policy prototype. Values are at 20 V SYS, not connector or pack watts.
const BAT=100, FULL=208.27;
const validW=w=>typeof w==="number"&&Number.isFinite(w)&&w>=0;
function choose({pd={},bat={},shutdownReserveW}={}){
  // The measured shutdown floor includes all loads needed to flush mounted disks.
  if(!validW(shutdownReserveW)||shutdownReserveW<=0||shutdownReserveW>BAT)
    return {mode:"LOCKED",sysLimitW:0,fullPermit:false,chargeHeadroomW:0};
  const ext=pd.present===true&&pd.fresh===true&&pd.qualifiedPath===true&&validW(pd.verifiedSysW)?pd.verifiedSysW:0;
  const avail=bat.fresh===true&&bat.protectionPermit===true&&validW(bat.validatedSysW)?Math.min(BAT,bat.validatedSysW):0;
  const full=pd.epr48V5A===true&&ext>=FULL;
  if(full)return {mode:"EXTERNAL_FULL",sysLimitW:FULL,fullPermit:true,chargeHeadroomW:Math.max(0,ext-FULL)};
  if(ext>=shutdownReserveW)
    return {mode:"EXTERNAL_LIMITED",sysLimitW:Math.min(BAT,ext),fullPermit:false,chargeHeadroomW:0};
  if(avail>=shutdownReserveW&&bat.trustedReserve===true&&bat.flushReserveMet===true){
    if(bat.derateRequired===true&&(!validW(bat.deratedSysW)||bat.deratedSysW<shutdownReserveW))
      return {mode:"SHUTDOWN",sysLimitW:Math.min(shutdownReserveW,avail),fullPermit:false,chargeHeadroomW:0};
    const budget=bat.derateRequired===true?Math.min(avail,bat.deratedSysW):avail;
    return {mode:"BATTERY",sysLimitW:budget,fullPermit:false,chargeHeadroomW:0};
  }
  const remaining=Math.max(ext,avail);
  return {mode:remaining>0?"SHUTDOWN":"LOCKED",sysLimitW:Math.min(remaining,shutdownReserveW),fullPermit:false,chargeHeadroomW:0};
}

let passed=0;
function ok(v){if(!v)throw Error("check "+(passed+1));passed++;}
const floor=45; // synthetic fixture, not a measured board value
const pd={present:true,fresh:true,qualifiedPath:true,epr48V5A:true,verifiedSysW:212};
const bat={fresh:true,protectionPermit:true,validatedSysW:115,trustedReserve:true,flushReserveMet:true};
const p=(p={},b={},f=floor)=>choose({pd:p,bat:b,shutdownReserveW:f});
ok(p(pd,bat).fullPermit);
ok(p(pd,bat).sysLimitW===FULL);
ok(p(pd,bat).chargeHeadroomW>0&&p(pd,bat).chargeHeadroomW<4);
ok(!p({...pd,verifiedSysW:208.26},bat).fullPermit);
ok(p({...pd,epr48V5A:false,verifiedSysW:90},bat).sysLimitW===90);
ok(p({...pd,epr48V5A:false,verifiedSysW:250},bat).sysLimitW===100);
ok(p({...pd,qualifiedPath:false},bat).sysLimitW===100);
ok(p({...pd,fresh:false},bat).mode==="BATTERY");
ok(p({},bat).chargeHeadroomW===0);
ok(p({}, {...bat,validatedSysW:88}).sysLimitW===88);
ok(p({}, {...bat,derateRequired:true,deratedSysW:70}).sysLimitW===70);
ok(p({}, {...bat,derateRequired:true,deratedSysW:15}).mode==="SHUTDOWN");
ok(p({}, {...bat,trustedReserve:false}).mode==="SHUTDOWN");
ok(p({}, {...bat,flushReserveMet:false}).mode==="SHUTDOWN");
ok(p({}, {...bat,protectionPermit:false}).mode==="LOCKED");
ok(p({...pd,present:false},bat).mode==="BATTERY");
ok(p({}, {...bat,validatedSysW:20}).sysLimitW===20);
ok(p(pd,bat,0).mode==="LOCKED");
ok(p({}, {...bat,derateRequired:true,deratedSysW:NaN}).mode==="SHUTDOWN");
ok(p({...pd,verifiedSysW:Infinity},{}).mode==="LOCKED");
console.log(passed+" power-mode checks passed");
