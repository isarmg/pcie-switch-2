"""Build a standalone E1.S 1C mechanical reference PCB."""
import argparse
from pathlib import Path

import cadquery as cq
from full_contour import export

LENGTH, WIDTH, PCB = 111.49, 31.5, 1.57
TONGUE_WIDTH, AXIS_Y, TONGUE_LENGTH = 18.480, 11.23, 6
HOLES = [(12.95, 2.5), (107.19, 2.5), (8.95, 29), (106.19, 29)]
EPS = 1e-5


def reference_pcb():
    """SFF-TA-1006 r2.0 Fig.5-1, Table 5-1 and Fig.6-1. G is x=0, X is y=0."""
    lo = AXIS_Y - 8.015 - 1.225
    hi = lo + TONGUE_WIDTH
    a = .75
    perimeter = [(0,lo+a),(a,lo),(TONGUE_LENGTH,lo),(TONGUE_LENGTH,0),
                 (LENGTH,0),(LENGTH,WIDTH),(TONGUE_LENGTH,WIDTH),
                 (TONGUE_LENGTH,hi),(a,hi),(0,hi-a)]
    board=cq.Workplane('XY').polyline(perimeter).close().extrude(PCB/2,both=True).val()
    holes=[cq.Solid.makeCylinder(.95,PCB+1,cq.Vector(x,y,-PCB/2-.5)) for x,y in HOLES]
    board=board.cut(*holes,tol=1e-7)
    assert board.isValid() and len(board.Solids())==1
    assert all(board.intersect(h,tol=1e-7).Volume()<EPS for h in holes)
    return board.Solids()[0]

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    export(reference_pcb(), args.out / "e1s-5.9mm-reference-pcb.stp")
