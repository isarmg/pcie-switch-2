"""Give STEP files a stable, labeled, layered assembly tree."""
import argparse
from pathlib import Path
import cadquery as cq
from battery_host_check import read

def export_groups(src, dst):
    solids=read(src)
    assert len(solids)==50
    main=cq.Assembly(name='Storage Mini')
    groups=[
        ('Housing', [('Shell',0),('Inset SSD cover',1)]),
        ('Mainboard envelope', [('Mechanical PCB',2),('Backside copper',3)]),
        ('Thermal stack', [('CPU vapor chamber',4),('Middle chamber + two integral inter-plate copper blocks',5),
                            ('Upper heat collector A',6),('Upper heat collector B',7)]),
        ('SSD reference drives (Gen4 geometry)', [(f'{tier} drive {row}',i) for i,(tier,row) in
                   enumerate([(tier,row) for tier in ('Upper','Lower') for row in (1,2,3)],8)]),
        ('Unselected socket envelopes', [(f'{tier} receptacle envelope {row}',i) for i,(tier,row) in
                   enumerate([(tier,row) for tier in ('Upper','Lower') for row in (1,2,3)],14)]),
        ('Battery assembly', [('Lower continuous cell cradle',20),('Upper continuous cell cradle',21)] +
                           [(f'Cell B{n}',i) for i,n in enumerate((1,2,3,4,5,8,6,7),22)] +
                           [(f'Protection card {n}',i) for i,n in enumerate(range(1,5),30)] +
                           [(f'Protection card component envelope {n}',i) for i,n in enumerate(range(1,9),34)]),
        ('Mainboard component envelopes',[(n,i) for i,n in enumerate(
                    ('386H CPU','RAM 1','RAM 2','RAM 3','RAM 4','PD controller','Port protection','Battery charger'),42)]),
    ]
    assert [i for _, items in groups for _,i in items]==list(range(50))
    for group,items in groups:
        sub=cq.Assembly(name=group)
        for name,i in items: sub.add(solids[i],name=name)
        main.add(sub,name=group)
    main.export(str(dst),exportType='STEP')
    again=read(dst)
    assert len(again)==50
    for a,b in zip(solids,again):
        assert abs(a.Volume()-b.Volume())<.01
        q,r=a.BoundingBox(),b.BoundingBox()
        for k in ('xmin','xmax','ymin','ymax','zmin','zmax'):
            assert abs(getattr(q,k)-getattr(r,k))<1e-4
    text=dst.read_text()
    assert all(f"'{g}'" in text for g,_ in groups)
    print(dst.name,len(groups),len(again))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source_dir',type=Path)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    for name in ('storage-mini-upright.stp','storage-mini-ssd-down.stp'):
        export_groups(args.source_dir/name,args.out/name)
