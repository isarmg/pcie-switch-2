"""Build and place an E1.S 1C mechanical reference PCB, not a vendor SSD design."""
import argparse
from pathlib import Path

import cadquery as cq
from full_contour import HEIGHT, export
from ssd_cover import write_assembly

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


def place_ssd(board, old):
    b=old.BoundingBox()
    side=1 if abs(b.xmax-53.88)<1e-4 else -1
    # Positive x on reference PCB runs from the mating edge towards the far end.
    anchor=b.xmax if side==1 else b.xmin
    y=(b.ymin+b.ymax)/2
    q=board.translate((0,-WIDTH/2,0))
    if side==1:
        q=q.rotate((0,0,0),(0,0,1),180)
    placed=q.translate((anchor,y,(b.zmin+b.zmax)/2))
    assert placed.cut(old,tol=1e-7).Volume()<EPS
    return placed


def run(source,out):
    source_solids=cq.importers.importStep(str(source)).val().Solids()
    assert len(source_solids)==52
    out.mkdir(parents=True,exist_ok=True)
    disk=reference_pcb()
    export(disk,out/'e1s-5.9mm-reference-pcb.stp')
    result=[]
    names=[]
    for index,old in enumerate(source_solids):
        b=old.BoundingBox()
        if abs(b.xlen-111.64)<1e-4 and abs(b.ylen-31.7)<1e-4 and abs(b.zlen-6)<1e-4:
            result.append(place_ssd(disk,old))
            names.append((index,'E1.S upper' if b.zmin>40 else 'E1.S lower',round(b.ymin+15.85,2)))
        else:
            result.append(old)
    assert len(names)==6
    socket_overlap=[]
    for index,name,y in names:
        part=result[index]
        for n,s in enumerate(result):
            if n==index: continue
            a,b=part.BoundingBox(),s.BoundingBox()
            if any(min(getattr(a,d+'max'),getattr(b,d+'max'))-max(getattr(a,d+'min'),getattr(b,d+'min'))<EPS for d in 'xyz'): continue
            overlap=part.intersect(s,tol=1e-7).Volume()
            if overlap>EPS:
                # Original filled receptacle envelope intentionally has no opening.
                # Accept only the corresponding plug end, never another solid.
                assert n==index+6 and all(abs(m-d)<EPS for m,d in
                    zip((b.xlen,b.ylen,b.zlen),(9.35,24.18,6.22))), (index,n,overlap)
                assert abs(overlap-105.1252375)<.001, (index,n,overlap)
                socket_overlap.append(overlap)
    assert len(socket_overlap)==6
    labels={i:f'{n} PCB {y:+.1f}' for i,n,y in names}
    labels.update({i+6:f'{n} socket envelope {y:+.1f}' for i,n,y in names})
    labels.update({2:'Mainboard mechanical PCB',3:'Mainboard copper backing',4:'CPU SSD vapor chamber',5:'Inter-SSD vapor chamber'})
    write_assembly(result,out/'storage-mini-upright.stp',labels)
    flipped=[s.rotate((0,0,0),(0,1,0),180).translate((0,0,HEIGHT)) for s in result]
    write_assembly(flipped,out/'storage-mini-ssd-down.stp',labels)
    print('Verified:',names)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    run(a.source,a.out)
