"""Storage Mini dock with full-width fin stack; packaging/airflow study, not fab."""
import math,argparse,itertools,json,hashlib
from pathlib import Path
import cadquery as cq
V=cq.Vector
def box(x,y,z,X,Y,Z):return cq.Solid.makeBox(X-x,Y-y,Z-z,V(x,y,z))
def cyl(r,d,x,y,z,v=(0,0,1)):return cq.Solid.makeCylinder(r,d,V(x,y,z),V(*v))
def bounds(g):
 b=g.BoundingBox();return [b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]
def overlap(a,b):
 aa,bb=bounds(a),bounds(b)
 if any(min(aa[i+3],bb[i+3])-max(aa[i],bb[i])<1e-6 for i in range(3)):return 0
 return abs(a.intersect(b).Volume())
def model():
 # All service apertures through the single right wall. Bottom inputs are isolated.
 shell=box(0,0,15,200,200,97).cut(box(3,3,18,197,197,98))
 outlet=[(5,41,42),(41,72,36),(74,195,34)]
 face=[box(196,y,z,201,Y,95) for y,Y,z in outlet]
 floor_psu=box(9,74,14,131,104,19)
 floor_cold=box(105,107,14,190,186,19).fuse(box(135,75,14,190,107,19)).clean()
 pan_hole=box(5,108,14,101,183,19)
 ports=[box(196,8,21,201,36,39),box(196,43,26.2,201,53,30.8),
        cyl(3,5,196,58,30,(1,0,0)),cyl(3,5,196,66,30,(1,0,0))]
 shell=shell.cut(*face,floor_psu,floor_cold,pan_hole,*ports,tol=1e-7).clean()
 for ref in (box(0,0,18,3,200,97),box(0,0,18,200,3,97),box(0,197,18,200,200,97)):
  assert abs(shell.intersect(ref).Volume()-ref.Volume())<1e-5
 cold=box(36.5,36.5,97,163.5,163.5,100)
 top=box(0,0,97,200,200,100).cut(cold)
 feet=[cyl(8,15,x,y,0) for x,y in ((12,12),(12,192),(188,12),(188,188))]
 # PSU still edge-mounted; ports in subfloor service strip under front fin lane.
 psu=box(5,20,31.5,132,96.2,69.0)
 sep=box(134,72,18,136,106,97).fuse(box(3,104,18,134,106,97),box(136,72,18,197,74,97)).clean()
 # Transition below the fan's lower rim, rises to meet outlet's bottom.
 lower_walls={f'LOWER_STEP_SHROUD_{i+1}':box(174,y,z-2,197,Y,z) for i,(y,Y,z) in enumerate(outlet)}
 # Independent AC/LV barrier and interface volumes. No mains wiring shown.
 service_roof_a=box(174,5,18,175.5,41,40)
 service_roof_b=box(174,41,18,175.5,72,34)
 ac=box(178,8,21,197,36,39)
 pd=box(184,43,23.7,197,53,33.5)
 sw=[cyl(2.95,8,189,y,30,(1,0,0)) for y in (58,66)]
 # Local deep tray, original approved compressor/driver assignment not asserted.
 pan=box(5,108,3,101,183,6)
 well=[box(5,108,6,6,183,18),box(100,108,6,101,183,18),
       box(6,108,6,100,109,18),box(6,182,6,100,183,18)]
 p={
  'CASE':shell,'LIFT_OFF_FRAME':top,'TOP_SSD_CONTACT':cold,'LOP60048_FLAT_MAX_THICKNESS_ENVELOPE':psu,
  'PSU_DEFLECTOR_ROOF':box(3,20,71,134,96,73),
  'PSU_DUAL_PLENUM_FLOOR_SEPARATOR':box(3,20,29,134,97,31.5),
  'PSU_CROSSBOARD_PATH_LEFT':box(3,20,31.5,5,96.2,71),
  'PSU_CROSSBOARD_PATH_RIGHT':box(132,20,31.5,134,96.2,71),
  'PSU_AIR_INTAKE_BLOCKOFF_AT_FRONT':box(3,18,18,134,20,31.5),
  'AIR_CIRCUIT_FIREWALL_NOT_SAFETY_RATING':sep,**lower_walls,
  'SERVICE_ISOLATION_ENDWALL_A':service_roof_a,'SERVICE_ISOLATION_ENDWALL_B':service_roof_b,
  'C14_SHROUD_STEP_RETURN':box(175.5,40.6,36,197,41,40),
  'FULL_WIDTH_TOP_SHROUD':box(172,5,95,197,195,97).cut(sep).clean(),
  'SHROUD_LEFT_SEAL':box(174,5,42,197,7,95),
  'SHROUD_RIGHT_SEAL':box(174,194.4,34,197,195,95),'AC_C14_SERVICE_VOLUME':ac,'PD_SERVICE_VOLUME':pd,
  **{f'SWITCH_ENVELOPE_{i+1}':g for i,g in enumerate(sw)},
  'DEEP_LOCAL_PAN_NO_COMPRESSOR_APPROVAL':pan,
  **{f'DEEP_PAN_WALL_{i+1}':g for i,g in enumerate(well)},
  **{f'FOOT_{i+1}':g for i,g in enumerate(feet)}
 }
 for i,y in enumerate((7,75,135)):
  # Fan frames, central motor/blade swept volume intentionally not modeled.
  p[f'FAN_9GA_FRAME_{i+1}']=box(136,y,34,174,y+60,94).cut(cyl(27.5,38,136,y+30,64,(1,0,0))).clean()
 # Copper fin-channel witnesses: two lane packs with thermal tubes not passing
 # through the sealed separator. End turns, brazing and pressure circuit omitted.
 fin_pitch=2.45; fin_thick=.28; fins={}; tubes={}
 for lane,(lo,hi) in {'PSU':(7,71),'COND':(75,194)}.items():
  tube_coords=((181,54),(189,71),(181,85))
  for n in range(math.floor((hi-lo)/fin_pitch)+1):
   y=lo+n*fin_pitch
   z=34 if lane=='COND' else (42 if y<41 else 36)
   fin=box(175,y,z,194,y+fin_thick,95)
   for x,z in tube_coords:fin=fin.cut(cyl(2.45,fin_thick+2,x,y-1,z,(0,1,0)))
   fins[f'{lane}_COPPER_FIN_{n+1:02}']=fin
  for n,(x,z) in enumerate(tube_coords,1):
   h=hi-lo+.35
   tubes[f'{lane}_STRAIGHT_TUBE_VISUAL_{n}']=cyl(2.4,h,x,lo,z,(0,1,0)).cut(cyl(1.8,h,x,lo,z,(0,1,0)))
 # Witness only, no unverified controller mock-up. Main casting envelope reduced
 # width explicitly assumes an upright QX19-sized compressor; suction fitting
 # corrected upstream but not subtracted here to falsely prove compatibility.
 witness=cyl(28.35,79.7,66,143,8)
 p['QX19_BODY_ONLY_NOT_FULL_COMPRESSOR']=witness
 checks={}
 allparts=p|fins|tubes
 for (n,a),(m,b) in itertools.combinations(allparts.items(),2):
  v=overlap(a,b)
  if v>.001:checks[f'{n}/{m}']=round(v,5)
 return allparts,checks,(64,119,fin_pitch,fin_thick)
