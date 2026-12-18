"""Check modeled E1.S drives and export independent reference parts from a grouped host."""
import argparse
import json
from pathlib import Path

import cadquery as cq
from step_io import read
from full_contour import export
from interior_detail import PCB, reference_pcb

TOL=1e-4
# Micron 7450 SSD Series tech product specification, p13 Fig.6.
# Digitized orthographic component outlines; not factory CAD. Heights below
# are conservative CAE envelope heights, not measured package dimensions.
TOP=[
(32.17,38.96,19.94,26.91),(27.37,40.76,2.39,12.36),
(47.35,53.55,3.79,9.37),(54.15,58.54,3.39,9.37),
(64.34,70.29,3.39,10.37),(70.37,76.32,3.39,10.17),
(96.30,104.30,15.95,21.33),(96.90,101.10,10.97,14.75)]
BOTTOM=[
(8.79,25.57,7.97,24.92),(27.37,40.76,2.39,12.16),
(44.16,56.74,11.96,30.30),(56.94,69.53,11.96,30.30),
(70.33,82.92,11.96,30.30),(83.12,95.71,11.96,30.30),
(76.32,84.32,1.40,6.18),(76.32,84.32,6.38,11.56),
(47.35,53.55,4.19,9.77),(54.15,58.54,3.99,9.77)]
HEIGHT_GAUGE=2.10


def populated():
    parts=[reference_pcb()]
    for side,rects in [('top',TOP),('bottom',BOTTOM)]:
        z=PCB/2 if side=='top' else -PCB/2-HEIGHT_GAUGE
        for a,b,c,d in rects:
            parts.append(cq.Solid.makeBox(b-a,d-c,HEIGHT_GAUGE,cq.Vector(a,c,z)))
    assert len(parts)==19
    # A single STEP entity per drive in the system layout, plus a detail STEP
    # that keeps PCB and its main modeled components individually selectable.
    fused=parts[0].fuse(*parts[1:],tol=1e-7).clean()
    assert fused.isValid() and len(fused.Solids())==1
    assert abs(fused.BoundingBox().zlen-(PCB+2*HEIGHT_GAUGE))<TOL
    assert fused.BoundingBox().zlen<5.9
    return fused.Solids()[0],parts


def intersects_bbox(a,b):
    return all(min(getattr(a,d+'max'),getattr(b,d+'max'))-
               max(getattr(a,d+'min'),getattr(b,d+'min'))>TOL for d in 'xyz')


def verify(parts,disk_ids,connector_ids,middle_id):
    bounds=[p.BoundingBox() for p in parts]
    permitted=set(zip(disk_ids,connector_ids))
    checked=0
    for i in [middle_id,*disk_ids]:
        for j,p in enumerate(parts):
            if j==i or not intersects_bbox(bounds[i],bounds[j]):continue
            ov=parts[i].intersect(p,tol=1e-7).Volume();checked+=1
            if (i,j) in permitted:
                assert abs(ov-105.1252375)<.001,(i,j,ov)
            else:
                assert ov<TOL,(i,j,ov)
    assert all(abs(bounds[i].zlen-5.77)<TOL for i in disk_ids)
    assert all(b.isValid() and len(b.Solids())==1 for b in [parts[middle_id],*map(parts.__getitem__,disk_ids)])
    return checked


def run(source, out):
    parts = read(source)
    assert len(parts) == 50, "Expected the current grouped host, with 50 solids"
    disk_ids = range(8, 14)
    socket_ids = range(14, 20)
    checked = verify(parts, disk_ids, socket_ids, 5)
    out.mkdir(parents=True, exist_ok=True)
    export(parts[5], out / "storage-mini-middle-vapor-chamber-copper.stp")
    _, detail = populated()
    disk_model = cq.Assembly(name="Micron 7450 5.9 mm mechanical reference")
    for i, part in enumerate(detail):
        disk_model.add(part, name="E1.S PCB" if i == 0 else f"Fig 6 package envelope {i:02d}")
    ref = out / "micron-7450-e1s-mechanical-reference.stp"
    disk_model.export(str(ref), exportType="STEP")
    assert len(read(ref)) == 19
    report = {"assembled_drive_and_middle_interference_checks": checked,
              "source_assembly_unchanged": True, "reference_part_solids": 19,
              "component_height_basis": "2.10 mm per side engineering envelope, not measured packages"}
    (out / "storage-stack-check.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("assembly", type=Path, help="Read-only current grouped host STEP")
    p.add_argument("--out", type=Path, required=True, help="Directory for independent reference parts only")
    a = p.parse_args()
    run(a.assembly, a.out)
