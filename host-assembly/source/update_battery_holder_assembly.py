"""Update the 2 mm Storage Mini host from an immutable baseline."""
import argparse,hashlib,json
from pathlib import Path
import cadquery as cq
from battery_cradle_contour import build,save,V,BORE
from group_host_assembly import export_groups
from step_io import read
NAMES=("storage-mini-upright.stp","storage-mini-ssd-down.stp")
OLD=("e2fea1a5c34171a5dd88e71034854d1e21c2bc79","1f37bc95cf87b4274e69e209a40945e184f32891")
def blob(p):
    b=p.read_bytes()
    return hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
def down(s):
    return s.rotate((0,0,0),(0,1,0),180).translate(V(0,0,50.8))
def ahead(g,f):
    return abs(g.intersect(f,tol=1e-7).Volume())<1e-4
def compare(oldpath,newpath):
    a,b=read(oldpath),read(newpath)
    assert len(a)==len(b)==50
    changes={}; unchanged={}
    for i,(s,t) in enumerate(zip(a,b)):
        d=t.Center()-s.Center()
        av,bv=s.Volume(),t.Volume()
        if i in (20,21):
            changes[i]=dict(kind="carrier_half",old_volume=av,new_volume=bv); continue
        delta=[]
        for n in ("xmin","xmax","ymin","ymax","zmin","zmax"):
            diff=getattr(t.BoundingBox(),n)-getattr(s.BoundingBox(),n)
            delta.append(abs(diff))
        assert abs(d.x)<1e-5 and abs(d.y)<1e-5 and abs(d.z)<1e-5 and abs(av-bv)<.001 and max(delta)<1e-5,(i,d.toTuple(),delta)
        data=dict(volume_difference_mm3=bv-av,center_motion_mm=d.toTuple(),max_bbox_residual_mm=max(delta))
        unchanged[i]=data
    return dict(unchanged=unchanged,changed=changes,bytes=newpath.stat().st_size,
                sha256=hashlib.sha256(newpath.read_bytes()).hexdigest())
def inspect_board_pockets(host,lo,hi):
    result=[]
    for i in range(4):
        board=host[30+i]
        components=(host[34+i*2],host[35+i*2])
        def vol(shape,x,y,z):
            item=shape.translate(V(x,y,z))
            return [round(s.intersect(item,tol=1e-7).Volume(),6) for s in (lo,hi)]
        nominal=[vol(s,0,0,0) for s in (board,*components)]
        seat=vol(board,0,0,-.1)
        sides=[vol(board,*d) for d in ((.3,0,0),(-.3,0,0),(0,.3,0),(0,-.3,0))]
        lift=[[vol(s,0,0,h) for s in (board,*components)] for h in (.35,1.,2.,5.,7.)]
        assert not any(v for q in nominal for v in q)
        assert seat[0]>0 and all(t[0]>0 for t in sides)
        result.append(dict(board=i+1,board_z_mm=[board.BoundingBox().zmin,board.BoundingBox().zmax],
                           nominal_intersections_mm3=nominal,down_point_mm3=seat,side_points_mm3=sides,
                           upward_points_mm={"0.35":lift[0],"1.0":lift[1],"2.0":lift[2],"5.0":lift[3],"7.0":lift[4]},
                           board_positive_z_retention_validated=False))
    return result

def run(basedir,out):
    sources=[basedir/n for n in NAMES]
    assert tuple(blob(s) for s in sources)==OLD
    out.mkdir(parents=True,exist_ok=True)
    audit={}
    lo,hi=build(audit)
    base=read(sources[0]);cells=base[22:30]
    cbox=cells[0].BoundingBox(); ax=(cbox.zmin+cbox.zmax)/2
    loz=lo.BoundingBox().zmin; hiz=hi.BoundingBox().zmax
    floor=base[0].intersect(cq.Solid.makeBox(132,132,2.01,V(-66,-66,-.01)))
    floor_clearance=lo.distance(floor); top_clearance=base[3].BoundingBox().zmin-hiz
    assert abs(floor_clearance-2.20)<1e-4 and abs(top_clearance-.30)<1e-4
    assert abs(loz-cbox.zmin)<1e-4 and abs(hiz-cbox.zmax)<1e-4
    assert (ax-BORE)<loz<hiz<(ax+BORE)
    for sh in (lo,hi):
        assert all(ahead(sh,x) for x in [base[0],base[3],*cells,*base[30:42]])
    for i,c in enumerate(cells):
        for z in (0,.5,2,8,16):
            assert ahead(lo,c.translate(V(0,0,z))) and ahead(hi.translate(V(0,0,z)),c)
        for k,d in ((0,.55),(0,-.55),(1,.55),(1,-.55),(2,.55),(2,-.55)):
            a=[0.,0.,0.];a[k]=d
            moved=c.translate(V(*a))
            assert not(ahead(lo,moved) and ahead(hi,moved)),(i,k,d,"clearance without stop")
    save(cq.Compound.makeCompound([lo,hi]),out/"storage-mini-battery-holder.stp",2)
    save(cq.Compound.makeCompound([base[0],lo,hi,*cells,*base[30:42]]),out/"storage-mini-battery-holder-fit.stp",23)
    report=dict(hosts={},bore_audit=audit,board_pocket_audit=inspect_board_pockets(base,lo,hi),geometry=dict(bore_count=8,pcb_pocket_count=4,halves=2,
        cell_dz_mm=0.0,split_z_mm=ax,bore_tool_diameter_mm=2*BORE,
        no_material_above_or_below_cell_extent=True,nominal_floor_clearance_mm=round(floor_clearance,5),
        nominal_backplane_clearance_mm=round(top_clearance,5),closed_transverse_bores=False,
        opening_at_top_and_bottom_mm=round(2*(BORE**2-(hiz-ax)**2)**.5,5),
        upward_removal_probes=80,cell_loaded_restraint_probes=48,manufacturing_validated=False))
    (out/"block-initial-check.json").write_text(json.dumps(report,indent=2))
    print("verified holder and fit",flush=True)
    for j,(n,src) in enumerate(zip(NAMES,sources)):
        old=read(src); parts=[lo,hi]; loc=parts if j==0 else [down(s) for s in parts]
        for g in loc:
            bb=g.BoundingBox()
            for i,f in enumerate(old):
                if i in (20,21): continue
                ff=f.BoundingBox()
                if bb.zmax<ff.zmin-1e-6 or bb.zmin>ff.zmax+1e-6: continue
                assert ahead(g,f),(j,i)
        tmp=out/(".tmp-"+n)
        cq.exporters.export(cq.Compound.makeCompound(old[:20]+loc+old[22:]),str(tmp),exportType="STEP")
        export_groups(tmp,out/n)
        tmp.unlink()
        report["hosts"][n]=compare(src,out/n)
    (out/"battery-host-replacement-check.json").write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--baseline-dir",type=Path,required=True)
    cli.add_argument("--out",type=Path,required=True)
    a=cli.parse_args()
    run(a.baseline_dir,a.out)
