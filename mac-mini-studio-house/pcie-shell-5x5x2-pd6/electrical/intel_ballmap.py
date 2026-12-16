"""FCBGA2049 source checker and schematic symbols. No physical land geometry."""
import argparse,collections,csv,hashlib,json,re
from pathlib import Path
from openpyxl import load_workbook
from edsff_contract import SLOTS,contacts

BALL_SHA='461311678ac5f2918a6501f59553daffef589a5457be95fb4c8c18f298d35c35'
PDF='https://cdrdv2-public.intel.com/842704/842704-002.pdf'
VALID=re.compile(r'[A-Z]{1,3}[1-9][0-9]?')
LANE=re.compile(r'^PCIE_(\d+)_(TX|RX)(P|N)(?:/.*)?$')
START={'G4-A':1,'G4-B':5,'G4-C':9,'G4-D':13,'G4-E':17,'G5-0':21}

def source(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==BALL_SHA, 'Unexpected Intel workbook; validate revision separately'
    wb=load_workbook(path,read_only=True,data_only=True)
    rows=list(wb['Ballmap'].values)
    columns={i:c for i,c in enumerate(rows[0]) if isinstance(c,int)}
    grid={f'{r[0]}{c}':r[i] for r in rows[1:] if re.fullmatch(r'[A-Z]{1,3}',str(r[0]))
          for i,c in columns.items() if r[i] is not None}
    pins={};unnamed=[]
    for i,r in enumerate(wb['Pinlist'].values,1):
        label,signal,kind,iface,x,y,*_=r
        if not isinstance(x,(float,int)) or not isinstance(y,(float,int)):
            continue
        if VALID.fullmatch(str(label)):
            assert label not in pins,(i,label)
            pins[label]=(signal,kind,iface,x,y)
        else:
            unnamed.append((i,(signal,kind,iface,x,y)))
    assert len(pins)==2046 and len(unnamed)==3
    # Header text occupies three ID cells in this exact workbook. Resolve the
    # oscillator from its unique signal on Ballmap, and A-row grounds using
    # the independent populated grid plus descending column/X order.
    matches=[k for k,v in grid.items() if v=='XTAL_IN' and k not in pins]
    assert matches==['DY18']
    a_known=sorted((int(k[1:]),t[3]) for k,t in pins.items()
         if re.fullmatch(r'A\d+',k) and t[4]==-24440)
    missing=sorted((int(k[1:]),k) for k,v in grid.items()
         if re.fullmatch(r'A\d+',k) and k not in pins and v=='VSS')
    assert missing==[(3,'A3'),(8,'A8')]
    a_rows=sorted((x,i,r) for i,r in unnamed for x in [r[3]] if r[0]=='VSS' and r[4]==-24440)[::-1]
    fixed={}
    for (n,k),(x,i,r) in zip(missing,a_rows,strict=True):
        assert all((j<n)==(X>x) for j,X in a_known)
        pins[k]=r;fixed[str(i)]=k
    oscillator=[(i,r) for i,r in unnamed if r[0]=='XTAL_IN'];assert len(oscillator)==1
    i,r=oscillator[0];pins[matches[0]]=r;fixed[str(i)]=matches[0]
    assert len(pins)==2049 and len({(p[3],p[4]) for p in pins.values()})==2049
    pci={}
    for loc,(n,kind,iface,x,y) in pins.items():
        m=LANE.fullmatch(n)
        if m:
            ln,d,pol=m.groups()
            assert kind=={'TX':'O','RX':'I'}[d]
            k=int(ln),d,pol
            assert k not in pci,k
            pci[k]=(loc,n,iface)
    assert set(pci)=={(i,d,p) for i in range(1,29) for d in ('TX','RX') for p in ('P','N')}
    return pins,pci,fixed

def mk_symbol(out,pins):
    q=lambda x:json.dumps(str(x),ensure_ascii=False)
    src=['(kicad_symbol_lib (version 20231120) (generator kicad_symbol_editor)',
         '(symbol "CORE_ULTRA_7_265H_FCBGA2049_REFERENCE" (pin_names (offset 0.85)) (exclude_from_sim yes) (in_bom no) (on_board no)',
         '(property "Reference" "U" (at 0 0 0) (effects (font (size 1.27 1.27))))',
         '(property "Value" "265H_FCBGA2049_REFERENCE" (at 0 0 0) (effects (font (size 1.27 1.27))))']
    groups=collections.defaultdict(list)
    for loc,data in sorted(pins.items()): groups[str(data[2])].append((loc,data[0]))
    groups2=[(g,vals[i:i+60]) for g,vals in sorted(groups.items()) for i in range(0,len(vals),60)]
    for i,(g,group) in enumerate(groups2,1):
        v=2.54*(len(group)+1)/2
        src.extend([f'(symbol "CORE_ULTRA_7_265H_FCBGA2049_REFERENCE_{i}_1"',
          f'(rectangle (start -25.4 {v:.2f}) (end 25.4 {-v:.2f}) (stroke (width 0.254) (type default)) (fill (type background)))',
          f'(text {q(g)} (at 0 {v-1.27:.2f} 0) (effects (font (size 0.9 0.9))))'])
        for j,(loc,n) in enumerate(group,1):
            # Reference symbol intentionally passive: hardware pin-state/mux rules not inferred.
            src.append(f'(pin passive line (at -27.94 {v-j*2.54:.2f} 0) (length 2.54) '
                       f'(name {q(n)} (effects (font (size 1 1)))) (number {q(loc)} (effects (font (size 1 1)))))')
        src.append(')')
    (out/'PD6-265H-BALLMAP-REFERENCE.kicad_sym').write_text('\n'.join(src+['))','']))
    return len(groups2)

def make(xlsx,out):
    out.mkdir(parents=True,exist_ok=True)
    pins,pci,fixed=source(xlsx)
    num_units=mk_symbol(out,pins)
    used=[]
    pin_map=contacts()
    with (out/'PD6-265H-24lanes-net-intent.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(('slot','drive_group','root_candidate','max_generation_candidate','logical_lane','host_pair_signal','cpu_ball','cpu_ball_signal','cpu_pin_mux_group','drive_contact','board_side_harness_contact','status'))
        for ref,pos,root,gen in SLOTS:
            for loc,(n,_) in pin_map.items():
                m=re.fullmatch(r'HOST_(TX|RX)([0-3])_([PN])',n)
                if not m:continue
                d,ln,pol=m.groups()
                loccpu,name,iface=pci[START[root]+int(ln),d,pol]
                used.append(loccpu)
                w.writerow((ref,pos,root,gen,ln,n,loccpu,name,iface,loc,'','unrouted; firmware and harness pending'))
    assert len(used)==len(set(used))==96
    result={'official_reference':PDF,'ballout_workbook_sha256':BALL_SHA,'unique_named_balls':len(pins),
            'ballout_cells_cross_checked_with_Ballmap':fixed,'available_cpu_pcie_ball_positions':len(pci),
            'mapped_candidate_drive_pcie_ball_positions':len(used),'cpu_kicad_symbol_units':num_units,
            'host_harness_contacts_assigned':0,'routed_signals':0,'ready_for_fabrication':False}
    (out/'intel-pin-audit.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('xlsx',type=Path);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();make(a.xlsx,a.out)
