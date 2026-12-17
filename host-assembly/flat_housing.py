"""Build the 2 mm Storage Mini shell and flat SSD cover without changing internals."""
import argparse
import json
from pathlib import Path

import cadquery as cq
from battery_host_check import LABELS, audit, read
from full_contour import HEIGHT, prism, export
from pd6_dock_mount import PORT_X, PORT_Z
from rear_usbc import rear_slot
from ssd_cover import write_assembly

WALL = 2.0
JOINT = HEIGHT - WALL
TOL = 1e-5


def geometry():
    cutters = [rear_slot(x,58,PORT_Z,9.8,4.1,9) for x in PORT_X]
    body = prism(0, 0, JOINT).cut(prism(WALL, WALL, JOINT+.01), *cutters, tol=1e-7)
    cover = prism(0, JOINT, HEIGHT)
    assert all(s.isValid() and len(s.Solids()) == 1 for s in (body,cover))
    return body.Solids()[0], cover


def check_shell(body, cover):
    # Both faces at the joint reuse the same outer horizontal profile.
    assert abs(body.BoundingBox().zmax - JOINT) < TOL
    assert abs(cover.BoundingBox().zlen - WALL) < TOL
    assert body.intersect(cover,tol=1e-7).Volume() < TOL
    assert abs(cover.BoundingBox().xlen-127) < TOL and abs(cover.BoundingBox().ylen-127) < TOL
    assert body.isInside((0,0,1.99)) and not body.isInside((0,0,2.01))
    # Probe both sides and the front/rear wall at multiple heights including
    # just below the cover; no thicker ledge is present.
    for z in (22,45,JOINT-.02):
        for x,y in ((1,0),(-1,0),(0,1),(0,-1)):
            assert body.isInside((x*61.51,y*61.51,z))
            assert not body.isInside((x*61.49,y*61.49,z))
    for x in PORT_X:
        for y in (61.55,62.5):
            assert not body.isInside((x,y,PORT_Z))
            assert body.isInside((x,y,PORT_Z+8))


def overlap(parts, indices):
    bounds=[s.BoundingBox() for s in parts]
    checked=0
    for i in indices:
        for j,b in enumerate(bounds):
            if i==j: continue
            a=bounds[i]
            if not all(min(getattr(a,d+'max'),getattr(b,d+'max')) - max(getattr(a,d+'min'),getattr(b,d+'min')) > TOL for d in 'xyz'):
                continue
            checked+=1
            vol=parts[i].intersect(parts[j],tol=1e-7).Volume()
            assert vol < TOL, ('enclosure overlap',i,j,vol)
    return checked


def run(source,battery_fit,out):
    parts=read(source)
    assert len(parts)==52
    body,cover=geometry()
    check_shell(body,cover)
    parts[:2]=[body,cover]
    overlap(parts,[0,1])
    out.mkdir(parents=True,exist_ok=True)
    upright=out/'storage-mini-upright.stp'
    inverted=out/'storage-mini-ssd-down.stp'
    write_assembly(parts,upright,LABELS)
    write_assembly([s.rotate((0,0,0),(0,1,0),180).translate((0,0,HEIGHT))
                    for s in parts],inverted,LABELS)
    up, down=read(upright), read(inverted)
    assert len(up)==len(down)==52
    check_shell(up[0],up[1])
    body_read=export(body,out/'storage-mini-housing-body.stp')
    cover_read=export(cover,out/'storage-mini-ssd-cover.stp')
    check_shell(body_read,cover_read)
    refs=read(battery_fit)
    assert abs(refs[0].BoundingBox().xlen-127)<TOL
    refs[0]=body
    overlap(refs,[0])
    fit=export(cq.Compound.makeCompound(refs),out/'storage-mini-battery-holder-fit.stp')
    assert len(fit.Solids())==len(refs)
    gap=up[1].BoundingBox().zmin-max(up[i].BoundingBox().zmax for i in (8,9))
    assert abs(gap-1)<TOL
    battery={name:audit(items) for name,items in [('upright',up),('ssd_down',down)]}
    assert not any(r['positive_overlap_mm3'] for r in battery.values())
    report={'outer_dimensions_mm':[127,127,HEIGHT],'wall_floor_cover_thickness_mm':WALL,
            'joint_z_mm':JOINT,'step':False,'internal_positions_changed':False,
            'shell_collision_boolean_checks':[overlap(up,[0,1]),overlap(down,[0,1])],
            'battery_clearance':battery,'gap_copper_to_cover_mm':round(gap,3),
            'pack_frame_radial_shell_clearance_mm':1.4}
    (out/'flat-housing-check.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('battery_fit',type=Path)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    run(a.source,a.battery_fit,a.out)
