"""Inset independent top panel into the full-height G4 shell with no ledge."""
import argparse
import json
from pathlib import Path

import cadquery as cq
from battery_host_check import LABELS, read
from flat_housing import WALL, JOINT, geometry as flat_geometry, overlap
from full_contour import HEIGHT, prism, export
from ssd_cover import write_assembly

TOL = 1e-5


def geometry():
    base, _ = flat_geometry()
    rim = prism(0,JOINT,HEIGHT).cut(prism(WALL,JOINT-.01,HEIGHT+.01),tol=1e-7)
    body=base.fuse(rim,tol=1e-7).clean()
    cover=prism(WALL,JOINT,HEIGHT)
    assert body.isValid() and len(body.Solids())==1
    return body.Solids()[0],cover


def check(parts,inverted=False):
    body,cover=parts[:2]
    if inverted:
        body,cover=(s.translate((0,0,-HEIGHT)).rotate((0,0,0),(0,1,0),180) for s in (body,cover))
    b,c=body.BoundingBox(),cover.BoundingBox()
    for got,want in ((b.xlen,127),(b.ylen,127),(b.zlen,50.8),
                     (c.xlen,123),(c.ylen,123),(c.zlen,2),
                     (b.zmax,c.zmax),(c.zmin,JOINT),
                     (c.xmin-b.xmin,2),(b.xmax-c.xmax,2),
                     (c.ymin-b.ymin,2),(b.ymax-c.ymax,2)):
        assert abs(got-want)<TOL, (got,want)
    # Verify all four straight faces extend to the top at the same 2 mm
    # thickness; no ledge or vertical change in wall thickness at Z=48.8.
    for z in (JOINT-.05,JOINT+.05,HEIGHT-.05):
        for x,y in ((1,0),(-1,0),(0,1),(0,-1)):
            assert body.isInside((x*61.51,y*61.51,z))
            assert not body.isInside((x*61.49,y*61.49,z))
    assert body.intersect(cover,tol=1e-7).Volume()<TOL
    # Verify the G4 edge follows the same inward-offset contour, including all corners.
    target=prism(2,JOINT,HEIGHT)
    assert abs(target.Volume()-cover.Volume())<.01
    assert target.cut(cover,tol=1e-7).Volume()<.01
    assert cover.cut(target,tol=1e-7).Volume()<.01
    return overlap(parts,[0,1])


def shape_datum(s):
    b=s.BoundingBox()
    return [getattr(b,k) for k in ('xmin','xmax','ymin','ymax','zmin','zmax')]+[s.Volume()]


def run(source,old_fit,out):
    parts=read(source)
    original_internals=[shape_datum(s) for s in parts[2:]]
    assert len(parts)==52
    body,cover=geometry()
    parts[:2]=[body,cover]
    # All inside parts stay where they were. The two copper contact pads
    # must still meet the inset plate in the reopened geometry.
    out.mkdir(parents=True,exist_ok=True)
    up,down=(out/f'storage-mini-{p}.stp' for p in ('upright','ssd-down'))
    write_assembly(parts,up,LABELS)
    write_assembly([s.rotate((0,0,0),(0,1,0),180).translate((0,0,HEIGHT))
                    for s in parts],down,LABELS)
    u,d=read(up),read(down)
    for s,old in zip(u[2:],original_internals,strict=True):
        assert max(abs(a-b) for a,b in zip(shape_datum(s),old,strict=True))<.01
    for s in u[8:10]:
        assert abs(s.BoundingBox().zmax-u[1].BoundingBox().zmin)<TOL
        assert s.translate((0,0,.01)).intersect(u[1],tol=1e-7).Volume()>1
    checks=(check(u),check(d,True))
    export(body,out/'storage-mini-housing-body.stp')
    export(cover,out/'storage-mini-ssd-cover.stp')
    fit=read(old_fit)
    assert len(fit)==23
    fit[0]=body
    overlap(fit,[0])
    export(cq.Compound.makeCompound(fit),out/'storage-mini-battery-holder-fit.stp')
    report=dict(outer_mm=[127,127,50.8],top_panel_mm=[123,123,2],
                inset_per_side_mm=2,step=False,top_surfaces_flush=True,
                nominal_lateral_fit_clearance_mm=0,internal_parts_unchanged=50,
                enclosure_pair_checks_upright=checks[0],enclosure_pair_checks_ssd_down=checks[1],
                copper_cover_contact_restored=True)
    (out/'inset-cover-check.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('old_fit',type=Path)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    run(args.source,args.old_fit,args.out)
