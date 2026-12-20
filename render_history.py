"""Persistent, exact-project/device render history. No automatic approval."""
import json, time
from pathlib import Path
from approval import ULT_DATA, fingerprint, approved, checks, brush_plan
from core import save_json
from scene_schema import VERSION, validate
PATH=ULT_DATA/'render-history.json'
def exists(path):
 try:return bool(path) and Path(path).is_file() and Path(path).stat().st_size>0
 except (OSError,TypeError):return False
def key(plan,device):return fingerprint(plan,device)
class History:
 def __init__(self,path=PATH):
  self.path=Path(path)
  try:self.entries=json.loads(self.path.read_text(encoding='utf-8'))
  except (OSError,ValueError):self.entries={}
  if not isinstance(self.entries,dict):self.entries={}
  self.version=0
 def save(self):
  save_json(self.path,self.entries);self.version+=1
 def get(self,p,device):return self.entries.get(key(p,device),{})
 def record(self,p,device,kind,value):
  k=key(p,device);r=dict(self.entries.get(k,{}),plan=p,device=device)
  if kind=='preview':
   r['preview']=dict(value,revision=k)
   r.pop('preview_error',None)
  elif kind=='final':
   r['final']=str(value);r.pop('final_error',None)
  else:r[kind]=str(value)
  r['updated']=time.time();self.entries[k]=r;self.save()
 def preview(self,p,device):
  r=self.get(p,device).get('preview',{})
  return r if exists(r.get('file')) and exists(r.get('preflight')) else None
 def final(self,p,device):
  f=self.get(p,device).get('final');return f if exists(f) else None
 def state(self,p,device,queued=None):
  r=self.get(p,device);q=queued or {}
  a='✓ Approved' if self.preview(p,device) and approved(p,device) else '✓ Ready' if self.preview(p,device) else 'Failed' if r.get('preview_error') else '—'
  b='✓ Done' if self.final(p,device) else 'Failed' if r.get('final_error') else '—'
  q=q.get(key(p,device),{})
  return (a if q.get(True)=='Queued' and a=='Failed' else q.get(True,a)),(b if q.get(False)=='Queued' and b=='Failed' else q.get(False,b))
 def import_existing(self,output):
  """Import prior successful outputs in the standard duration directories.
  Old brush previews/finals are deliberately not reused after rig change.
  Other old previews require explicit review and never auto-approve."""
  root=Path(output);n=0
  for folder in root.iterdir() if root.is_dir() else ():
   if not folder.is_dir():continue
   for f in (folder/'Previews').glob('*/ultimate-preview.json'):
    try:
     r=json.loads(f.read_text(encoding='utf-8'));p=r['plan'];dev=r['device']
     if p.get('format')!=VERSION:continue
     p=validate(p)
     if brush_plan(p) and r.get('revision')!=key(p,dev):continue
     if not exists(r.get('file')) or not exists(r.get('preflight')):continue
     checks(Path(r['file']).parent)
     k=key(p,dev);e=self.entries.get(k,{})
     if self.preview(p,dev):continue
     self.entries[k]=dict(e,plan=p,device=dev,preview=r,updated=f.stat().st_mtime);n+=1
    except (OSError,ValueError,KeyError,TypeError,RuntimeError):continue
   for f in (folder/'Final').glob('*/result.json'):
    try:
     result=json.loads(f.read_text(encoding='utf-8'))
     if result.get('preview') is not False or not exists(result.get('file')):continue
     p=validate(json.loads((f.parent/'scene.json').read_text(encoding='utf-8')))
     # Prefer explicit current result metadata, then older modular specs.
     dev=result.get('device')
     if not dev:
      spec=next((f.parent).glob('shot-*/spec.json'),None)
      if not spec:continue
      dev=json.loads(spec.read_text(encoding='utf-8'))['device']
     k=key(p,dev)
     if brush_plan(p) and result.get('revision')!=k:continue
     if self.final(p,dev):continue
     self.entries[k]=dict(self.entries.get(k,{}),plan=p,device=dev,final=result['file'],updated=f.stat().st_mtime);n+=1
    except (OSError,ValueError,KeyError,TypeError):continue
  if n:self.save()
  return n
def queued_states(jobs,active):
 out={}
 for j in jobs:
  try:out.setdefault(key(j['plan'],j['device']),{})[bool(j['preview'])]='Running' if j is active else 'Queued'
  except (KeyError,ValueError,TypeError):continue
 return out
