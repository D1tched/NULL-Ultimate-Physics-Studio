"""Representative short motion tests. Deliberately not full resolution or all projects."""
import json, traceback, shutil, time
from pathlib import Path
from ultimate_generator import generate
from studio_render import render
from core import discover,defaults
from director import spec
from scene_schema import validate
ROOT=Path(__file__).resolve().parent;out=ROOT/'qa-working';out.mkdir(exist_ok=True);dest=ROOT/'proof'/'ultimate';dest.mkdir(exist_ok=True)
tests=[('rigid','single drop','glass','oak'),('jelly','sphere press','gelatin','steel'),('brush','sphere','nylon_bristles','steel'),('elastic','stretch','rubber','steel'),('liquid','splitter','honey','steel'),('granular','channel','dry_sand','steel'),('magnetic','attract','steel_pellets','steel'),('cloth','drape','cotton','steel'),('compression','platen','memory_foam','steel'),('mixed','sphere press','rubber','glass')]
cfg=dict(discover(),output=str(out));report=[]
for f,r,m,b in tests:
 row=dict(family=f,recipe=r,profile='128×228 12 FPS, 3 samples, CPU' if f!='brush' else '240×426 12 FPS, 3 samples, CPU');start=time.monotonic()
 try:
  p=generate(f,r,m,b);s=p['shots'][0];s['seconds']=2
  if f=='brush':s['experiment']['values']=[55];s['experiment']['bristle_count']=96
  p=validate(dict(p,shots=[s],fps=12))
  result=render(p,cfg,lambda x: print(f,x,flush=True),preview=True,device='CPU',test_profile=(240 if f=='brush' else 128,3,12))
  shutil.copyfile(result,dest/(f+'.mp4'));audits=[]
  for a in result.parent.rglob('preflight.json'):audits.append(json.loads(a.read_text()))
  row.update(status='PASS',file=f+'.mp4',result=json.loads((result.parent/'result.json').read_text()),audits=audits)
 except Exception as e:row.update(status='FAIL',error=str(e));traceback.print_exc()
 row['elapsed_s']=round(time.monotonic()-start,2);report.append(row);(dest/'render-report.json').write_text(json.dumps(report,indent=2));print('QA',f,row['status'],flush=True)
