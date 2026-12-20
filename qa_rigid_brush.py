import json,time,traceback
from pathlib import Path
from core import discover
from studio_render import render
from ultimate_generator import generate,RIGID_RECIPES,BRUSH_RECIPES
from scene_schema import validate
from approval import checks
root=Path(__file__).resolve().parent;cfg=dict(discover(),output=str(root/'qa-rigid-brush'));rows=[]
for f,rs in [('rigid',RIGID_RECIPES),('brush',BRUSH_RECIPES)]:
 for r in rs:
  start=time.monotonic()
  try:
   p=generate(f,r,'glass' if f=='rigid' else 'silicone_bristles','oak' if f=='rigid' else 'steel')
   s=p['shots'][0];s['seconds']=4
   if f=='brush':s['experiment']['values']=[55]
   p=validate(dict(p,shots=[s]));out=render(p,cfg,lambda _:None,preview=True,device='CPU',audio_only=True);checks(out)
   row=dict(family=f,recipe=r,status='PASS',reports=[json.loads(x.read_text()) for x in out.rglob('preflight.json')])
  except Exception as e:row=dict(family=f,recipe=r,status='FAIL',error=str(e))
  row['elapsed_s']=round(time.monotonic()-start,2);rows.append(row);print(row,flush=True);(root/'proof'/'ultimate'/'rigid-brush-preflight.json').write_text(json.dumps(rows,indent=2))
