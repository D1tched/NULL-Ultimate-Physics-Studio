"""Material-aware continuous audio, driven by per-frame contact telemetry.
Standard-library runtime. Derived textures are bundled, no online downloads.
"""
import array,json,math,random,sys,wave
from pathlib import Path
from functools import lru_cache
from material_catalog import acoustic_parent,TEXTURES,tone_pair
from acoustics import render_audio,select_events
from core import synth
SR=48000
ROOT=Path(__file__).resolve().parent
BED=ROOT/'foley_samples'/'continuous'
SOFT={'gelatin','slime','rubber','foam','brush','sand','syrup','water'}
@lru_cache(maxsize=16)
def bed(name):
 with wave.open(str(BED/(name+'.wav')),'rb') as w:
  assert (w.getnchannels(),w.getsampwidth(),w.getframerate())==(1,2,24000)
  a=array.array('h',w.readframes(w.getnframes()))
 if sys.byteorder!='little':a.byteswap()
 return a
def pcm(path):
 with wave.open(str(path),'rb') as w:
  assert (w.getnchannels(),w.getsampwidth(),w.getframerate())==(2,2,48000)
  a=array.array('h',w.readframes(w.getnframes()))
 if sys.byteorder!='little':a.byteswap()
 return a
def smooth(xs,sigma):
 radius=max(1,round(3*sigma));weights=[math.exp(-.5*(k/sigma)**2) for k in range(-radius,radius+1)];z=sum(weights)
 return [sum(xs[j]*weights[j-i+radius] for j in range(max(0,i-radius),min(len(xs),i+radius+1)))/z for i in range(len(xs))]
def key(a,b):return tuple(sorted((a,b)))
def texture_pair(a,b):
 a,b=acoustic_parent(a),acoustic_parent(b)
 if key(a,b)==('glass','wood'):return [('glass',1.)]
 if a in SOFT or b in SOFT:
  if a not in SOFT:a,b=b,a
  x,w=TEXTURES.get(a,('rubber',.55));y,v=TEXTURES.get(b,('wood',.55))
  return [(x,.91*w),(y,.09*v)] if x!=y else [(x,w)]
 x,w=TEXTURES.get(a,('wood',.5));y,v=TEXTURES.get(b,('wood',.5))
 return [(x,.65*w),(y,.35*v)] if x!=y else [(x,w)]
def envelope(rows,fps):
 # Each row = strength, closest separation, pan; bridge only brief near-surface gaps.
 x=[max(0,min(1,r[0])) for r in rows]
 present=[i for i,v in enumerate(x) if v>0]
 for a,b in zip(present,present[1:]):
  if 1<b-a<=max(2,round(fps*.23)) and max(abs(rows[i][1]) for i in range(a+1,b))<=.075:
   for i in range(a+1,b):x[i]=x[a]+(x[b]-x[a])*(i-a)/(b-a)
 x=smooth(x,max(.7,fps*.05));x=[v if abs(r[1])<=.075 else 0 for v,r in zip(x,rows)]
 return smooth(x,max(.6,fps*.018))
def mapped_event(e):
 return dict(e,a=acoustic_parent(e['a']),b=acoustic_parent(e['b']),tone_scale=tone_pair(e['a'],e['b']))
