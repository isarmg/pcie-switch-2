import pcbnew as p,json,sys
b=p.LoadBoard(sys.argv[1]); out={}
for t in b.GetTracks():
 n=t.GetNetname()
 if (n.startswith('/UPSTREAM/CPU_TX0_')):
  k=out.setdefault(n,{'via_count':0,'layers_mm':{}})
  if isinstance(t,p.PCB_VIA): k['via_count']+=1
  else:
   l=b.GetLayerName(t.GetLayer())
   k['layers_mm'][l]=k['layers_mm'].get(l,0)+p.ToMM(t.GetLength())
for fp in b.GetFootprints():
 if fp.GetReference() in ['C9001','C9002']: out[fp.GetReference()]=fp.GetValue()
print(json.dumps(out,indent=2))
