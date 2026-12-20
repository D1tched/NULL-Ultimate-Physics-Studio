"""Data-driven, material-pair Foley. No network needed at render time.
Recorded library and optional user-imported exact-pair samples; approximate sound, not acoustic FEM."""
import array,math,random,sys,wave,json,hashlib,os
from pathlib import Path
from functools import lru_cache
from material_catalog import acoustic_parent,tone_pair
from jelly_foley import load_sample_file,clamp
SR=48000
ROOT=Path(__file__).resolve().parent
BANK=ROOT/'foley_samples'/'recordings'
CACHE=Path(os.getenv('LOCALAPPDATA',str(Path.home()/'.local/share')))/'NULL Autonomous Studio'/'acoustic_library'
# Dominance and damping: soft or bristly object dominates a hard surface.
SOFT={'gelatin','slime','rubber','foam','brush','sand','syrup','water'}
BASE={'gelatin':('gelatin','press',110,.8),'slime':('slime','press',120,.8),'rubber':('rubber','land',145,.95),'foam':('rubber','land',100,.65),'brush':('brush','rub',480,.9),'sand':('sand','rub',420,.92),'syrup':('syrup','press',100,.76),'water':('water','land',340,1.05),'glass':('glass','land',1020,1.0),'metal':('metal','land',820,1.0),'wood':('wood','land',260,.9),'ceramic':('ceramic','land',620,.9),'stone':('ceramic','land',320,.72),'plastic':('rubber','land',360,1.18),'ice':('glass','land',780,.85)}
def slug(s):return ''.join(c for c in str(s).lower() if c.isascii() and (c.isalnum() or c in '-_'))[:40]
def pair_key(a,b):return '__'.join(sorted((slug(a),slug(b))))
@lru_cache(maxsize=48)
def fallback_sample(mat,length=.24):
 # Original rounded resonant tone / filtered turbulence, explicitly labelled when no recording.
 _,_,freq,_=BASE.get(mat,('rubber','land',175,.8));n=int(SR*length);rng=random.Random(83);low=0.;data=[]
 for i in range(n):
  t=i/SR;low+=.10*(rng.uniform(-1,1)-low)
  phase=2*math.pi*(freq*t+freq*.35*(1-math.exp(-25*t))/25)
  x=(.65*math.sin(phase)+.18*low)*math.exp(-22*t)*min(1,t/.009)
  data.append(x)
 return (data,SR)
def library_files(a,b,kind):
 key=pair_key(a,b);tag='roll' if kind in ('roll','slide','flow','brush') else 'impact'
 custom=sorted(CACHE.glob(f'{key}__{tag}__*.wav'))
 # Only files with matching registration and declared rights are automatically accepted.
 custom=[p for p in custom if _valid_import(p)]
 if custom:return [(p,1.,'user pair recording') for p in custom]
 exact=sorted(BANK.glob(f'{key}_{tag}_*.wav'))
 if exact:return [(p,1.,'matched pair recording') for p in exact]
 return []
def _valid_import(p):
 try:
  x=json.loads(p.with_suffix('.json').read_text(encoding='utf-8'))
  return x.get('license') in ('CC0','CC BY','Own recording','Commercial permission') and bool(x.get('source')) and x.get('sha256')==hashlib.sha256(p.read_bytes()).hexdigest()
 except (OSError,ValueError):return False
@lru_cache(maxsize=256)
def choice(mat,kind,other):
 cat,flavor,freq,rate=BASE.get(mat,('rubber','land',180,.8))
 if mat=='gelatin':
  flavor='land' if kind=='land' else 'rub' if kind in ('roll','slide','shift','stretch','return') else 'release' if kind=='release' else 'press'
 elif kind in ('roll','slide') and cat not in ('brush','sand','water','syrup'):
  if cat=='glass' and other=='wood':
   direct=sorted(BANK.glob('glass__wood_roll_*.wav'))
   if direct:return direct,rate
  flavor='roll' if list(BANK.glob(f'{cat}_roll_*.wav')) else flavor
 paths=sorted(BANK.glob(f'{cat}_{flavor}_*.wav'))
 if not paths:paths=sorted(BANK.glob(f'{cat}_*.wav'))
 return paths,rate
