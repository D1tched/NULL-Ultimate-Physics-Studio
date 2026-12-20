"""Deterministic project library and independent template composer."""
from pathlib import Path
import itertools, json, random, hashlib, math
from lab_schema import FAMILIES,RECIPES,MATS,FIXTURES,SCOPE
from scene_schema import validate,duration,MATERIALS
from director import spec,solid,plate
from core import defaults,save_json
ROOT=Path(__file__).resolve().parent
FORMATS={'12-18 seconds':12,'20-30 seconds':24,'30-45 seconds':36}
STANDARD_LEVELS=(0,25,50,75,100)
def descending(family,material):
 return family in ('liquid','cloth','elastic') or family=='mixed' and material in ('water','honey','cotton','rubber')
def ordered_levels(family,material,levels):
 return tuple(sorted(levels,reverse=descending(family,material)))
RIGID_RECIPES=('single drop','twin drop','staggered stack','three lane ramp','wide ramp','sphere deflector','step cascade','offset rebound')
BRUSH_RECIPES=('sphere','cylinder')
def options(family):
 if family=='rigid':return RIGID_RECIPES
 if family=='brush':return BRUSH_RECIPES
 return RECIPES[family]
def rigid_shot(recipe,mat,fixture,level,seconds,scale=1,drive=1):
 r=.24*scale;z=1.65+.35*drive
 objects=[];add=lambda name,x,y,h:objects.append(solid(name,mat,(x,y,h),r,restitution=level/100))
 if recipe=='single drop':add('ball',0,0,z)
 elif recipe=='twin drop':add('ball1',-.55,0,z);add('ball2',.55,0,z-.35)
 elif recipe=='staggered stack':add('ball1',0,0,z);add('ball2',.06,0,z+.62);add('ball3',-.06,0,z+1.24)
 elif recipe in ('three lane ramp','wide ramp'):
  count=3 if recipe=='three lane ramp' else 2
  for i in range(count):add('ball'+str(i),-.75,(i-(count-1)/2)*.62,2.06)
  objects.append(plate('ramp',fixture,(-.2,0,1.08),(2.2,2.0 if count==3 else 1.5,.18),[0,22*drive,0],restitution=.20))
  objects.append(plate('stop',fixture,(2.9,0,.4),(.2,2.8,.8),restitution=.1))
 elif recipe=='sphere deflector':
  add('ball',-.22,0,z);objects.append(dict(solid('deflector',fixture,(0,0,.52),.43),motion='static'))
 elif recipe=='step cascade':
  add('ball',-.45,0,2.65);objects.append(plate('step1',fixture,(-.14,0,1.38),(1.1,1.3,.18),[0,-16,0],restitution=.25));objects.append(plate('step2',fixture,(-1.32,0,.52),(1.30,1.4,.18),[0,-12,0],restitution=.25));objects.append(plate('stop',fixture,(-2.6,0,.5),(.20,1.6,1),restitution=.12))
 else:
  add('ball',-.5,0,z);objects.append(plate('angled_target',fixture,(-.42,0,.55),(1.2,1.4,.18),[0,26*drive,0],restitution=.3))
 return dict(type='rigid',seconds=seconds,label=f'Restitution {level:g}%',objects=objects,floor_material=fixture,gravity=9.81)
def _generate(family,recipe,material,fixture,format_name='12-18 seconds',levels=STANDARD_LEVELS,size=1.,drive=1.,serial=None):
 if family not in FAMILIES or recipe not in options(family) or format_name not in FORMATS:raise ValueError('Choose supported family, recipe and duration')
 if not .65<=size<=1.25 or not .7<=drive<=1.3:raise ValueError('Scale must be .65–1.25 and drive .7–1.3')
 if not 2<=len(levels)<=6 or any(not 0<=v<=100 for v in levels):raise ValueError('2–6 levels from 0 to 100')
 levels=ordered_levels(family,material,levels)
 seconds=FORMATS[format_name]/len(levels)
 if family=='rigid':
  if material not in MATERIALS or fixture not in MATERIALS:raise ValueError('Select rigid material')
  shots=[rigid_shot(recipe,material,fixture,v,seconds,size,drive) for v in levels];prop='restitution'
 elif family=='brush':
  if recipe not in BRUSH_RECIPES:raise ValueError('Unknown brush')
  if material not in ('nylon_bristles','silicone_bristles'):raise ValueError('Choose bristle type')
  ex=dict(defaults('brushes'),values=list(levels),brush_shape=recipe,bristle_material=material,bristle_count=round(192*size),bristle_length=.28+.14*size,brush_rpm=round(16*drive),pacing='Fixed',color_mode='Selected')
  shots=[dict(type='experiment',seconds=seconds,label='Bristle stiffness',experiment=ex)];prop='bristle stiffness';fixture='steel'
 else:
  prop={'jelly':'softness','elastic':'stiffness','liquid':'relative viscosity','granular':'relative compaction','magnetic':'attraction','cloth':'stiffness','compression':'compliance','mixed':'viscosity' if material in ('honey','water') else 'stiffness' if material in ('cotton','rubber') else 'relative setting'}[family]
  shots=[dict(type='lab',seconds=seconds,label=f'{prop.capitalize()} {v:g}%',family=family,recipe=recipe,material=material,fixture=fixture,level=v,size=size,drive=drive,geometry='brick' if size<.9 else 'cube') for v in levels]
 title=f'{material.replace("_"," ").title()} / {recipe.title()} / {fixture.replace("_"," ").title()}'
 if serial:title=f'{serial:03d} | '+title
 p=spec(title,shots);p['quality']='Intelligent Quality';return validate(p)
