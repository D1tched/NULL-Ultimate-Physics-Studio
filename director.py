"""Offline scene composer plus optional localhost Ollama structured plan generation."""
import json,re,urllib.request,urllib.error,math
from scene_schema import MATERIALS,COLORS,VERSION,validate
from core import defaults,PROPERTIES
ALIASES={'steel':'metal','metal':'metal','chrome':'metal','marble':'glass','glass':'glass','rubber':'rubber','silicone':'rubber','wood':'wood','wooden':'wood','ceramic':'ceramic','porcelain':'ceramic','stone':'stone','concrete':'stone','plastic':'plastic','foam':'foam','ice':'ice'}
ALIASES.update({k.replace("_"," "):k for k in MATERIALS if k not in ("metal","wood","ceramic","stone","plastic","foam")})
def spec(title,shots,fps=60):return dict(format=VERSION,title=title[:120],fps=fps,quality='Balanced',aspect='9:16',background='Warm beige',audio=dict(intensity=35,exaggeration=65,frequency='Balanced'),shots=shots)
def solid(id,mat,xyz,r=.28,color=None,**more):
 o=dict(id=id,shape='sphere',material=mat,motion='dynamic',position=list(xyz),radius=r,**more)
 if color:o['color']=color
 return o
def plate(id,mat,xyz,size,rot=None,**kw):
 return dict(id=id,shape='box',material=mat,motion=kw.pop('motion','static'),position=list(xyz),size=list(size),rotation=rot or [0,0,0],**kw)