class Mixer:
 def __init__(self,duration,settings):
  self.n=round(duration*SR);self.L=array.array('f',[0])*self.n;self.R=array.array('f',[0])*self.n;self.rng=random.Random(settings['seed']);self.settings=settings
 def add(self,t,source,amp,pan,rate=1.,cut=2500,span=.55,fade=.018):
  data,sr=source;step=sr/SR*rate;start=max(0,round(t*SR));count=min(self.n-start,int((len(data)-1)/max(step,.0001)),int(span*SR))
  if count<=0:return
  left=amp*math.sqrt((1-pan)/2);right=amp*math.sqrt((1+pan)/2);filt=0;coeff=1-math.exp(-2*math.pi*cut/SR)
  for i in range(count):
   pos=i*step;j=int(pos);frac=pos-j;x=data[j]*(1-frac)+data[j+1]*frac;filt+=coeff*(x-filt)
   x=filt*min(1,i/(fade*SR),(count-1-i)/min(.065*SR,max(1,count*.45)))
   self.L[start+i]+=left*x;self.R[start+i]+=right*x
 def save(self,path):
  # Match the quiet B reference by default; limiter and no per-trial peak normalization.
  gain=self.settings['intensity']/35;pcm=array.array('h');peak=0.;ss=0.
  for i,(l,r) in enumerate(zip(self.L,self.R)):
   fade=min(1,i/(.008*SR),(self.n-1-i)/(.035*SR));x=.42*math.tanh(l*gain/.42)*fade;y=.42*math.tanh(r*gain/.42)*fade
   pcm.extend([round(x*32767),round(y*32767)]);peak=max(peak,abs(x),abs(y));ss+=x*x+y*y
  if sys.byteorder!='little':pcm.byteswap()
  with wave.open(str(path),'wb') as w:w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes(pcm.tobytes())
  return dict(peak_dbfs=round(20*math.log10(max(peak,1e-9)),2),rms_dbfs=round(10*math.log10(max(ss/(2*max(1,self.n)),1e-18)),2))
def jelly_cues(trace):
 """Use actual collision/onset times and the known motion phases of the unchanged jelly rig.
 Mix B reference used 3 cues per 4s trial; do not treat simulation chatter as an audible collision."""
 fps=trace['fps'];rows=trace['frames'];duration=len(rows)/fps;mode=trace['mode'];soft=trace['softness']/100
 result=[]
 def add(t,k,strength,pan=0):result.append(dict(time=t,a='gelatin',b='metal',kind=k,strength=strength,pan=pan,softness=soft,source='jelly sampled contacts' if k in ('land','press') else 'jelly fixture motion phase'))
 if trace['impacts']:
  hit=trace['impacts'][0];add(hit[0],'land',min(1,hit[1]))
 if mode=='press':
  last=-1
  for i,(_,src) in enumerate(rows):
   if i and src[1][0]>=.025 and rows[i-1][1][1][0]<.025 and i/fps-last>.55:
    if i/fps>.18*duration:
     add(i/fps,'press',.83 if last<0 else .95,.14);last=i/fps
 else:
  if mode=='ridge':
   add(duration*.415,'shift',.58,-.08);add(duration*.74,'shift',.48,.08)
  else:
   add(duration*.375,'stretch',.72);add(duration*.755,'return',.55)
 return sorted(result,key=lambda x:x['time'])
def legacy_cues(spec,events,trace=None):
 if trace:return jelly_cues(trace)
 k=spec['kind'];original=spec.get('material','Teal glass');mat='metal' if original=='Brushed metal' else 'rubber' if original=='Matte silicone' else 'glass'
 pairs={'ring_softness':('gelatin','ceramic','press'),'stretch':('rubber','metal','stretch'),'stair_flow':('syrup','ceramic','flow'),'brushes':('brush','metal','brush'),'magnetic':('metal','metal','impact'),'softness':('gelatin','ceramic','land'),'elasticity':('rubber','ceramic','land'),'viscosity':('syrup','ceramic','flow'),'fluidity':('water','ceramic','flow'),'surface_tension':('water','ceramic','flow'),'friction':(mat,'ceramic','roll'),'density':(mat,'metal','impact'),'bounce':(mat,'metal','impact'),'gravity':(mat,'metal','impact'),'damping':(mat,'metal','impact')}
 a,b,kind=pairs[k];return [dict(time=t,a=a,b=b,kind=kind,strength=amp,pan=0,source='legacy measured or illustrative cue; pair assigned from apparatus') for t,amp in events]
@lru_cache(maxsize=128)
def cached_sample(path):
 return load_sample_file(path)
