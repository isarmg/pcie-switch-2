"""Rear port V2 height screen, with optional read-only CAD keep-out probe."""
import argparse
import json
import hashlib
from pathlib import Path

DRAWINGS={
 "GCT USB4200-03-A":{"center_mm":5.05,"center_tol_mm":.25,"mouth_min_mm":8.32,"mouth_max_mm":8.40,
                    "source":"GCT USB4200 Rev A p1", "body_depth_mm":14.30,"body_depth_tol_mm":.30,
                    "projecting_nose_depth_mm":4.65,"projecting_nose_depth_tol_mm":.25,
                    "vendor_240W_rating":True,"vendor_data_rate_Gbps":10},
 "Molex 228658-0003":{"center_mm":5.04,"center_tol_mm":.25,"mouth_min_mm":8.32,"mouth_max_mm":8.40,
                      "source":"Molex 2286580001 Rev B1 p1","vendor_240W_rating":"series only","vendor_data_rate_Gbps":10},
}

def screen(report):
    stack=report["stack_from_external_bottom_mm"]
    lo,hi=stack["PCB"]
    port=report["port_center_Z_mm"]
    # Unchanged aperture in current pd6_dock_mount.run, not the 9.0 mm proxy.
    panel_lo,panel_hi=port-4.9,port+4.9
    out={}
    for name,a in DRAWINGS.items():
        h,e=a["center_mm"],a["center_tol_mm"]
        data={}
        for mount,c in (("top",hi+h),("mirrored_bottom_check_only",lo-h)):
            low=max(0,panel_lo-(c-e)+a["mouth_max_mm"]/2)
            high=max(0,(c+e)+a["mouth_max_mm"]/2-panel_hi)
            bestlo=max(0,panel_lo-(c+e)+a["mouth_min_mm"]/2)
            besthi=max(0,(c-e)+a["mouth_min_mm"]/2-panel_hi)
            data[mount]=dict(center_Z_mm=c,center_delta_mm=c-port,
                  best_low_obstruction_mm=bestlo,best_high_obstruction_mm=besthi,
                  worst_low_obstruction_mm=low,worst_high_obstruction_mm=high,
                  full_opening_individual_tolerances_accept=max(low,high)<1e-9)
        out[name]=dict(drawing=a,mounts=data,top_mount_seating_Z_if_centered_mm=port-h,
                       usb4_40Gbps_supported=False,approved=False)
    return dict(current_PCB_Z_mm=[lo,hi],fixed_port_Z_mm=port, aperture_Z_mm=[panel_lo,panel_hi],
                nominal_required_center_relative_top_mm=port-hi,
                nominal_required_center_relative_bottom_mm=port-lo,
                fixed_X_mm=report["port_centers_X_mm"],tested=out,
                production_or_EPR_system_qualification=False)

def cad(path):
    from pd6_dock_mount import PORT_X
    from copper_core import block
    from step_io import read

    parts = read(path)
    assert len(parts) == 50, "Expected current grouped upright host"
    shell_bounds = parts[0].BoundingBox()
    board_bounds = parts[2].BoundingBox()
    assert abs(shell_bounds.zmin) < 1e-5 and abs(shell_bounds.zmax - 50.8) < 1e-5
    assert abs(board_bounds.zmin - 25.2) < 1e-5 and abs(board_bounds.zmax - 26.8) < 1e-5
    upper = parts[21]
    from full_contour import prism
    shell_boundary = prism(0, 22, 23)
    results = []
    for x in PORT_X:
        probe = block((x - .01, 55.5, x + .01, 66), 22, 23)
        bracket = upper.intersect(probe, tol=1e-7)
        boundary = shell_boundary.intersect(probe, tol=1e-7)
        assert boundary.Volume() > 1e-4
        outer_y = boundary.BoundingBox().ymax
        carrier_y = bracket.BoundingBox().ymax if bracket.Volume() > 1e-4 else None
        results.append({"X_mm": x, "probe_Z_mm": [22, 23], "carrier_present_in_slice": carrier_y is not None,
                        "carrier_rear_Y_mm": carrier_y, "outer_shell_Y_mm": outer_y,
                        "flush_axial_budget_mm": outer_y - carrier_y if carrier_y is not None else None,
                        "budget_at_0p7mm_protrusion_mm": outer_y + .7 - carrier_y if carrier_y is not None else None})
    return results

def norm(v):
    if isinstance(v,float):return round(v,4)
    if isinstance(v,list):return list(map(norm,v))
    if isinstance(v,dict):return {k:norm(n) for k,n in v.items()}
    return v

def selftest(out):
    assert abs(out["nominal_required_center_relative_top_mm"]+1.4)<1e-9
    a=out["tested"]["GCT USB4200-03-A"]["mounts"]
    assert abs(a["top"]["best_high_obstruction_mm"]-5.46)<1e-9
    assert abs(a["mirrored_bottom_check_only"]["best_low_obstruction_mm"]-4.26)<1e-9
    assert not any(v["full_opening_individual_tolerances_accept"]
                   for data in out["tested"].values() for v in data["mounts"].values())

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--assembly", type=Path, help="Optionally probe an exact grouped upright STEP")
    a=p.parse_args()
    report=json.loads((Path(__file__).resolve().parents[1] / "reports" / "pd6-dual-vapor-chambers.json").read_text())
    out=screen(report)
    selftest(out)
    if a.assembly:
        with a.assembly.open("rb") as stream:
            out["carrier_probe_step_sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
        out["carrier_axial_probe"] = cad(a.assembly)
    print(json.dumps(norm(out),indent=2))