def colors(name):
 if 'COPPER_FIN' in name or 'TUBE_VISUAL' in name or 'CONTACT' in name:return (.74,.39,.18,1)
 if 'CIRCUIT' in name or 'TRANSITION' in name:return (.2,.5,.66,1)
 if 'LOP' in name:return (.19,.49,.32,1)
 if 'QX19' in name:return (.91,.55,.21,.7)
 if 'SERVICE' in name or 'SWITCH' in name:return (.42,.45,.53,1)
 if name=='CASE':return (.64,.69,.74,.65)
 return (.59,.63,.67,1)
def export(parts,path,title):
 asm=cq.Assembly(name=title)
 for k,g in parts.items():asm.add(g,name=k,color=cq.Color(*colors(k)))
 asm.export(str(path),exportType='STEP')
 solids=cq.importers.importStep(str(path)).solids().vals()
 assert all(s.isValid() for s in solids)
 return len(solids),bounds(cq.Compound.makeCompound(solids))
def side_svg(parts,ys,out):
 # Actual boolean slice of these B-Reps. Select section-facing faces, project
 # edge tessellation to an exact orthographic view; no freehand component boxes.
 rows=[]
 for y,title,view in ys:
  side=[]
  entries=parts if view=='cross' else {k:g.rotate((0,0,0),(0,0,1),-90).translate((0,200,0)) for k,g in parts.items()}
  for k,g in entries.items():
   b=bounds(g)
   if b[1]>y or b[4]<y:continue
   sec=g.intersect(box(-1,y,-1,201,y+.04,101))
   for f in sec.Faces():
    fb=bounds(f)
    if abs(fb[1]-y)>1e-5 or abs(fb[4]-y)>1e-5:continue
    wires=[]
    for w in f.Wires():
     pts=[]
     for e in w.Edges():
      vs=e.sample(12)[0]; pts.append([(float(v.x),float(v.z)) for v in vs])
     if not pts:continue
     path=pts.pop(0)
     while pts:
      def distance(p,q):return abs(p[0]-q[0])+abs(p[1]-q[1])
      j=min(range(len(pts)),key=lambda i:min(distance(path[-1],pts[i][0]),distance(path[-1],pts[i][-1])))
      a=pts.pop(j)
      if distance(path[-1],a[-1])<distance(path[-1],a[0]):a.reverse()
      path+=a
     wires.append('M '+' L '.join(f'{40+4*x:.2f} {466-3.6*z:.2f}' for x,z in path)+' Z')
    rgb=tuple(round(c*255) for c in colors(k)[:3])
    if wires:side.append(f'<path d="{" ".join(wires)}" fill="rgb{rgb}" fill-rule="evenodd" stroke="#384552" stroke-width=".65"/>')
  rows.append(f'<g transform="translate(0,{len(rows)*437})"><text x="40" y="92" font-size="20">{title}</text>{"".join(side)}<text x="44" y="500" font-size="14">桌面 Z0；红铜：散热翅片及管段；绿色：电源；蓝色：导风隔板；橙色：仅压缩机主壳尺寸参考</text></g>')
 svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="916" height="1390"><rect width="916" height="1390" fill="#f4f7fa"/><g font-family="Noto Sans CJK SC, sans-serif" fill="#1c2534"><text x="40" y="45" font-size="28">制冷底座全宽翅片 · CAD 实体剖面</text>{"".join(rows)}</g></svg>'
 out.write_text(svg,encoding='utf-8')
