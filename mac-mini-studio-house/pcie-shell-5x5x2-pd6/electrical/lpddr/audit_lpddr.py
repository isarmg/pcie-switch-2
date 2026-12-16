"""Source-based LPDDR5X interface candidate; deliberately not a routable netlist."""
import argparse, collections, csv, hashlib, json, re
from pathlib import Path
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent
KNOWN = '461311678ac5f2918a6501f59553daffef589a5457be95fb4c8c18f298d35c35'

def req(condition, detail):
    if not condition:
        raise ValueError(detail)

def intel(xlsx):
    req(hashlib.sha256(xlsx.read_bytes()).hexdigest() == KNOWN, 'Unverified Intel ballout revision')
    w = load_workbook(xlsx, read_only=True, data_only=True)
    data = list(w['Pinlist'].values)
    w.close()
    channels = [{} for _ in range(8)]
    other = {}
    for b, raw, io, iface, *_ in data:
        if iface != 'DDR Interface':
            continue
        fields = raw.split('/')
        if len(fields) == 1:
            other[raw] = b
            continue
        f = fields[1]
        m = re.fullmatch(r'DDR([0-7])_(.+)', f)
        req(m is not None, f)
        ch, key = int(m[1]), m[2]
        req(key not in channels[ch], 'Intel duplicate: ' + f)
        channels[ch][key] = (b, raw, io)
    req([len(c) for c in channels] == [33]*8, 'Unexpected per-channel Intel ball count')
    req(other == {'DDR_RCOMP': 'AB44', 'DRAM_RESET#': 'G59'}, 'Unexpected global DDR balls')
    req(len(set([v[0] for c in channels for v in c.values()] + list(other.values()))) == 266, 'Duplicate Intel balls')
    return channels, other

def micron(path):
    assignments = {}
    expected = 'A B C D E F G H J K L M N P R T U V W Y AA'.split()
    lines = [s.split() for s in path.read_text().splitlines() if s.strip()]
    req([l[0] for l in lines] == expected and all(len(l)==16 for l in lines), 'Micron grid shape/ordering')
    for row, *values in lines:
        assignments.update({row+str(i): name for i,name in enumerate(values,1)})
    for ball,name in [('H1','RESET_N'),('H15','ZQ_A'),('D1','DQ0_A'),('V15','DQ0_B'),('A4','DMI_0_A'),('AA12','DMI_0_B')]:
        req(assignments[ball] == name, f'Micron source/polarity anchor {ball}')
    return assignments

def key_for(signal):
    if m := re.fullmatch(r'DQ(\d+)', signal):
        return f'DQ[{int(m[1])//8}][{int(m[1])%8}]'
    if m := re.fullmatch(r'RDQS([01])_([tc])', signal):
        return f'DQS{"P" if m[2]=="t" else "N"}[{m[1]}]'
    if m := re.fullmatch(r'(CA|CS)(\d)', signal):
        return f'{m[1]}[{m[2]}]'
    return {'CK_t':'CLK_P','CK_c':'CLK_N'}.get(signal)

def match(channels, common, balls):
    result = []
    taken = set()
    for dev in range(4):
        ref = f'U_MEM{dev+1}'
        for ball, signal in balls.items():
            logical, cpu_ball, aliases = '', '', ''
            if signal in ('NC', 'RFU'):
                status = 'NO_CONNECT'
            elif signal in ('VSS','VDD1','VDD2H','VDD2L','VDDQ'):
                logical, status = signal, 'DRAM_RAIL_CLASS_ONLY'
            elif signal == 'ZQ_A':
                logical, status = f'{ref}_ZQ_A_TO_VDDQ_240R_1PCT', 'SOURCE_PASSIVE'
            elif signal == 'RESET_N':
                cpu_ball, logical, status = common['DRAM_RESET#'], 'DRAM_RESET#', 'RESET_LEVEL_SEQUENCE_OPEN'
            else:
                local, letter = signal.rsplit('_',1)
                ch = 2*dev + {'A':0,'B':1}[letter]
                key = key_for(local)
                if key:
                    cpu_ball, aliases, _ = channels[ch][key]
                    logical, status = f'DDR{ch}_{key}', 'CANDIDATE_NO_SWIZZLE_ASCENDING_MRC_OPEN'
                    req(cpu_ball not in taken, 'Duplicate mapped CPU endpoint ' + cpu_ball)
                    taken.add(cpu_ball)
                elif local.startswith('WCK'):
                    _, polarity = local.split('_')
                    k = 'WCK_P' if polarity == 't' else 'WCK_N'
                    _, aliases, _ = channels[ch][k]
                    logical, status = f'DDR{ch}_{k}', 'BLOCKED_WCK_FANOUT_NO_ENDPOINT'
                elif local.startswith('DMI_'):
                    status = 'BLOCKED_NO_PUBLIC_HOST_DMI_MAP'
                else:
                    raise ValueError(f'Unexpected Micron signal {signal}')
            result.append((ref,ball,signal,logical,cpu_ball,aliases,status))
    req(len(result)==1260 and len(taken)==248, 'Unexpected endpoint coverage')
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('intel_xlsx',type=Path)
    p.add_argument('--micron',type=Path,default=ROOT/'mic_y52p_ball_grid.txt')
    p.add_argument('--out',type=Path,required=True)
    a = p.parse_args()
    channels, common = intel(a.intel_xlsx)
    rows = match(channels, common, micron(a.micron))
    a.out.mkdir(parents=True,exist_ok=True)
    with (a.out/'lpddr-candidates.csv').open('w',newline='') as f:
        w = csv.writer(f)
        w.writerow(('device','ball','micron_signal','logical_intent','cpu_ball_not_release','intel_ball_aliases','status'))
        w.writerows(rows)
    result = {'manufacturable':False,'devices':4,'bits':128,'capacity_gib':64,'ranks_per_channel':2,
              'open':['WCK fanout rules','DMI/MRC mode','placement/channel swizzle firmware registration',
              'reset logic levels and sequence','8400 SI/PI validation using authorized PDG/IBIS'],
              'coverage':dict(collections.Counter(row[-1] for row in rows))}
    (a.out/'lpddr-audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)

if __name__ == '__main__':
    main()
