"""Bottom-bay check for 100 Wh design target; not a selected battery or protection board."""
import argparse,json
from pathlib import Path
import cadquery as cq
from copper_core import block,EPS
from full_contour import prism,export,WALL,Z
from rear_usbc import build

PACK_Z=(WALL+1,15)
BMS_XY=(-40,44,40,57)
BMS_Z=(WALL+1,12)
PACK_LIMIT_Y=41
TARGET_WH=100

def check(out):
    build(out)  # Rebuild current design rather than reusing a previous fixture variant.
    source=out/'pd6-with-386H-and-rear-usbc.step'
    base=cq.importers.importStep(str(source)).val().Solids()
    cavity=prism(WALL,WALL,Z)
    tray=prism(WALL+1,*PACK_Z)
    rear=block((-64,PACK_LIMIT_Y,64,64),PACK_Z[0]-.1,PACK_Z[-1]+.1)
    pack=tray.cut(rear,tol=1e-7)
    bms=block(BMS_XY,*BMS_Z)
    assert pack.isValid() and len(pack.Solids())==1
    for a in (pack,bms):
        assert a.cut(cavity,tol=1e-7).Volume()<EPS
        for b in base:assert a.intersect(b,tol=1e-7).Volume()<EPS
    assert pack.intersect(bms,tol=1e-7).Volume()<EPS
    mL=pack.Volume()/1000
    d=pack.BoundingBox()
    p=out/'pd6-with-100Wh-bay-allocation.step'
    model=export(cq.Compound.makeCompound([*base,pack,bms]),p)
    assert len(model.Solids())==len(base)+2
    report={
        'status':'CAD pack allocation only; no battery or BMS ratings verified',
        'energy_target_Wh':TARGET_WH,'pack_volume_mL':round(mL,2),
        'pack_required_external_Wh_L':round(TARGET_WH/(mL/1000),1),
        'bounding_dimensions_mm':[round(v,2) for v in (d.xlen,d.ylen,d.zlen)],
        'bms_reserved_xy_bounds_mm':BMS_XY,'bms_reserved_z_span_mm':BMS_Z,
        'bottom_from_shell_inner_mm':PACK_Z[0]-WALL,'top_from_main_PCB_mm':Z-PACK_Z[-1],
        'rear_wire_service_zone_start_y_mm':PACK_LIMIT_Y,
        'includes_cell_BOM':False,'measured_pack_fit':False,
        'step_readback_solids':len(model.Solids())}
    (out/'battery-bay-check.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--out',type=Path,required=True)
    print(json.dumps(check(a.parse_args().out),indent=2))
