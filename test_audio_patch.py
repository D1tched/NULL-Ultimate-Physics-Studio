"""Run inside installed studio; no render of video frames. Pair routing and simulated audio tests."""
from pathlib import Path
import json,wave,tempfile,math,sys
from collections import Counter
from scene_schema import validate,audio_settings
from material_catalog import CATALOG,acoustic_parent
from continuous_audio import render_continuous,texture_pair,envelope,bed
from acoustics import select_events,choice
from lab_solver import solve
from itertools import combinations_with_replacement
def run():
 root=Path(__file__).parent
 idx=json.loads((root/'projects/index.json').read_text())
 rows=[];pairs=set();settings=audio_settings({})
 with tempfile.TemporaryDirectory() as tmp:
  out=Path(tmp)/'out.wav'
  for a,b in combinations_with_replacement(CATALOG,2):
   for name,w in texture_pair(a,b):assert len(bed(name))>1000 and w>0
   pairs.add(tuple(sorted((a,b))))
  for e in idx:
   p=validate(json.loads((root/'projects'/e['path']).read_text()))
   pp=set()
   for s in p['shots']:
    if s['type']=='lab':pp.add((s['material'],s['fixture']));pp.add((s['material'],s['material']))
    elif s['type']=='experiment':pp.add((s['experiment'].get('bristle_material','brush'),'metal'))
    else:
     for a in s['objects']:
      if a['motion']=='dynamic':
       pp.add((a['material'],s['floor_material']))
       pp.update((a['material'],b['material']) for b in s['objects'] if a['id']!=b['id'])
   for a,b in pp:
    assert texture_pair(a,b)
    for name,w in texture_pair(a,b):assert bed(name)
   # One short synthetic cue/contact sequence per project, all real material routes checked above.
   a,b=sorted(pp)[0];ev=[dict(time=.05,a=a,b=b,kind='impact',strength=.8,pan=0),dict(time=.15,a=a,b=b,kind='impact',strength=.45,pan=0)]
   tr=dict(fps=60,pairs=[dict(materials=[a,b],rows=[[0,1,0]]*3+[[.6,0,0]]*12+[[0,1,0]]*3)])
   r=render_continuous(out,.3,ev,settings,tr)
   assert -80<r['peak_dbfs']<-1,(e['id'],r)
   with wave.open(str(out)) as f:assert f.getnframes()==14400
   rows.append(dict(id=e['id'],family=e['family'],material_routes=len(pp),status='PASS',peak=r['peak_dbfs']))
  assert len(rows)==500 and len(pairs)==2211
  ev=[dict(time=t,a='glass',b='wood',kind='impact',strength=.5,objects=['a','b']) for t in (.1,.11,.2,.3)]
  assert len(select_events(ev,1,'Balanced'))==3
  assert envelope([[0,1,0]]*60,60)==[0]*60
  print(json.dumps(dict(project_count=len(rows),families=Counter(r['family'] for r in rows),pair_routing=len(pairs),project_results=rows),indent=2))
if __name__=='__main__':run()