def run(out):
 out.mkdir(parents=True,exist_ok=True)
 p,checks,dims=model()
 target=out/'studio-dock-full-face-step-study.stp'
 assert not checks, checks
 n,b=export(p,target,'Studio Dock full-face air zones engineering study')
 assert all(abs(a-g)<1e-5 for a,g in zip(b,[0,0,0,200,200,100]))
 cut=box(-2,26,-2,202,202,102)
 cutparts={k:s.intersect(cut) for k,s in p.items() if bounds(s)[4]>26}
 sn,sb=export(cutparts,out/'studio-dock-full-face-section.stp','Removed near-side slab to show full-face cooling stack')
 side_svg(p,[(7+2.45*12+.14,'电源独立风道与前段翅片（Y=36.54）','cross'),(75+2.45*22+.14,'冷凝风道与后段翅片（Y=129.04）','cross'),(3.5,'右侧开孔分布（X=196.5，深色为实体）','right')],out/'studio-dock-full-face-section.svg')
 d={'dimensions_mm':b,'reopened_assembly_solids':n,'section_reopened_solids':sn,
    'solids_collision_mm3':checks,'discharge_Y_start_end_and_Z_floor_ceiling_mm':[[5,41,42,95],[41,72,36,95],[74,195,34,95]],
    'full_face_discharge_gross_total_mm2':11118,
    'full_side_aperture_fraction':11118/20000,
    'fan_count_cold_and_psu':[2,1],'fin_lane_widths_and_pitch_mm':dims,
    'intake_psu_cold_gross_mm2':[3660,8475],
    'warn':['packaging and airflow study only','no evaporator or verified QX19 pipe / drive fit','straight tube segments are nonpressure visual geometry','service chimney not validated for mains / USB PD protective separation'],
    'sha256':hashlib.sha256(target.read_bytes()).hexdigest()}
 (out/'studio-dock-full-face-audit.json').write_text(json.dumps(d,indent=2)+'\n')
 print(json.dumps(d,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);run(p.parse_args().out)
