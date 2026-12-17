#!/usr/bin/env node
"use strict";
const fs=require("node:fs"), path=require("node:path"), crypto=require("node:crypto");
const K=["in_uAh","out_uAh","in_uWh","out_uWh"];
const nat=x=>Number.isSafeInteger(x)&&x>=0;
const id=x=>typeof x==="string"&&/^[a-zA-Z0-9_-]{1,64}$/.test(x);
const counters=x=>x&&K.every(k=>nat(x[k]));
const hash=s=>crypto.createHash("sha256").update(s).digest("hex");
const eq=(a,b)=>K.every(k=>a[k]===b[k]);
const zero=()=>Object.fromEntries(K.map(k=>[k,0]));
const bins=x=>Object.fromEntries(K.map(k=>[k,x[k]]));
function snapshot(dir,packId){
  const rows=[0,1].flatMap(i=>{
    try{
      const w=JSON.parse(fs.readFileSync(path.join(dir,packId+"."+i),"utf8"));
      if(typeof w.payload!=="string"||hash(w.payload)!==w.sha256)return [];
      const s=JSON.parse(w.payload);
      return s.schema===1&&s.packId===packId&&nat(s.rev)&&nat(s.seq)&&id(s.epoch)&&
        id(s.calibration)&&counters(s.last)&&counters(s.total)&&typeof s.partial==="boolean"?[s]:[];
    }catch(e){if(e.code&&e.code!=="ENOENT")throw e;return [];}
  });
  const sorted=rows.sort((a,b)=>b.rev-a.rev);
  if(sorted.length>1&&sorted[0].rev===sorted[1].rev&&JSON.stringify(sorted[0])!==JSON.stringify(sorted[1]))
    throw Error("conflicting journal slots");
  return sorted[0]??null;
}
function persist(dir,s){
  const dest=path.join(dir,s.packId+"."+(s.rev%2));
  const temp=dest+"."+crypto.randomUUID()+".tmp";
  const payload=JSON.stringify(s);
  try {
    const fd=fs.openSync(temp,"wx",0o600);
    try{fs.writeFileSync(fd,JSON.stringify({payload,sha256:hash(payload)}));fs.fsyncSync(fd);}
    finally{fs.closeSync(fd);}
    fs.renameSync(temp,dest);
    const d=fs.openSync(dir,"r");try{fs.fsyncSync(d);}finally{fs.closeSync(d);}
  } finally{try{fs.unlinkSync(temp);}catch(e){if(e.code!=="ENOENT")throw e;}}
}
function accept(dir,f){
  if(!f||![f.packId,f.epoch,f.calibration].every(id)||!nat(f.seq)||!counters(f.absolute))
    throw Error("invalid pack telemetry");
  // Durable single writer. Transport authentication and monotonic epoch enforcement
  // belong to pack/EC integration; this function is not a safety controller.
  const old=snapshot(dir,f.packId), current=bins(f.absolute);
  const oldEpochs=old?.retired??[];
  if(!Array.isArray(oldEpochs)||oldEpochs.some(x=>!id(x)))throw Error("invalid epoch history");
  if(oldEpochs.includes(f.epoch))throw Error("retired pack counter epoch");
  const continuous=old&&old.epoch===f.epoch;
  if(continuous&&old.calibration!==f.calibration)throw Error("calibration change requires new epoch");
  if(continuous&&f.seq<=old.seq){
    if(f.seq===old.seq&&eq(old.last,current))return old;
    throw Error("stale or conflicting pack counter");
  }
  const total=old?{...old.total}:zero();
  if(continuous)for(const k of K){
    const d=current[k]-old.last[k];if(d<0||!nat(total[k]+d))throw Error("counter regressed or overflowed");
    total[k]+=d;
  }
  const s={schema:1,packId:f.packId,epoch:f.epoch,calibration:f.calibration,seq:f.seq,
    rev:(old?.rev??-1)+1,last:current,total,partial:continuous?old.partial:true,
    retired:old&&!continuous?[...oldEpochs,old.epoch]:oldEpochs,
    socPct:null,remainingWh:null,remainingMinutes:null};
  persist(dir,s);return s;
}
if(require.main===module){
  const [dir,line]=process.argv.slice(2);
  if(!dir||!line)throw Error("usage: node lfp-energy-journal.js EXISTING_DIR FRAME_JSON");
  console.log(JSON.stringify(accept(dir,JSON.parse(line))));
}
module.exports={accept,snapshot};
