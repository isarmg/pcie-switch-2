#!/usr/bin/env node
// First-order Storage Mini bench-sizing model. No loop, thermal or cell model.
const sys = 20;
const load = (cpu, disk, extras=15, eta=.95) => (cpu+6*disk+extras)/eta;
const target = load(30,25)+3;
const dcBudget = v => Math.min(225,4.8*v);
function buck(v, l=10e-6, f=300e3, watts=target) {
  if (!(v>sys && l>0 && f>0 && watts>0)) throw new RangeError("step-down domain");
  const i=watts/sys, d=sys/v, ripple=sys*(1-d)/(l*f);
  return {v,d,ripple,peak:i+ripple/2,valley:i-ripple/2,
    coilRms:Math.sqrt(i*i+ripple*ripple/12),
    cinRms:Math.sqrt(i*i*d*(1-d)+d*ripple*ripple/12)};
}
const caps=(power,seconds,hi,lo)=>2*power*seconds/(hi*hi-lo*lo);
const bat=(watts,volts,eta=.9)=>watts/(volts*eta);
const close=(x,y,tol=1e-7)=>Math.abs(x-y)<=tol;
let tests=0;
function check(condition,msg){if(!condition)throw Error(msg);tests++;}
const worst=buck(50.4,8e-6,270e3);
check(close(load(30,25),205.26315789473685),"CPU + six drives");
check(close(target,208.26315789473685),"3 W reserve");
check(close(dcBudget(45.6),218.88),"lower EPR input cap");
check(close(dcBudget(48),225),"225 W continuous ceiling");
check(close(target/dcBudget(45.6),.951494691405596,1e-6),"low EPR efficiency");
check(worst.peak>13&&worst.peak<14,"worst peak");
check(worst.valley>7,"CCM valid at full load");
check(buck(50.4).ripple>buck(45.6).ripple,"ripple sensitivity");
check(buck(48).cinRms>5 && buck(48).cinRms<5.4,"bulk input cap RMS");
check(close(caps(target,.001,20,19)*1e6,10680.161943319838),"1 ms at 1 V sag");
check(close(caps(target,.001,20,18)*1e6,5480.609418282548),"1 ms at 2 V sag");
check(close(caps(target,.005,20,19),5*caps(target,.001,20,19)),"hold-up proportional");
check(bat(target,12)>19 && bat(target,12)<20,"near 20 A pack full load");
check(bat(target,11.2)>20,"low pack stress >20 A");
check(bat(100,12)<10,"100 W battery-only first test");
check(20*5<load(30,25),"SPR cannot meet full load even lossless");
let spr;try{buck(20)}catch(e){spr=e instanceof RangeError}
check(spr,"no zero-headroom 20-to-20 regulation");
check(close(8*3.3*1.2,31.68),"LFP power cell nominal Wh");
check(close(4*3.6,14.4),"LFP pack charge voltage");
check(bat(100,10)/2>5.4,"1.8 Ah cell exceeds continuous rating at low-voltage sweep");
const result={tests,
  buck:[45.6,48,50.4].map(v=>buck(v)), worst,
  tolerance:[.90,.92,.94,.9515,.96].map(e=>[e,e*dcBudget(45.6)-target]),
  cap:[.1,.5,1,5].map(ms=>[ms,...[19,18].map(lo=>caps(target,ms/1000,20,lo)*1e6)]),
  battery:[14.4,13.2,12,11.2,10].map(v=>[v,bat(100,v),bat(target,v),bat(target,v)/2]),
  limits:[target/dcBudget(48), target/dcBudget(45.6),dcBudget(45.6)-target],
  spr:[20*5*.9,20*5*.9*.95]
};
console.log(JSON.stringify(result,null,2));
