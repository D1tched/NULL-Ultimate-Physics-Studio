"""Preview gate. Approval is tied to normalized plan, selected device, and existing preview."""
import hashlib,json
from pathlib import Path
from core import save_json,DATA
from scene_schema import VERSION,duration
ULT_DATA=DATA.parent/'NULL Ultimate Studio'
ULT_DATA.mkdir(parents=True,exist_ok=True)
PATH=ULT_DATA/'approvals.json'
def brush_plan(plan):
 return plan.get('kind')=='brushes' or any(s.get('type')=='experiment' and s.get('experiment',{}).get('kind')=='brushes' for s in plan.get('shots',[]))
def fingerprint(plan,device):
 return hashlib.sha256(json.dumps({'plan':plan,'device':device,'revision':'rectangular-brush-2026-12-21' if brush_plan(plan) else 'physics-refinement-2026-12-21'},sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def records():
 try:return json.loads(PATH.read_text())
 except (OSError,ValueError):return {}
def approved(plan,device):
 rec=records().get(fingerprint(plan,device))
 return bool(rec and Path(rec['preview']).is_file() and Path(rec['preflight']).is_file())
def checks(folder):
 files=list(Path(folder).rglob('preflight.json'))
 if not files:raise RuntimeError('No preflight reports; approval blocked')
 for f in files:
  p=json.loads(f.read_text())
  if p.get('status') not in ('PASS','LIMITED'):raise RuntimeError('Solver rejected '+str(f))
 return len(files)
def register(plan,device,preview,preflight,mode="manual"):
 if not Path(preview).is_file() or not Path(preflight).is_file():raise ValueError('Preview/preflight missing')
 r=records();r[fingerprint(plan,device)]={'preview':str(preview),'preflight':str(preflight),'mode':mode};save_json(PATH,r)
def format_folder(plan):
 secs=duration(plan) if plan.get('format')==VERSION else plan['seconds']*len(plan['values'])
 if 12<=secs<=18:return '12-18 seconds'
 if 20<=secs<=30:return '20-30 seconds'
 if 30<secs<=45:return '30-45 seconds'
 return 'Custom duration'
