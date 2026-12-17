"""Compare a real Molex mating opening against the fixed, existing J2 datum.

Only the Y-view vertical center slice is used: even full 3D clearance cannot
pass when this slice of the opening is obscured. Not a production footprint.
"""
import json
from pathlib import Path

PART = 'Molex 228658-0003'
CH = 5.04
CH_TOL = .25
OPEN_Z = 8.34
OPEN_Z_MIN = 8.32
OPEN_Z_MAX = 8.40

def check(current):
    j2=current['ports']['J2']
    assert j2['connector_long_axis']=='Z' and j2['mount']=='direct_solder_to_system_pcb'
    assert abs(current['vertical_centerline_mm']-j2['center_Z_mm'])<1e-9
    shell_port=j2['center_Z_mm']
    top=shell_port-current['vertical_offset_from_PCB_top_to_USB_axis_mm']
    center=top+CH
    panel_bottom=shell_port-j2['opening_XxZ_mm'][1]/2
    nominal_lower=center-OPEN_Z/2
    lower_highest=center+CH_TOL-OPEN_Z_MIN/2
    lower_lowest=center-CH_TOL-OPEN_Z_MAX/2
    gap=(panel_bottom-lower_highest,panel_bottom-lower_lowest)
    result=dict(part=PART, drawing_revision='2286580001 B1 sheet 1',
                pcb_top_z_mm=top, fixed_opening_z_mm=shell_port,
                actual_center_z_mm=center, nominal_center_mismatch_mm=shell_port-center,
                lower_edge_panel_z_mm=panel_bottom, nominal_lower_edge_mouth_z_mm=nominal_lower,
                nominal_mouth_obscured_mm=max(0,panel_bottom-nominal_lower),
                mouth_obscured_interval_mm=[max(0,v) for v in gap],
                board_top_required_for_nominal_alignment_z_mm=shell_port-CH,
                passes_center_slice=(gap[1]<=0 and center+CH_TOL+OPEN_Z_MAX/2 <= shell_port+j2["opening_XxZ_mm"][1]/2), panel_tolerance_included=False,
                full_3d_fit_verified=False, electric_or_epr_qualification=False, install_approved=False)
    return {k:round(v,3) if isinstance(v,float) else [round(n,3) for n in v] if isinstance(v,list) else v for k,v in result.items()}

if __name__=='__main__':
    print(json.dumps(check(json.loads((Path(__file__).resolve().parents[1] / "reports" / 'rear-usbc-check.json').read_text())),indent=2))
