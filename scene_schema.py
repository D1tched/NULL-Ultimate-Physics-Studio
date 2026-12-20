"""Bounded, data-only scene format. No Python or shell from prompts."""
import json,math,re,copy
from pathlib import Path
VERSION='null.scene.v1'
MATERIALS={
 'glass':dict(color=[.055,.48,.72],rough=.12,metal=0,trans=.82,ior=1.46,friction=.25,bounce=.72,density=2500),
 'metal':dict(color=[.47,.54,.62],rough=.23,metal=.92,trans=0,ior=1.45,friction=.34,bounce=.65,density=7800),
 'rubber':dict(color=[.76,.045,.12],rough=.42,metal=0,trans=0,ior=1.46,friction=.68,bounce=.82,density=1100),
 'ceramic':dict(color=[.83,.79,.72],rough=.31,metal=0,trans=0,ior=1.5,friction=.43,bounce=.68,density=2400),
 'wood':dict(color=[.52,.25,.095],rough=.46,metal=0,trans=0,ior=1.45,friction=.55,bounce=.42,density=700),
 'stone':dict(color=[.42,.44,.46],rough=.65,metal=0,trans=0,ior=1.48,friction=.65,bounce=.42,density=2500),
 'ice':dict(color=[.55,.81,.93],rough=.16,metal=0,trans=.65,ior=1.31,friction=.08,bounce=.35,density=920),
 'plastic':dict(color=[.12,.61,.42],rough=.28,metal=0,trans=0,ior=1.46,friction=.39,bounce=.52,density=1050),
 'foam':dict(color=[.91,.64,.28],rough=.65,metal=0,trans=0,ior=1.44,friction=.7,bounce=.20,density=80),
}
from material_catalog import extend_rigid
extend_rigid(MATERIALS)
# Deformation/flow families use the existing specialist engines, not fake rigid soft-body simulation.
LEGACY={'jelly_course','ring_softness','stretch','stair_flow','bounce','damping','friction','gravity','density','softness','elasticity','brushes','magnetic','viscosity','surface_tension','fluidity'}
COLORS={'red':[.72,.035,.06],'blue':[.03,.20,.79],'purple':[.43,.035,.75],'green':[.025,.55,.22],'yellow':[.92,.62,.035],'orange':[.89,.23,.035],'pink':[.78,.12,.43],'white':[.85,.85,.85],'black':[.04,.04,.04]}
def finite(x,lo,hi,label):
 if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not lo<=x<=hi:raise ValueError(f'{label}: expected number in {lo}..{hi}')
 return float(x)
def vec(v,n,lo,hi,label):
 if not isinstance(v,list) or len(v)!=n:raise ValueError(f'{label}: expected {n} numbers')
 return [finite(x,lo,hi,label) for x in v]
def text(v,n,label):
 if not isinstance(v,str) or not v.strip() or len(v)>n:raise ValueError(f'{label}: expected 1–{n} characters')
 return v.strip()
def audio_settings(a):
 if a is None:a={}
 if not isinstance(a,dict):raise ValueError('audio must be an object')
 o={'enabled':a.get('enabled',True),'intensity':finite(a.get('intensity',35),0,100,'audio intensity'),'exaggeration':finite(a.get('exaggeration',65),0,100,'audio exaggeration'),'frequency':a.get('frequency','Balanced'),'seed':int(finite(a.get('seed',17),0,2147483647,'audio seed')),'preserve_marble':a.get('preserve_marble',True)}
 if o['frequency'] not in ('Major interactions','Balanced','Full simulation'):raise ValueError('Unsupported audio frequency')
 for k in ('enabled','preserve_marble'):
  if not isinstance(o[k],bool):raise ValueError(k+' must be true/false')
 return o
