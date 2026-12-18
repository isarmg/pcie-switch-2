#!/usr/bin/env python3
"""Rebuild latest installed 2mm Storage Mini cradle + both grouped hosts."""
import argparse,hashlib,json
from pathlib import Path
import cadquery as cq
from battery_cradle_contour import carrier_parts,save,V
from group_host_assembly import export_groups

OLD=("b52573eaeb8331955cb6b234c9c0e20809581399","1c2257a933bd1f57a6b53250d4300c34a7a42275")
NAMES=("storage-mini-upright.stp","storage-mini-ssd-down.stp")
REPLACED=(20,21)
def sha_bytes(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def git_blob(p):
    b=p.read_bytes()
    return hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
def read(p):
    sh=cq.importers.importStep(str(p)).val()
    assert sh.isValid()
    return sh.Solids()
def to_down(s):
    return s.rotate((0,0,0),(0,1,0),180).translate(V(0,0,50.8))
def report_host(oldpath,outpath):
    old,back=read(oldpath),read(outpath)
    assert len(old)==len(back)==50
    untouched=[]; changed=[]
    for i,(a,b) in enumerate(zip(old,back)):
        av,bv=a.Volume(),b.Volume()
        if i in REPLACED:
            assert abs(av-bv)>1
            changed.append(dict(index=i,old_volume=av,new_volume=bv))
            continue
        aa,bb=a.BoundingBox(),b.BoundingBox()
        delta=max(abs(getattr(aa,k)-getattr(bb,k)) for k in ('xmin','xmax','ymin','ymax','zmin','zmax'))
        center=(a.Center()-b.Center()).Length
        assert abs(av-bv)<.001 and delta<1e-5 and center<1e-5,(i,abs(av-bv),delta,center)
        untouched.append(dict(index=i,delta_volume_mm3=abs(av-bv),delta_center_mm=center,delta_bound_mm=delta))
    return dict(original_git_blob=git_blob(oldpath),new_sha256=sha_bytes(outpath),new_bytes=outpath.stat().st_size,
                reopened_solids=len(back),untouched=untouched,changed=changed)
def run(inputs,out):
    out.mkdir(parents=True,exist_ok=True)
    inputs=[inputs/n for n in NAMES]
    assert tuple(git_blob(p) for p in inputs)==OLD
    lo,hi,*tail=carrier_parts(2.4,2.0)
    upright=[s.translate(V(0,0,-1)) for s in (lo,hi)]
    host=read(inputs[0])
    for path,solids in (("storage-mini-battery-holder.stp",upright),
                       ("storage-mini-battery-holder-fit.stp",[host[0],*upright,*host[22:42]])):
        save(cq.Compound.makeCompound(solids),out/path,len(solids))
    result=dict(battery_check=tail[-1],hosts={})
    for i,(name,src) in enumerate(zip(NAMES,inputs)):
        old=read(src)
        loc=upright if i==0 else [to_down(s) for s in upright]
        if i==1:
            for j in REPLACED:
                assert to_down(host[j]).intersect(old[j]).Volume()>old[j].Volume()-.01
        for g in loc:
            gg=g.BoundingBox()
            for j,f in enumerate(old):
                if j in REPLACED: continue
                ff=f.BoundingBox()
                if gg.zmax<ff.zmin-1e-6 or gg.zmin>ff.zmax+1e-6: continue
                v=g.intersect(f).Volume()
                assert abs(v)<1e-4,(i,j,v)
        tmp=out/(".temporary-"+name)
        cq.exporters.export(cq.Compound.makeCompound(old[:20]+loc+old[22:]),str(tmp),exportType="STEP")
        export_groups(tmp,out/name)
        tmp.unlink()
        result["hosts"][name]=report_host(src,out/name)
    (out/"battery-host-replacement-check.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--baseline-dir",type=Path,required=True,help="Directory containing the two 4f7921b host assemblies")
    cli.add_argument("--out",type=Path,required=True)
    a=cli.parse_args()
    run(a.baseline_dir,a.out)