def generate(family,recipe,material,fixture,format_name='12-18 seconds',levels=STANDARD_LEVELS,size=1.,drive=1.,serial=None):
 p=_generate(family,recipe,material,fixture,format_name,levels,size,drive,serial)
 if FORMATS[format_name]==12:return p
 # Split a longer comparison into more active trials, not longer idle holds.
 n=FORMATS[format_name]//12
 recipes=list(options(family))
 if family=='mixed':
  recipes=[r for r in recipes if ((r in ('drape','sphere press'))==(material in ('cotton','rubber','gelatin')))]
 start=recipes.index(recipe);shots=[]
 for i in range(n):
  rec=recipes[(start+i)%len(recipes)]
  variant=_generate(family,rec,material,fixture,'12-18 seconds',levels,size,min(1.3,drive+.08*i),serial)
  for shot in variant['shots']:
   if shot['type']!='experiment':shot['label']=(rec.title()+' | '+shot['label'])[:65]
   shots.append(shot)
 p['shots']=shots
 return validate(p)
def signature(p):
 # Only the parameters that actually affect motion / contacts. Exclude title, duration, colour.
 def strip(x):
  if isinstance(x,dict):return {k:strip(v) for k,v in x.items() if k not in ('title','label','color','seconds','fps','height','samples','seed','background','aspect','quality')}
  if isinstance(x,list):return [strip(v) for v in x]
  return x
 return hashlib.sha256(json.dumps(strip(p['shots']),sort_keys=True).encode()).hexdigest()
def material_options(f):
 if f=='rigid':return tuple(MATERIALS)
 if f=='brush':return ('nylon_bristles','silicone_bristles')
 return MATS[f]
def candidates(f):
 # Distinct physical settings, not alternate colours/seeds. Spread recipe and material evenly.
 rng=random.Random(5100+list(FAMILIES).index(f));xs=[]
 for rec,mat,fix,size,drive in itertools.product(options(f),material_options(f),FIXTURES if f!='brush' else ('steel',),(.72,.80,.90,1.,1.10,1.20) if f=='brush' else (.80,1.,1.20),(.8,1.,1.2)):
  if f=='mixed' and ((rec in ('drape','sphere press'))!=(mat in ('cotton','rubber','gelatin'))):continue
  xs.append((rec,mat,fix,size,drive))
 rng.shuffle(xs)
 # Interleave recipes so every one is covered.
 buckets={r:[x for x in xs if x[0]==r] for r in options(f)}
 while any(buckets.values()):
  for rec in options(f):
   if buckets[rec]:yield buckets[rec].pop()
def build_library(root=ROOT/'projects'):
 root=Path(root);entries=[];seen=set();serial=0
 for f,count in FAMILIES.items():
  made=0
  for rec,mat,fix,size,drive in candidates(f):
   fmt=list(FORMATS)[serial%3];levels=STANDARD_LEVELS
   p=generate(f,rec,mat,fix,fmt,levels,size,drive,serial+1)
   key=signature(p)
   if key in seen:continue
   seen.add(key);serial+=1;made+=1
   path=root/fmt/f/f'{serial:03d}-{rec.replace(" ","-")}-{mat}-{fix}.json';save_json(path,p)
   entries.append(dict(id=serial,family=f,title=p['title'],duration=duration(p),path=path.relative_to(root).as_posix(),signature=key,scope=SCOPE.get(f,'Bullet rigid spheres and static fixtures' if f=='rigid' else 'Independent spring bristles; kinematic probe'),validation='schema validated; full preview required'))
   if made==count:break
  if made!=count:raise RuntimeError(f'{f}: only {made} distinct projects')
 save_json(root/'index.json',entries)
 (root/'4-10 minute compilations').mkdir(exist_ok=True);(root/'4-10 minute compilations'/'README.txt').write_text('Use the compilation builder on approved finished clips. No Blender rerender.\n')
 return entries
if __name__=='__main__':
 from collections import Counter
 entries=build_library();print(len(entries),Counter(e['family'] for e in entries))
