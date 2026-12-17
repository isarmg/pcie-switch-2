"use strict";
const {test}=require("node:test"), assert=require("node:assert/strict");
const fs=require("node:fs"), path=require("node:path"), os=require("node:os");
const {spawnSync}=require("node:child_process");
const file=path.join(__dirname,"lfp-energy-journal.js");
function dir(t){const d=fs.mkdtempSync(path.join(os.tmpdir(),"lfp-ledger-"));t.after(()=>fs.rmSync(d,{recursive:true,force:true}));return d;}
function run(d,n,u,add={},fail=false){
  const f={packId:"PACK-A",epoch:"E1",calibration:"C1",seq:n,
    absolute:{in_uAh:u,out_uAh:u*2,in_uWh:u*13,out_uWh:u*24},...add};
  const s=spawnSync(process.execPath,[file,d,JSON.stringify(f)],{encoding:"utf8"});
  if(fail){assert.notEqual(s.status,0,s.stdout);return s.stderr;}
  assert.equal(s.status,0,s.stderr);return JSON.parse(s.stdout);
}
test("independent host processes restore four directional totals",t=>{
  const d=dir(t);assert.equal(run(d,1,100).total.in_uAh,0);
  assert.deepEqual(run(d,4,110).total,{in_uAh:10,out_uAh:20,in_uWh:130,out_uWh:240});
  assert.equal(run(d,5,111).total.in_uWh,143);
});
test("retried frame is idempotent; conflicting and stale frames rejected",t=>{
  const d=dir(t);run(d,1,100);const a=run(d,2,110);
  assert.deepEqual(run(d,2,110),a);
  assert.match(run(d,2,111,{},true),/stale or conflicting/);
  assert.match(run(d,1,99,{},true),/stale or conflicting/);
});
test("counter rollover or calibration change cannot silently rewrite history",t=>{
  const d=dir(t);run(d,1,100);run(d,2,110);
  assert.match(run(d,3,0,{},true),/regressed/);
  assert.match(run(d,3,111,{calibration:"C2"},true),/new epoch/);
  const a=run(d,1,1,{epoch:"E2",calibration:"C2"});
  assert.equal(a.total.in_uAh,10);assert.equal(a.socPct,null);assert.equal(a.partial,true);
  assert.match(run(d,3,111,{},true),/retired/);
  assert.equal(run(d,2,4,{epoch:"E2",calibration:"C2"}).total.in_uAh,13);
});
test("pack swap keeps ledgers separate",t=>{
  const d=dir(t);run(d,1,100);run(d,2,110);
  assert.equal(run(d,3,200,{packId:"PACK-B"}).total.in_uAh,0);
  assert.equal(run(d,4,115).total.in_uAh,15);
});
test("simulated corrupt newest slot recovers and reconciles absolute counters",t=>{
  const d=dir(t);run(d,1,100);run(d,2,110);
  fs.writeFileSync(path.join(d,"PACK-A.1"),"truncated");
  assert.equal(run(d,3,115).total.in_uAh,15);
});
test("first observation and loss of both slots never invent a pack baseline",t=>{
  const d=dir(t);run(d,1,100);run(d,2,110);
  for(const i of [0,1])fs.writeFileSync(path.join(d,"PACK-A."+i),"bad");
  const a=run(d,3,130);assert.equal(a.partial,true);
  assert.equal(a.total.in_uAh,0);assert.equal(a.remainingWh,null);
});
test("invalid path-like pack identifier rejected",t=>{
  assert.match(run(dir(t),1,0,{packId:"../bad"},true),/invalid pack telemetry/);
});
