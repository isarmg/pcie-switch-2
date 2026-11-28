"""Export the two saved CAD projects, without replaying historical generators."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,subprocess,tempfile,zipfile

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
 root=Path(__file__).resolve().parents[1];parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--design',choices=['e1s','m2','all'],default='all');parser.add_argument('--check',action='store_true',help='Read-only CAD/dependency audit; no STEP/render export');parser.add_argument('--kicad-bin',type=Path,default=Path(r'C:\Program Files\KiCad\10.0\bin'));args=parser.parse_args();cli=args.kicad_bin/'kicad-cli.exe';python=args.kicad_bin/'python.exe';assert cli.is_file() and python.is_file(),'Set --kicad-bin to the installed KiCad bin directory'
 index=json.loads((root/'CURRENT_DESIGNS.json').read_text(encoding='utf-8'));subprocess.run([str(python),'-X','utf8',str(root/'scripts/native_latest.py'),'--root',str(root),'--design',args.design,'--tables'],check=True)
 if args.check:return
 version=subprocess.check_output([str(cli),'version'],text=True).strip();preset=None;prefs=Path(os.environ.get('APPDATA',''))/'kicad/10.0/3d_viewer.json'
 if prefs.is_file():
  for q in json.loads(prefs.read_text(encoding='utf-8')).get('layer_presets',[]):
   if all(n in q.get('layers',[]) for n in ['th_models','smd_models','virtual_models']):preset=q['name'];break
 scratch=root/'build';scratch.mkdir(exist_ok=True)
 try:
  for name,key in [('e1s','primary_E1S_design'),('m2','latest_all_M2_design')]:
   if args.design not in ['all',name]:continue
   project=root/index[key];pcb=project.with_suffix('.kicad_pcb');before=digest(pcb);reports=project.parent.parent/'Reports';reports.mkdir(exist_ok=True)
   with tempfile.TemporaryDirectory(prefix=name+'-',dir=scratch) as folder:
    temp=Path(folder);step=temp/'board.step';preview=temp/'bottom.png';commands=[]
    for argv in [[str(cli),'pcb','export','step','--force','-o',str(step),str(pcb)],[str(cli),'pcb','render','--side','bottom','--width','1600','--height','1000','--quality','basic','--background','opaque','--zoom','1.4']+(['--preset',preset] if preset else [])+['-o',str(preview),str(pcb)]]:
     result=subprocess.run(argv,capture_output=True,timeout=300);assert result.returncode==0,result.stderr.decode('utf-8',errors='replace');commands.append(argv)
    assert digest(pcb)==before;assert 'MANIFOLD_SOLID_BREP' in step.read_text(encoding='utf-8');shutil.copy2(step,project.with_suffix('.step'));shutil.copy2(preview,project.parent/'bottom.png')
    report=dict(kicad_version=version,pcb_sha256=before,step_sha256=digest(project.with_suffix('.step')),commands=commands,electrical_qualification=False);(reports/'EXPORT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
   archive=root/'outputs'/(name.upper()+'_latest.zip')
   with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
    for path in project.parent.parent.rglob('*'):
     rel=path.relative_to(project.parent.parent)
     if path.is_file() and 'references' not in rel.parts and path.suffix not in ['.lck','.kicad_prl','.zip']:z.write(path,name.upper()+'/'+rel.as_posix())
   with zipfile.ZipFile(archive) as z:assert z.testzip() is None
   print(str(archive),flush=True)
 finally:
  if scratch.exists() and not any(scratch.iterdir()):scratch.rmdir()

if __name__=='__main__':main()
