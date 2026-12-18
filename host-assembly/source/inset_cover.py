"""Generate the flush inset shell/cover parts, or verify them in a full host STEP."""
import argparse
import json
from pathlib import Path

from flat_housing import WALL, JOINT, shell_below_joint, overlap
from full_contour import HEIGHT, prism, export
from step_io import read

TOL = 1e-5


def geometry():
    base = shell_below_joint()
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

def export_parts(out):
    out.mkdir(parents=True, exist_ok=True)
    paths = [out / name for name in ("storage-mini-housing-body.stp", "storage-mini-ssd-cover.stp")]
    for solid, path in zip(geometry(), paths, strict=True):
        export(solid, path)
    parts = [read(path) for path in paths]
    assert all(len(part) == 1 for part in parts)
    return check([part[0] for part in parts])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--parts-out", type=Path, help="Export separate shell and cover STEP files")
    mode.add_argument("--assembly", type=Path, help="Check only; do not modify an existing full host STEP")
    parser.add_argument("--ssd-down", action="store_true")
    args = parser.parse_args()
    if args.parts_out:
        if args.ssd_down:
            parser.error("--ssd-down applies only to --assembly")
        checks = export_parts(args.parts_out)
    else:
        parts = read(args.assembly)
        assert len(parts) == 50, "Expected the current grouped host, with 50 solids"
        checks = check(parts, args.ssd_down)
    print(json.dumps({"enclosure_boolean_pair_checks": checks, "wall_mm": WALL, "inset_mm": WALL}))
