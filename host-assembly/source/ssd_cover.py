"""Split the one-piece upright Storage Mini shell into a body and removable SSD lid."""
import argparse
from pathlib import Path

import cadquery as cq
from full_contour import HEIGHT, WALL, prism, export

RECESS = 3.0
RECESS_INSET = 1.8
SEAM = 0.20
TOL = 1e-5


def split_shell(original):
    shoulder_z = HEIGHT - RECESS
    pocket = prism(RECESS_INSET, shoulder_z, HEIGHT)
    lid = prism(RECESS_INSET + SEAM, shoulder_z, HEIGHT)
    body = original.cut(pocket, tol=1e-7)
    for part in (body, lid):
        assert part.isValid() and len(part.Solids()) == 1
    assert body.intersect(lid, tol=1e-7).Volume() < TOL
    assert lid.cut(original, tol=1e-7).Volume() < TOL
    assert body.intersect(lid.translate((0, 0, .01)), tol=1e-7).Volume() < TOL
    support = body.intersect(lid.translate((0, 0, -.01)), tol=1e-7).Volume() / .01
    assert support > 100, support
    return body.Solids()[0], lid, support


def write_assembly(parts, path, labels=None):
    labels = labels or {}
    assembly = cq.Assembly(name="Storage Mini")
    for i, solid in enumerate(parts):
        name = {0: 'Housing body', 1: 'Removable SSD cover'}.get(i, f'Internal part {i-1:02d}')
        assembly.add(solid, name=labels.get(i,name))
    assembly.export(str(path), exportType="STEP")
    check = cq.importers.importStep(str(path)).val()
    assert check.isValid() and len(check.Solids()) == len(parts)
    for attr in ('xmin','xmax','ymin','ymax','zmin','zmax'):
        assert abs(getattr(check.BoundingBox(),attr)-getattr(cq.Compound.makeCompound(parts).BoundingBox(),attr)) < TOL
    raw = path.read_text()
    assert "'Housing body'" in raw and "'Removable SSD cover'" in raw


def run(source, out):
    solids = cq.importers.importStep(str(source)).val().Solids()
    assert len(solids) == 51
    shells = [s for s in solids if abs(s.BoundingBox().zlen - HEIGHT) < TOL]
    assert len(shells) == 1
    original = shells[0]
    body, lid, bearing = split_shell(original)
    internals = [solid for solid in solids if solid is not original]
    assert all(lid.intersect(s, tol=1e-7).Volume() < TOL for s in internals)
    assert all(lid.translate((0,0,.01)).intersect(s,tol=1e-7).Volume() < TOL for s in internals)
    assert all(body.intersect(s,tol=1e-7).Volume() < TOL for s in internals)
    out.mkdir(parents=True, exist_ok=True)
    parts = [body, lid, *internals]
    write_assembly(parts, out / "storage-mini-upright.stp")
    flipped = [s.rotate((0,0,0),(0,1,0),180).translate((0,0,HEIGHT)) for s in parts]
    write_assembly(flipped, out / "storage-mini-ssd-down.stp")
    export(body, out / "storage-mini-housing-body.stp")
    export(lid, out / "storage-mini-ssd-cover.stp")
    print(f"52 solids per assembly, 3 mm recess, 0.20 mm side seam; bearing area {bearing:.2f} mm²")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Upright STEP with the original one-piece shell")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.source, args.out)
