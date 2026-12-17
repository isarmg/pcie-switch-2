"use strict";
// Screening only: constant-power 12 V path, reference geometry, no SPICE/SI or certification.
const copper=1.724e-8, alpha=.00393, temp=85, sourceV=11.4, minV=10.8;
const groundOffsetAllowance=.020; // independent upstream/downstream rail + ground drop, ohm engineering allocation
const contactMax=.030;
const round=(x,n=6)=>Number(x.toFixed(n));
function parallel(r){return 1/r.filter(Number.isFinite).reduce((a,b)=>a+1/b,0);}
function pathLength(){
  // Centerline from upper_btb_c_loop.py, including cubic S-offset.
  const u=60.03+.6+.15/2, shell=61, r=1.65, zBase=26.8+.6+.15/2+r;
  const n=1000;let curved=0, x0=u,z0=44.35;
  for(let i=1;i<=n;i++){const t=i/n,k=1-t;
    const x=(k**3+3*k*k*t)*u+(3*k*t*t+t**3)*shell, z=44.35-2.55*t;
    curved+=Math.hypot(x-x0,z-z0);x0=x;z0=z;
  }
  return (46.55-44.35)+curved+(41.8-zBase)+Math.PI/2*r+(shell-r-55.85);
}
function simulate({powerW,lengthMm=35,foils=35,railMm=1.2,throatMm=.25,throatLengthMm=1.0,
                   contacts=[.03,.03], volts=sourceV, upstreamOhm=groundOffsetAllowance}){
  if(![powerW,lengthMm,foils,railMm,throatMm,throatLengthMm,volts].every(x=>Number.isFinite(x)&&x>0)
    ||lengthMm<=throatLengthMm||!(upstreamOhm>=0))throw Error("invalid model inputs");
  const rCopper=copper*(1+alpha*(temp-20));
  const fpc=rCopper*((lengthMm-throatLengthMm)/railMm+throatLengthMm/throatMm)/(foils*1e-6);
  const group=parallel(contacts); // duplicate contacts per polarity at each end
  if(!Number.isFinite(group))throw Error("open circuit");
  const loop=fpc*2+group*4+upstreamOhm; // two polarities x two mated connectors
  const discriminant=volts**2-4*powerW*loop;
  if(discriminant<=0)throw Error("no stable high-voltage solution");
  const loadV=(volts+Math.sqrt(discriminant))/2,currentA=powerW/loadV;
  const worstPin=Math.max(...contacts.filter(Number.isFinite).map(r=>currentA*group/r));
  return {loadV:round(loadV),currentA:round(currentA),worstPinA:round(worstPin),
    fpcOhmPerRail:round(fpc),loopOhm:round(loop),totalPathHeatW:round(currentA**2*loop),
    meetsVoltage:loadV>=minV,meetsNameplateContact:worstPin<=2.5};
}
let tests=0;
function check(ok,msg){if(!ok)throw Error(msg);tests++;}
const peak=(x={})=>simulate({powerW:37.5,...x}), steady=(x={})=>simulate({powerW:25,...x});
const p=peak(),s=steady(),thin=peak({foils:18,railMm:.7}),one=peak({contacts:[contactMax,Infinity]});
const imbalanced=peak({contacts:[.015,.030]});
const severeMismatch=peak({contacts:[.005,.030]});
check(pathLength()>23&&pathLength()<25,"curve length");
check(p.loadV<s.loadV&&p.currentA>s.currentA,"peak vs steady");
check(p.meetsVoltage&&p.meetsNameplateContact,"nominal candidate DC");
check(!thin.meetsVoltage,"thin foil DC fail");
check(!one.meetsNameplateContact,"one parallel contact open");
check(imbalanced.worstPinA>p.worstPinA,"unequal sharing");
check(!severeMismatch.meetsNameplateContact,"contact asymmetry requires measurement");
check(!peak({volts:10.8}).meetsVoltage,"10.8 terminal not source target");
check(Math.abs(s.loadV+s.currentA*s.loopOhm-sourceV)<4e-6,"KVL");
check(Math.abs(p.currentA*p.loadV-37.5)<1e-5,"load power");
check(p.totalPathHeatW>s.totalPathHeatW,"resistive load heating");
console.log(JSON.stringify({
  model:"constant-power DC bound; 100us demand used as a static stress case, not a dynamic transient",
  tested:tests, assumption:{sourceV,minV,temp,sourceBoardAndReturnOhm:groundOffsetAllowance,
    powerPinOhmMax:contactMax,pathCenterlineMm:round(pathLength()),pathModelMm:35,throatTotalLengthMm:1,throatWidthMm:.25},
  25:s, "37.5":p, thin18um07mm:thin, oneContactEachPolarity:one, imbalanced, severeMismatch, worstSourceAtTerminalFloor:peak({volts:10.8})
},null,2));