def make_drop(title,mat,floor,count,seconds,levels,color,style='drop'):
 shots=[]
 for n,level in enumerate(levels):
  arr=[];rows=math.ceil(count/4)
  for i in range(count):
   r=.25 if count<=16 else .18
   x=(i%4-(min(count,4)-1)/2)*(.64 if count<=16 else .44)
   y=(i//4-(rows-1)/2)*(.64 if count<=16 else .44)
   z=2.2+(i%3)*.045
   arr.append(solid('ball_'+str(i+1),mat,(x,y,z),r,color,restitution=level))
  if style=='ramp':
   arr=[solid('ball_'+str(i+1),mat,(-1.03, (i-(count-1)/2)*.60,2.43),.23,color,restitution=level) for i in range(count)]
   arr.append(plate('slope',floor,(-.28,0,1.30),(2.5,max(1.3,count*.65),.16),[0,28,0]))
   arr.append(plate('catch',floor,(3.0,0,.60),(.22,max(2.3,count*.8),1.2),restitution=.15,friction=.7))
  shots.append(dict(type='rigid',label=f'Bounce {round(level*100)}%' if len(levels)>1 else title[:65],seconds=seconds,objects=arr,gravity=9.81,floor_material=floor))
 return validate(spec(title,shots))
def offline(prompt):
 q=prompt.strip().lower()
 if not q:raise ValueError('Enter an experiment description.')
 if q.startswith('lab '):
  from ultimate_generator import generate,options,material_options,FORMATS
  from lab_schema import FAMILIES,FIXTURES
  parts=[x.strip() for x in q[4:].split('|')]
  if len(parts)!=5:raise ValueError('Use: lab family | apparatus | material | fixture | duration folder (e.g. 12-18 seconds)')
  f,r,m,b,d=parts
  return generate(f,r,m.replace(' ','_'),b.replace(' ','_'),d)
 title=prompt.strip()[:120]
 secmatch=re.search(r'(\d+(?:\.\d+)?)\s*(?:–|-|to)\s*(\d+(?:\.\d+)?)\s*(?:seconds?|secs?|s\b)',q)
 secs=float(secmatch.group(2)) if secmatch else float(re.search(r'(\d+(?:\.\d+)?)\s*(?:seconds?|secs?|s\b)',q).group(1)) if re.search(r'(\d+(?:\.\d+)?)\s*(?:seconds?|secs?|s\b)',q) else 8
 secs=min(180,max(2,secs))
 complex_terms=['rotating fan','shatter','break','fracture','explode','fire','smoke','cloth','rope','melting','magnet through','magnet in','magnetic fluid','fluid and magnet','magnet attracted','non-newtonian','custom mesh','cutting','slicing']
 if any(x in q for x in complex_terms):raise ValueError('This mixed/custom physics request exceeds the offline composer. Use the structured scene editor or Ollama for supported combinations; unsupported solvers must not be approximated silently.')
 kinds=[]
 if any(x in q for x in ('jelly','gelatin','jello','soft ring')):kinds.append('jelly_course')
 if any(x in q for x in ('viscosity','honey','syrup','thick liquid')):kinds.append('viscosity')
 elif any(x in q for x in ('water','fluidity','liquid','surface tension')):kinds.append('surface_tension' if 'surface tension' in q else 'fluidity')
 if 'magnet' in q:kinds.append('magnetic')
 if 'brush' in q:kinds.append('brushes')
 if 'stretch' in q and not kinds:kinds.append('stretch')
 if 'softness' in q and not kinds:kinds.append('softness')
 if len(kinds)>1:raise ValueError('Multiple specialist solvers cannot be coupled yet. Create separate shots, or specify one supported physical experiment.')
 if kinds:
  k=kinds[0];v=defaults(k)
  if k in ('viscosity','fluidity'):
   from ultimate_generator import generate,FORMATS
   from lab_schema import MATS,FIXTURES
   material=next((m for m in sorted(MATS['liquid'],key=len,reverse=True) if m.replace('_',' ') in q),'honey' if 'syrup' in q else 'water')
   fixture=next((m for m in FIXTURES if m in q),'glass')
   recipe=next((r for r in ('splitter','channel','obstacle') if r in q),'pour')
   fmt=min(FORMATS,key=lambda f:abs(FORMATS[f]-secs))
   return generate('liquid',recipe,material,fixture,fmt)
  if (PROPERTIES[k][1]=='%' and k!='jelly_course') or k=='magnetic':v['values']=[0,25,50,75,100]
  num=len(v['values'])
  per=max(.5,min(20,secs/num));return validate(spec(title,[dict(type='experiment',seconds=per,label=title[:65],experiment=v)]))
 # strict known task words; offline cannot invent arbitrary scene.
 if not any(x in q for x in ('drop','bounc','roll','ramp','fall','sphere','marble','ball')):raise ValueError('Offline supports drops, ramps, and the specialist experiments. Use local AI or edit a supported scene.')
 rest=re.search(r'\b(?:onto|on|against|over|down)\b',q);lhs=q[:rest.start()] if rest else q;rhs=q[rest.end():] if rest else ''
 mat=next((v for k,v in sorted(ALIASES.items(),key=lambda kv:-len(kv[0])) if re.search(r'\b'+k+r's?\b',lhs)),'glass')
 floor=next((v for k,v in sorted(ALIASES.items(),key=lambda kv:-len(kv[0])) if re.search(r'\b'+k+r'\b',rhs)),'metal')
 color=next((v for k,v in COLORS.items() if re.search(r'\b'+k+r'\b',lhs)),None)
 match=re.search(r'\b(\d+)\s+(?:(?:[a-z]+)\s+){0,3}(?:balls?|spheres?|marbles?)\b',q)
 count=int(match.group(1)) if match else 2
 if not 1<=count<=48:raise ValueError('Supported count is 1–48 in freeform composer.')
 ramp='ramp' in q or 'incline' in q or 'roll' in q
 if ramp and count>6:raise ValueError('Ramp composer supports up to six independent sphere lanes.')
 if ramp and ('bounc' not in q and 'restitution' not in q) and 'compare' in q:raise ValueError('Offline ramp comparisons require an explicit bounce/restitution change. Use the editor for other properties.')
 if 'compare' in q and not any(x in q for x in ('bounc','elastic','restitution','level')):raise ValueError('Specify the property to compare.')
 if 'compare' in q or 'restitution' in q or 'elasticity' in q:levels=[0,.25,.50,.75,1.]
 else:levels=[MATERIALS[mat]['bounce']]
 if secs>20*len(levels):
  levels=(levels*math.ceil(secs/(20*len(levels))))[:24]
 return make_drop(title,mat,floor,count,max(.5,secs/len(levels)),levels,color,'ramp' if ramp else 'drop')
def ollama(prompt,model='qwen2.5:3b'):
 if not model.strip() or len(model)>100:raise ValueError('Enter installed local Ollama model.')
 guide='''Return ONLY JSON null.scene.v1 scene plan. No code. Supported modular rigid shapes sphere and box; dynamic sphere only; static or keyframed sphere/box fixtures. Units metres, gravity positive. Use shot type rigid with seconds (<=20), label, floor_material, gravity, objects. Object id, shape, motion, material, position, radius for sphere, size for box, rotation degrees, optional color RGB [0..1], restitution, friction, mass. Kinematic requires ordered keyframes with time (first=0),position, rotation. Material options: '''+','.join(MATERIALS)+'''. Keep 1–80 bodies, no initial overlaps, no arbitrary file paths. For specialist experiments use type experiment, seconds, label, experiment:{kind, values}, known kind choices: '''+','.join(PROPERTIES)+'''. jelly_course requires 3 or 12 values. Do NOT pretend to support coupled solvers, fractures or arbitrary topology. If unsupported output {"unsupported":"reason"}. Plan fields: format:"null.scene.v1", title, fps:60, quality:"Balanced", aspect:"9:16", background:"Warm beige", audio:{intensity:35,exaggeration:65,frequency:"Balanced"},shots:[...]. Keep total <=180 sec.'''
 from lab_schema import RECIPES,MATS,FIXTURES,SCOPE
 guide+=' For bounded additional models use shot type lab, seconds, label, family, recipe, material, fixture, level 0..100, size .65..1.25, drive .7..1.3, geometry cube or brick. Supported families, recipes and materials: '+json.dumps(dict(recipes=RECIPES,materials=MATS,fixtures=FIXTURES,limitations=SCOPE))+'. Do not substitute a proxy when user requests calibrated real-world CFD or bidirectional coupling. Explicitly report unsupported.'
 guide+=' For relative viscosity and stiffness (liquid, cloth, elastic, or mixed water/honey/cotton/rubber) use 100%, 75%, 50%, 25%, 0% in descending order, with lab shots for liquids. For other relative-percentage comparisons use exactly 0%, 25%, 50%, 75%, 100% in ascending order, represented as 0,.25,.50,.75,1 for restitution or 0,25,50,75,100 for relative lab/percentage levels. Preserve schema-specific restrictions, physical-unit values, and explicitly requested custom levels.'
 last=''
 for _ in range(2):
  body=json.dumps(dict(model=model,stream=False,format='json',system=guide,prompt=prompt+('\nPrevious validation error: '+last if last else ''),options=dict(temperature=.15,num_predict=4096))).encode()
  try:
   with urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:11434/api/generate',data=body,headers={'Content-Type':'application/json'}),timeout=150) as r:raw=json.loads(r.read(2_000_000))
   p=json.loads(raw['response'])
   if 'unsupported' in p:raise ValueError(str(p['unsupported']))
   return validate(p)
  except (urllib.error.URLError,TimeoutError) as e:raise RuntimeError('Local Ollama unavailable. Start it, install the chosen model, or use offline composer.') from e
  except (ValueError,KeyError,TypeError) as e:last=str(e)
 raise ValueError('Local AI did not produce a valid supported plan: '+last)