def select_events(events,duration,frequency):
 """Coalesce only redundant same-contact cues; separate material/object pairs
 and separate rebounds are retained. Quiet resting contact is not an impact."""
 threshold={'Major interactions':.13,'Balanced':.035,'Full simulation':.018}[frequency]
 eligible=sorted((e for e in events if isinstance(e,dict) and 0<=e['time']<duration and e['strength']>=threshold),key=lambda e:e['time'])
 out=[];last={}
 for e in eligible:
  k=(tuple(sorted(e.get('objects',[]))),pair_key(e['a'],e['b']),e['kind'])
  window=.035 if e['kind'] in ('impact','land') else .09 if e['kind'] in ('press','release') else .12
  i=last.get(k)
  if i is not None and e['time']-out[i]['time']<window:
   if e['strength']>out[i]['strength']:out[i]=e
  else:last[k]=len(out);out.append(e)
 return sorted(out,key=lambda e:e['time'])
def render_audio(path,duration,events,settings,report=None):
 mix=Mixer(duration,settings);freq=settings['frequency'];kept=[]
 for e in select_events(events if settings.get('enabled',True) and settings['intensity'] else [],duration,freq):
  t=e['time'];k=e['kind'];rawa=e['a'];rawb=e['b'];a=acoustic_parent(rawa);b=acoustic_parent(rawb);s=clamp(e['strength'],.02,1.2);pan=clamp(e.get('pan',0),-.42,.42);ex=settings['exaggeration']/100
  if k in ('roll','slide','flow','brush') and s<.08:continue
  # softness dominates; hard pairs contribute both material identities.
  dom=next((m for m in (a,b) if m in SOFT),a);other=b if dom==a else a
  rate=.98;used=[];soft=dom in SOFT;cut=1600 if dom=='gelatin' else 2200 if soft else 4200
  strength=(.10+.07*ex)*s**.65 if dom=='gelatin' else (.23+.09*ex)*s**.72
  pair=library_files(rawa,rawb,k) or library_files(a,b,k)
  if pair:
   path0,rate,_=mix.rng.choice(pair);mix.add(t,cached_sample(path0),strength,pan,rate*e.get('tone_scale',tone_pair(rawa,rawb)),cut,.55);used.append(str(path0.name))
  else:
   p,rate=choice(dom,k,other)
   if dom=='gelatin':
    # Mix B style: single low-passed recorded squeeze/land, subtle rounded body, sparse cues.
    rate=.90-.14*e.get('softness',.7);span=.5 if k in ('shift','stretch','return','roll','slide') else .37
    fade=.045 if span>.4 else .024
   else:span=.52 if k in ('roll','slide','flow','brush') else .29;fade=.008
   rate*=mix.rng.uniform(.94,1.06)*(1+.08*(s-0.6))*e.get('tone_scale',tone_pair(rawa,rawb))
   if p:
    chosen=mix.rng.choice(p);source=cached_sample(chosen);used.append(chosen.name)
   else:source=fallback_sample(dom);used.append('procedural fallback: '+dom)
   mix.add(t,source,strength,pan,rate,cut,span,fade)
   if dom=='gelatin':
    # Very low body contribution, matching approved B rather than metallic ring.
    mix.add(t,fallback_sample('foam',.18),strength*.14,pan,.85,650,.20,.016)
   elif not soft and other!=dom:
    q,r2=choice(other,'impact',dom)
    chosen2=mix.rng.choice(q) if q else None
    source2=cached_sample(chosen2) if chosen2 else fallback_sample(other)
    mix.add(t+.006,source2,strength*.28,pan,r2*.90,3500,.24)
    used.append(chosen2.name if chosen2 else 'procedural fallback: '+other)
  kept.append(dict(**e,samples=used))
 stats=mix.save(path);stats["played_count"]=len(kept);stats["source_count"]=len(events)
 if report:
  bundled={r['file']:r for r in json.loads((ROOT/'foley_samples'/'SOURCES.json').read_text())};credits={}
  for e in kept:
   for name in e['samples']:
    if name in bundled:credits[name]=bundled[name]
    elif name.endswith('.wav') and _valid_import(CACHE/name):credits[name]=json.loads((CACHE/name).with_suffix('.json').read_text())
  Path(report).write_text(json.dumps(dict(settings=settings,source_events=len(events),played_events=kept,credits=credits,**stats),indent=2),encoding='utf-8')
 return stats
