"""Descriptive labels from validated scene content, not a guessed prompt."""
import re,json
from pathlib import Path
def human(x):return str(x or 'Material').replace('_',' ').title().replace('Tpu','TPU').replace('Hdpe','HDPE').replace('Eva','EVA')
def unique(items):return list(dict.fromkeys(items))
def joined(items):return ' + '.join(unique(items))
def specialist_title(e):
 k=e.get('kind','experiment');m=human(e.get('material'))
 if k=='brushes':
  shape='Wide Brush Bed' if e.get('brush_shape')=='cylinder' else 'Compact Brush Bed'
  return f"{human(e.get('bristle_material','nylon_bristles'))} vs Steel Ball - {shape}"
 if k=='jelly_course':return 'Gelatin vs Steel / Porcelain - Jelly Course'
 if k=='magnetic':return 'Steel Beads - Magnetic Attraction'
 if k in ('viscosity','fluidity','surface_tension'):return f"Liquid on Ceramic - {human(k)}"
 return f"{m} - {human(k)}"
def shot_title(s):
 if s.get('type')=='experiment':return specialist_title(s['experiment'])
 if s.get('type')=='lab':
  return f"{human(s['material'])} vs {human(s['fixture'])} - {human(s['recipe'])}"
 if s.get('type')=='rigid':
  dynamics=[o for o in s['objects'] if o['motion']=='dynamic']
  subjects=joined(human(o['material']) for o in dynamics)
  targets=joined([human(o['material']) for o in s['objects'] if o['motion']!='dynamic']+[human(s['floor_material'])])
  ids=[o['id'] for o in s['objects']]
  action='Ramp' if any('ramp' in i for i in ids) else 'Step Cascade' if any('step' in i for i in ids) else 'Sphere Deflector' if 'deflector' in ids else 'Rebound' if 'angled_target' in ids else 'Ball Contacts' if len(dynamics)>1 else 'Ball Drop'
  if ' | ' in s.get('label',''):action=s['label'].split(' | ',1)[0]
  return f"{subjects} {'Ball' if len(dynamics)==1 else 'Balls'} on {targets} - {action}"
 return 'Material Experiment'
def project_title(p):
 if 'shots' not in p:return specialist_title(p)
 titles=unique(shot_title(s) for s in p['shots'])
 if len(titles)==1:return titles[0]
 pairs=unique(t.split(' - ',1)[0] for t in titles)
 if len(pairs)==1:return pairs[0]+f' - {len(titles)} Interaction Tests'
 return joined(pairs[:2])+(' + More' if len(pairs)>2 else '')+' - Material Tests'
def safe_name(x,maxlen=105):
 s=re.sub(r'[^A-Za-z0-9 _+.-]+','-',x).strip(' .-')
 s=re.sub(r'\s+',' ',s)[:maxlen].rstrip(' .-')
 return s or 'Material Experiment'
def video_name(p,preview=False):
 title=project_title(p)
 # A catalogue ID is useful for identical material combinations.
 match=re.match(r'^(\d{3})\s*\|',str(p.get('title','')))
 prefix=match.group(1)+' - ' if match else ''
 return safe_name(prefix+title,100)+(' - PREVIEW' if preview else ' - FINAL')+'.mp4'
def original_video(job):
 job=Path(job)
 try:
  r=json.loads((job/'result.json').read_text(encoding='utf-8'))
  f=Path(r['file'])
  if f.is_file() and f.resolve().parent==job.resolve():return f
  f=job/f.name
  if f.is_file():return f
 except (OSError,ValueError,KeyError,TypeError):pass
 return job/'NULL-Experiment.mp4'
def name_legacy_result(file,p,preview):
 # Legacy studio continues to use its original filename; Ultimate makes a named
 # hard link when possible (or a copy), retaining backwards compatibility.
 import os,shutil
 f=Path(file);dest=f.with_name(video_name(p,preview))
 if not dest.exists():
  try:os.link(f,dest)
  except OSError:shutil.copy2(f,dest)
 return dest
