"""QX1903VDL vertical: primary drawing dimensions and conditional 100 mm fit.
The STEP is a dimensional study. Compressor cylinders are original proxies,
not complete OEM geometry. Drive omitted; its physical outline is unknown.
"""
from pathlib import Path
import argparse, hashlib, json
import cadquery as cq
from dock_envelope_gate import box,cyl,make_chassis
from dock_h28_repack import bbox,common

def build(out):
 out.mkdir(parents=True,exist_ok=True)
 case,lid,plate,feet=make_chassis()
 plate=plate.fuse(box(42.5,42.5,94,157.5,157.5,97),tol=1e-7).clean()
 # Drawing installation datum assumed Z8 for this layout only. Actual
 # isolators and bare terminal stack are not qualified.
 X,Y,Z=80,129,8
 main=cyl(56.7/2,78.7+1,(X,Y,Z),(0,0,1))
 # Full-height Ø30 cylinder deliberately bounds the drawing silhouette;
 # actual upper pipe is narrower. It extends to Z97.7 outside the cold plate.
 acc=cyl(15,89.7,(X-58.5,Y,Z),(0,0,1))
 pan=box(4,80,3,112,178,6)
 walls=[box(4,80,6,5,178,18),box(111,80,6,112,178,18),
        box(5,80,6,111,81,18),box(5,177,6,111,178,18)]
 # Restore any intersecting piece of original cold cut using a second bottom
 # aperture x113..153 under the core; preserves 5,280 mm² gross after deep well.
 case=case.fuse(box(87,69,15,153,190,18),tol=1e-7).cut(
   box(4,80,14,112,178,18.5),box(113,62,14,153,194,19)).clean()
 # Gross 40x132 = 5280mm²; include a sealed right transition; not CFD.
 fixed={'外壳':case,'可拆顶框':lid,'主机接触冷板':plate,'下沉托盘':pan,
        **{f'托盘侧墙{n}':w for n,w in enumerate(walls)},
        'LOP600-48 厂家尺寸':box(7,5,18.5,134,38.5,94.7),
        '电源风扇':box(137,4,34,175,64,94),
        '分支隔板':box(4,65,18,196,66,94),
        '电源入口预留':box(178,3.5,19,197,37,49),
        'USB-C按钮预留':box(178,42,23,197,62,49),
        '冷凝风扇A':box(159,68,32,197,128,92),
        '冷凝风扇B':box(159,134,32,197,194,92),
        '冷凝器尺寸预留':box(137,68,32,158,194,92)}
 # Factory drawing is not an OEM solid; tube and feet omitted from placed geometry
 # and quantified separately. Unverified capture plane and mount shadow.
 proxies={'QX19主壳包络':main,'吸气侧保守投影示意':acc}
 parts=fixed|proxies
 conflict={}
 names=list(parts)
 for i,a in enumerate(names):
  for b in names[i+1:]:
   vol=common(parts[a],parts[b])
   if vol>0.001: conflict[f'{a} / {b}']=round(vol,5)
 valid_three_faces=[box(0,0,19,3,200,97),box(0,0,19,200,3,97),box(0,197,19,200,200,97)]
 assert all(abs(case.intersect(t).Volume()-t.Volume())<1e-5 for t in valid_three_faces)
 # Test service *direction*, after detaching lid and contact plate. Not claiming
 # attached pipes allow this removal. Extract only projected proxy.
 obstacles={k:v for k,v in fixed.items() if k not in ('可拆顶框','主机接触冷板')}
 service={}
 for a,geom in proxies.items():
  g=bbox(geom)
  sweep=box(g[0],g[1],g[2],g[3],g[4],150)
  for b,v in obstacles.items():
   vol=common(sweep,v)
   if vol>0.001:service[f'{a}/{b}']=round(vol,5)
 doc=cq.Assembly(name='QX19 original geometry witness - drives and terminal keepout pending')
 # STEP AP214 clients reliably preserve ASCII part labels.
 tags=['CASE','LIFT_OFF_TOP_FRAME','COLD_CONTACT_PLATE','LOWER_WELL','WELL_WALL_1',
       'WELL_WALL_2','WELL_WALL_3','WELL_WALL_4','LOP60048_OEM_ENVELOPE',
       'PSU_FAN','AIR_CIRCUIT_DIVIDER','C14_AREA','USBC_SWITCH_AREA','COND_FAN_A',
       'COND_FAN_B','COND_COIL_GEOMETRY_RESERVE','QX19_MOTOR_DRAWING_ENVELOPE',
       'QX19_SUCTION_DRAWING_ENVELOPE']
 assert len(tags)==len(parts)
 for (key,s),name in zip(parts.items(),tags):
  c=cq.Color(.74,.78,.82,.45) if key in ('外壳','可拆顶框') else cq.Color(.52,.56,.62)
  if key in proxies: c=cq.Color(.85,.54,.21)
  if key=='主机接触冷板': c=cq.Color(.74,.43,.21)
  if key=='LOP600-48 厂家尺寸': c=cq.Color(.18,.53,.30)
  doc.add(s,name=name,color=c)
 doc.add(cq.Compound.makeCompound(feet),name='15MM_FEET',color=cq.Color(.2,.21,.22))
 path=out/'studio-dock-qx19-100-fit-gate.stp'
 doc.export(str(path),exportType='STEP')
 imported=cq.importers.importStep(str(path)).solids().vals()
 assert len(imported)==len(parts)+4 and all(s.isValid() for s in imported)
 bb=bbox(cq.Compound.makeCompound(imported))
 known={'status':'尺寸参考件，非装配合格。驱动未建模；未量化部位未判通过。','outer_mm':(200,200,100),
   'partition_static_overlap_mm3':conflict,'lift_projection_conflict_mm3':service,'reopened_valid_solids':len(imported),
   'reopened_bbox':bb,'only_right_vertical_face_has_penetrations':True,
   'layout_main_proxy_mm':bbox(main),'layout_suction_proxy_mm':bbox(acc),
   'remaining_head_clearance_below_top_frame_at_suction_datum':round(97-(Z+89.7),3),
   'cold_air_opening_gross_mm2':5280,
   'cold_air_assumed_grille_65percent_60cfm_velocity_only_m_s':round(60*.00047194745/(5280*1e-6*.65),3),
   'drive':'DC3010 compatibility published; size not documented, not placed.',
   'drawing_reference':'QX19 body upper datum: 78.7±1 mm; suction shoulder ends at 22.7+67 mm from foot reference; physical crest above that dimension and exact isolation/terminal height not stated.',
   'thermal_reference':'OEM R134a table, cond 54.4°C evap 1.67°C ambient 35°C, 4500 rpm 233 W cooling/119 W power; 4000 rpm 207 W/114 W. Not rated at 40°C ambient or a whole-system result.',
   'unknowns':['mounted isolator and tube cap height','actual connector/terminal bend envelopes','thermal bypass and installed fan curve','mains segregation design','cold contact condensation control','controller size and access'],
   'step_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
 (out/'studio-dock-qx19-100-fit-gate.json').write_text(json.dumps(known,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(known,ensure_ascii=False,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);build(p.parse_args().out)
