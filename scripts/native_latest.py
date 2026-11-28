"""Read-only KiCad validation and current engineering tables for the two designs."""
from pathlib import Path
from collections import defaultdict
import argparse,csv,hashlib,json,os,re
import pcbnew as p

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def dump(path,value):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def inspect(project,tables=False):
 project=Path(project);pcb=project.with_suffix('.kicad_pcb');before=digest(pcb);board=p.LoadBoard(str(pcb));footprints=list(board.GetFootprints());missing=[];external=[];modelcount=0
 for f in footprints:
  for model in f.Models():
   value=model.m_Filename.replace('${KIPRJMOD}',str(project.parent));value=os.path.expandvars(value);path=Path(value)
   if not path.is_absolute():path=project.parent/path
   if not path.is_file():missing.append({'ref':f.GetReference(),'model':model.m_Filename})
   elif not path.resolve().is_relative_to(project.parent.resolve()):external.append({'ref':f.GetReference(),'model':str(path)})
   modelcount+=1
 assert not missing,missing;assert not external,external
 sheets=[]
 for sch in project.parent.glob('*.kicad_sch'):
  for name in re.findall(r'\(property\s+"Sheetfile"\s+"([^\"]+)"',sch.read_text(encoding='utf-8')):
   assert (sch.parent/name).is_file(),('missing schematic sheet',sch.name,name);sheets.append(name)
 edges=[q for g in board.GetDrawings() if g.GetLayer()==p.Edge_Cuts for q in [g.GetStart(),g.GetEnd()]]
 dims=[round(p.ToMM(max(getattr(q,a) for q in edges)-min(getattr(q,a) for q in edges)),4) for a in ['x','y']]
 pads={q.m_Uuid.AsString():q for f in footprints for q in f.Pads() if q.GetNumber()};conn=board.GetConnectivity();visited=set();groups=defaultdict(list)
 for uid,pad in pads.items():
  nn=pad.GetNetname()
  if not nn or nn.startswith('unconnected-') or uid in visited:continue
  ids={q.m_Uuid.AsString() for q in conn.GetConnectedItems(pad) if isinstance(q,p.PAD) and q.GetNetname()==nn};ids.add(uid);visited.update(ids)
  groups[nn].append(sorted({pads[x].GetParentFootprint().GetReference()+'.'+pads[x].GetNumber() for x in ids if x in pads}))
 result=dict(kicad_version=p.Version(),pcb_sha256=before,project_sha256=digest(project),size_mm=dims,copper_layers=board.GetCopperLayerCount(),footprints=len(footprints),assigned_models=modelcount,missing_models=missing,external_models=external,schematic_sheets=len(list(project.parent.glob('*.kicad_sch'))),numbered_pad_shapes=len(pads),non_NC_nets=len(groups),disconnected_non_NC_nets=sum(len(g)>1 for g in groups.values()),nets=[dict(net=n,connected_components=len(g),groups=g) for n,g in sorted(groups.items())],production_ready=False)
 if project.stem=='Main_12E1S':
  fs={f.GetReference():f for f in footprints};positions={r:[p.ToMM(fs[r].GetPosition().x),p.ToMM(fs[r].GetPosition().y)] for r in ['J401','J402']};assert positions=={'J401':[84,22.5],'J402':[72,22.5]},positions;assert dims==[96,45];result['USB_positions_native_mm']=positions;result['USB_distances_CPU_switch_face_mm']={'power_from_left':12,'thunderbolt_from_left':24,'from_top':22.5}
 else:assert dims==[120,45],dims
 if tables:
  with (project.parent/'BOM.csv').open('w',encoding='utf-8-sig',newline='') as out:
   wr=csv.writer(out);wr.writerow(['Ref','Value','Footprint','Side','X_mm','Y_mm','Rotation_deg','DNP'])
   for f in sorted(footprints,key=lambda f:f.GetReference()):wr.writerow([f.GetReference(),f.GetValue(),str(f.GetFPID().GetLibItemName()),'B' if f.GetLayer()==p.B_Cu else 'F',p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y),f.GetOrientationDegrees(),f.IsDNP()])
  with (project.parent/'PIN_MAP.csv').open('w',encoding='utf-8-sig',newline='') as out:
   wr=csv.writer(out);wr.writerow(['Ref','Pin','Net','X_mm','Y_mm','PhysicalPadUUID'])
   for f in sorted(footprints,key=lambda f:f.GetReference()):
    for pad in f.Pads():
     if pad.GetNumber():wr.writerow([f.GetReference(),pad.GetNumber(),pad.GetNetname(),p.ToMM(pad.GetPosition().x),p.ToMM(pad.GetPosition().y),pad.m_Uuid.AsString()])
 assert digest(pcb)==before,'Inspection modified PCB';return result

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);parser.add_argument('--design',choices=['e1s','m2','all'],default='all');parser.add_argument('--tables',action='store_true');args=parser.parse_args();index=json.loads((args.root/'CURRENT_DESIGNS.json').read_text(encoding='utf-8'))
 for name,key in [('e1s','primary_E1S_design'),('m2','latest_all_M2_design')]:
  if args.design not in ['all',name]:continue
  project=args.root/index[key];report=inspect(project,args.tables);dump(project.parent.parent/'Reports/CURRENT_STATUS.json',report);print(json.dumps({k:v for k,v in report.items() if k not in ['nets']},ensure_ascii=False),flush=True)
