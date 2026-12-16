// Aspen 2.8cc R-513A, 3000 rpm. Manufacturer capacity and input columns
// at -1.1 and 4.4 C evaporating, 48.9 and 60 C condensing (PDF pp. 1, 4).
const assert = require('node:assert/strict');
const rows = [
  { tc: 48.9, capacity: [194, 278], input: [142, 138] },
  { tc: 60, capacity: [136, 214], input: [176, 182] },
];
const lerp = (a,b,t) => a + (b-a)*t;
function point(tc, coldW=200) {
  const [a,b] = rows, t = (tc-a.tc)/(b.tc-a.tc);
  if (!Number.isFinite(t) || t<0 || t>1) throw new RangeError('No condenser-temperature extrapolation');
  const [q0,q1] = a.capacity.map((v,i)=>lerp(v,b.capacity[i],t));
  const w = (coldW-q0)/(q1-q0);
  if (!Number.isFinite(w) || w<0 || w>1) throw new RangeError('Load not bracketed by evaporating-temperature data');
  const inputW = lerp(...a.input.map((v,i)=>lerp(v,b.input[i],t)),w);
  return { condensingC:tc, evaporationC:lerp(-1.1,4.4,w), coldW, inputW, rejectW:coldW+inputW };
}
function air(point, cfm, inletC=35) {
  const wattsPerK = cfm * 0.00047194745 * 1.145 * 1006; // chosen moist-air approximation
  const riseC = point.rejectW / wattsPerK;
  const outletC = inletC + riseC;
  const effectiveness = riseC / (point.condensingC-inletC);
  const uaProxyWPerK = wattsPerK > 0 && effectiveness>0 && effectiveness<1
    ? -wattsPerK*Math.log1p(-effectiveness)
    : null;
  return {cfm,inletC,riseC,outletC,uaProxyWPerK}; // null means unattainable in this idealization
}
function test() {
  assert.equal(point(60,214).inputW,182);
  assert.equal(point(48.9,194).inputW,142);
  assert.equal(point(60,214).rejectW,396);
  assert.throws(()=>point(61),RangeError);
  assert.throws(()=>point(55,400),RangeError);
  assert(air(point(55),45).uaProxyWPerK > air(point(55),60).uaProxyWPerK);
  assert.equal(air(point(55),30,40).uaProxyWPerK,null);
}
if (require.main===module) {
  test();
  console.log(JSON.stringify([48.9,55,60].map(tc=>{
    const p=point(tc); return {...p,air:[60,45].map(q=>air(p,q))};
  }),null,2));
}
module.exports={point,air,test};
