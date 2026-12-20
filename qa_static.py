"""All 500 projects: normalized schema, initial geometry at each shot.
Does not imply full motion or audiovisual approval."""
import json,math
from pathlib import Path
import numpy as np
from lab_solver import setup,fixtures,project
from scene_schema import validate
from physics_audit import sphere_box_penetration
ROOT=Path(__file__).resolve().parent
def rigid(s):
 violations=[]
 for o in s['objects']:
  if o['motion']!='dynamic':continue
  xyz=np.array(o['position']);r=o['radius']
  if xyz[2]<r-.012:violations.append(o['id']+' floor')
  for b in s['objects']:
   if b['id']==o['id']:continue
   q=xyz-np.array(b['position'])
   if b['shape']=='sphere':pen=r+b['radius']-np.linalg.norm(q)
   else:
    ax,ay,az=np.radians(b['rotation']);cx,sx=math.cos(ax),math.sin(ax);cy,sy=math.cos(ay),math.sin(ay);cz,sz=math.cos(az),math.sin(az)
    rot=np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])@np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])@np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]])
    pen=sphere_box_penetration(rot.T@q,np.array(b['size'])/2,r)
   if pen>.012:violations.append(o['id']+'/'+b['id']+': '+str(round(float(pen),4)))
 return violations
def lab(s):
 p,_,_,rad,_,particles=setup(s);v=[]
 if p[:,2].min()<rad-.004:v.append('floor')
 for k,c,r in fixtures(s,0,s['seconds']):
  gap,_,_=project(p.copy(),k,c,r,rad)
  if gap.min()<-.012:v.append('fixture '+str(round(float(-gap.min()),4)))
 if particles:
  a,b=np.triu_indices(len(p),1);min_gap=float(np.linalg.norm(p[a]-p[b],axis=1).min()-2*rad)
  if min_gap<-.012:v.append('particle '+str(min_gap))
 return v
if __name__=='__main__':
 rows=[];nshots=0
 for e in json.loads((ROOT/'projects'/'index.json').read_text()):
  p=validate(json.loads((ROOT/'projects'/e['path']).read_text()));bad=[];limited=0
  for i,s in enumerate(p['shots']):
   nshots+=1
   if s['type']=='lab':v=lab(s)
   elif s['type']=='rigid':v=rigid(s)
   else:v=[];limited+=1
   if v:bad.append(dict(shot=i+1,violations=v))
  rows.append(dict(id=e['id'],family=e['family'],path=e['path'],status='FAIL' if bad else 'LIMITED' if limited else 'PASS',violations=bad,legacy_trials=limited))
 print('Projects',len(rows),'Shots',nshots)
 from collections import Counter
 print(Counter(r['status'] for r in rows))
 for r in rows:
  if r['status']=='FAIL':print(r['id'],r['family'],r['violations'][:1])
 (ROOT/'proof'/'ultimate'/'static-project-report.json').write_text(json.dumps(rows,indent=2))