def render_continuous(path,duration,events,settings,trace,report=None):
 path=Path(path);n=round(duration*SR);fps=trace['fps'];frames=round(duration*fps)
 if not settings['enabled'] or not settings['intensity']:
  return render_audio(path,duration,[],settings,report)
 # Preserve approved legacy marble impact tone, not the newer sample spam.
 covered={key(acoustic_parent(p['materials'][0]),acoustic_parent(p['materials'][1])) for p in trace.get('pairs',[])}
 impacts=[e for e in events if e['kind'] not in ('roll','slide','flow','brush') or key(acoustic_parent(e['a']),acoustic_parent(e['b'])) not in covered]
 marble=[e for e in select_events(impacts,duration,settings['frequency']) if key(acoustic_parent(e['a']),acoustic_parent(e['b']))==('glass','wood') and settings['preserve_marble']]
 others=[e for e in impacts if not (key(acoustic_parent(e['a']),acoustic_parent(e['b']))==('glass','wood') and settings['preserve_marble'])]
 old=path.with_name(path.stem+'-impact-temp.wav');new=path.with_name(path.stem+'-other-temp.wav')
 try:
  gain=min(1.6,settings['intensity']/35)
  marble_gain=min(1.25,settings['intensity']/35)
  mix=array.array('f',[0.])* (2*n)
  if marble:
   synth(old,duration,'bounce',[(e['time'],e['strength']) for e in marble],settings['seed'],'Teal glass')
   data=pcm(old)
   for i,v in enumerate(data):mix[i]=v/32768*marble_gain
  other_stats={}
  if others:
   other_stats=render_audio(new,duration,others,settings)
   for i,v in enumerate(pcm(new)):mix[i]+=v/32768
  pairs=trace.get('pairs',[]);active=[];rng=random.Random(settings['seed'])
  for p in pairs:
   rows=p['rows']
   if len(rows)!=frames:raise ValueError('Audio trace length differs from simulation frames')
   env=envelope(rows,fps)
   if max(env,default=0)<.015:continue
   a,b=p['materials'];textures=texture_pair(a,b)
   sources=[]
   for name,w in textures:
    buf=bed(name);speed=min(tone_pair(a,b),(len(buf)-3)/max(1,n/2*1.2));offset=rng.randrange(max(1,len(buf)-math.ceil(n/2*speed*1.2)-2))
    sources.append([buf,w,float(offset),speed])
   # RMS of approved marble rolling layer approximately .034 at full contact.
   pair_gain=marble_gain if key(acoustic_parent(a),acoustic_parent(b))==('glass','wood') and settings['preserve_marble'] else gain
   amplitude=(.20 if key(acoustic_parent(a),acoustic_parent(b))==('glass','wood') else .23)*pair_gain*(.75+.25*settings['exaggeration']/65)
   amplitude*=min(1,1/math.sqrt(max(1,len(pairs)/2)))
   if settings['frequency']=='Major interactions':amplitude*=.8
   for f in range(frames):
    e0=env[f];e1=env[min(frames-1,f+1)]
    if max(e0,e1)<.001:continue
    start=round(f*SR/fps);end=min(n,round((f+1)*SR/fps));pan=max(-.4,min(.4,rows[f][2]));pan1=max(-.4,min(.4,rows[min(frames-1,f+1)][2]))
    for i in range(start,end):
     e=e0+(e1-e0)*(i-start)/max(1,end-start)
     pan_i=pan+(pan1-pan)*(i-start)/max(1,end-start)
     x=0.
     for src in sources:
      buf,w,off,speed=src;index=off%(len(buf)-2);k=int(index);q=index-k
      x+=w*(buf[k]*(1-q)+buf[k+1]*q)/32768
      src[2]=off+.5*speed*(.68+.52*e)
     x*=e**.8*amplitude
     mix[2*i]+=x*(1-pan_i*.35);mix[2*i+1]+=x*(1+pan_i*.35)
   active.append(dict(materials=[a,b],textures=[t[0] for t in textures],active_seconds=round(sum(e>.08 for e in env)/fps,3)))
  peak=max(map(abs,mix),default=0.);scale=min(1,.85/max(peak,1e-9));out=array.array('h');ss=0.
  for i,v in enumerate(mix):
   frame=i//2;fade=min(1,frame/(.01*SR),(n-1-frame)/(.025*SR));u=v*scale*fade;out.append(round(u*32767));ss+=u*u
  if sys.byteorder!='little':out.byteswap()
  with wave.open(str(path),'wb') as w:w.setparams((2,2,SR,0,'NONE','not compressed'));w.writeframes(out.tobytes())
  stats={'peak_dbfs':round(20*math.log10(max(1e-9,peak*scale)),2),'rms_dbfs':round(10*math.log10(max(1e-18,ss/max(1,2*n))),2),'duration':n/SR,'profile':'continuous material contact v2','trace_scope':trace.get('scope','sampled contact'),'source_events':len(events),'marble_impacts':len(marble),'other_events':len(others),'played_impact_cues':len(marble)+other_stats.get('played_count',0),'active_pairs':active,'texture_source':'foley_samples/continuous/DERIVATION.json; recorded spectral envelope approximations','settings':settings}
  if report:Path(report).write_text(json.dumps(stats,indent=2),encoding='utf-8')
  return stats
 finally:
  old.unlink(missing_ok=True);new.unlink(missing_ok=True)
def render_for_trace(path,duration,events,settings,trace_path,report=None):
 trace_path=Path(trace_path)
 if trace_path.exists():
  return render_continuous(path,duration,events,settings,json.loads(trace_path.read_text()),report)
 # Existing jobs lack continuous trace; do not fabricate continuous contact.
 return render_audio(path,duration,events,settings,report)