def validate(plan):
 if not isinstance(plan,dict) or plan.get('format')!=VERSION:raise ValueError('Not a NULL scene plan (null.scene.v1).')
 p={'format':VERSION,'title':text(plan.get('title','Untitled experiment'),120,'title'),'fps':plan.get('fps',60),'quality':plan.get('quality','Balanced'),'aspect':plan.get('aspect','9:16'),'background':plan.get('background','Warm beige'),'audio':audio_settings(plan.get('audio')),'shots':[]}
 if p['fps'] not in (12,24,30,60) or p['quality'] not in ('Draft','Balanced','High','Fast Production','Intelligent Quality','Uncompromised Quality') or p['aspect'] not in ('9:16','16:9') or p['background'] not in ('Warm beige','Light grey','Off-white','Charcoal','Muted blue'):raise ValueError('Invalid output settings')
 shots=plan.get('shots')
 if not isinstance(shots,list) or not 1<=len(shots)<=24:raise ValueError('1–24 shots required')
 total=0
 for idx,s in enumerate(shots):
  if not isinstance(s,dict):raise ValueError('Shot must be object')
  kind=s.get('type');duration=finite(s.get('seconds',4),.5,20,'shot duration');total+=duration
  a=dict(type=kind,seconds=duration,label=text(s.get('label',f'Trial {idx+1}'),65,'shot label'))
  if kind=='experiment':
   from core import validate as legacy_validate
   ex=s.get('experiment')
   if not isinstance(ex,dict) or ex.get('kind') not in LEGACY:raise ValueError('Unknown specialist experiment')
   e=legacy_validate(dict(ex,schema=1,seconds=duration,fps=p['fps'],aspect=p['aspect'],background=p['background']))
   a['experiment']=e
   # total duration counts all values; jelly_course 3/12 trials as specified.
   total+=duration*(len(e['values'])-1)
  elif kind=='lab':
   from lab_schema import validate_lab
   a.update(validate_lab(s))
  elif kind=='rigid':
   a['gravity']=finite(s.get('gravity',9.81),0,30,'gravity')
   a['floor_material']=s.get('floor_material','metal')
   if a['floor_material'] not in MATERIALS:raise ValueError('Unknown floor material')
   arr=s.get('objects')
   if not isinstance(arr,list) or not 1<=len(arr)<=80:raise ValueError('1–80 objects in a shot')
   ids=set();a['objects']=[];dynamic=0
   for o in arr:
    if not isinstance(o,dict):raise ValueError('Invalid object')
    name=text(o.get('id',''),40,'object id')
    if not re.fullmatch(r'[A-Za-z0-9_-]+',name) or name in ids or name=='__floor':raise ValueError('Unique alphanumeric object ids required')
    ids.add(name);shape=o.get('shape');motion=o.get('motion','dynamic');mat=o.get('material')
    if mat not in MATERIALS or shape not in ('sphere','box') or motion not in ('dynamic','static','kinematic'):raise ValueError('Unsupported material, shape or motion. Modular bodies are rigid spheres and boxes.')
    if motion=='dynamic':
     dynamic+=1
     if shape!='sphere':raise ValueError('Dynamic boxes are not supported in v1; use dynamic spheres and static/kinematic sphere or box fixtures.')
    m=MATERIALS[mat]
    q=dict(id=name,shape=shape,motion=motion,material=mat,position=vec(o.get('position',[0,0,2]),3,-12,12,'position'),rotation=vec(o.get('rotation',[0,0,0]),3,-360,360,'rotation'),color=vec(o.get('color',m['color']),3,0,1,'color'),restitution=finite(o.get('restitution',m['bounce']),0,1,'restitution'),friction=finite(o.get('friction',m['friction']),0,1,'friction'))
    if shape=='sphere':
     q['radius']=finite(o.get('radius',.3),.08,1.5,'radius')
     vol=4*math.pi*q['radius']**3/3
    else:
     q['size']=vec(o.get('size',[1,1,.3]),3,.08,8,'size');vol=math.prod(q['size'])
    q['mass']=finite(o.get('mass',min(50,max(.01,vol*m['density']))),.01,100,'mass')
    if not .03<=q['position'][2]<=10:raise ValueError('Position z must be 0.03–10 m')
    if motion=='kinematic':
     ks=o.get('keyframes')
     if not isinstance(ks,list) or not 2<=len(ks)<=16:raise ValueError('Kinematic object requires 2–16 keyframes')
     q['keyframes']=[];prev=-1
     for k in ks:
      t=finite(k['time'],0,duration,'keyframe time')
      if t<=prev:raise ValueError('Keyframes must be increasing')
      prev=t;pos=vec(k.get('position',q['position']),3,-8,8,'keyframe position')
      if not .03<=pos[2]<=10:raise ValueError('Kinematic position below floor or out of scene')
      q['keyframes'].append(dict(time=t,position=pos,rotation=vec(k.get('rotation',q['rotation']),3,-360,360,'keyframe rotation')))
     if q['keyframes'][0]['time']!=0:raise ValueError('First keyframe must be at 0')
    a['objects'].append(q)
   if not dynamic:raise ValueError('Rigid shot needs at least one dynamic sphere')
  else:raise ValueError('Shot type must be rigid, lab or experiment')
  p['shots'].append(a)
 if total>180:raise ValueError('Maximum planned duration is 180s; split into projects.')
 return p
def duration(plan):
 return sum(s['seconds']*(len(s['experiment']['values']) if s['type']=='experiment' else 1) for s in plan['shots'])
def load(path):return validate(json.loads(Path(path).read_text(encoding='utf-8')))
