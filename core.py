"""Project validation, dependency discovery and independent render orchestration."""
import json, os, re, shutil, subprocess, sys, time, uuid, wave, math, random, array
from pathlib import Path
from trial_plan import build_plan
ROOT=Path(__file__).resolve().parent
DATA=Path(os.getenv("LOCALAPPDATA",str(Path.home()/".local/share")))/"NULL Autonomous Studio"
DATA.mkdir(parents=True,exist_ok=True)
PROPERTIES={
"jelly_course":("Jelly softness","%",0,100,[15,40,70,100]*3,"Particle constraint soft body; 4 levels per obstacle"),
"ring_softness":("Ring softness","%",0,100,[0,50,100],"Guided toroidal deformation on a tapered cone; illustrative, not a measured material"),
"stretch":("Stretch compliance","%",0,100,[0,50,100],"Guided cyclic stretch and release; illustrative normalized compliance"),
"stair_flow":("Flow resistance","%",0,100,[0,50,100],"Guided continuous ribbon over steps; illustrative relative flow resistance, not CFD"),
"bounce":("Restitution","ratio",0,1,[.15,.55,.9],"Exact vertical drop: rebound velocity coefficient, fixed drop height"),
"damping":("Damping","ratio",0,1,[.05,.5,.95],"Rigid bodies: linear and angular damping"),
"friction":("Friction","ratio",0,1,[.05,.45,.9],"Bullet rolling contact friction; same slope and initial geometry"),
"gravity":("Gravity","m/s²",-30,30,[1.62,9.81,19.62],"Rigid bodies: gravitational acceleration"),
"density":("Mass","kg",.01,10,[.05,.25,1.0],"Equal-volume rigid bodies; same starting geometry"),
"softness":("Softness","%",0,100,[15,50,85],"Spring mesh: illustrative normalized stiffness"),
"elasticity":("Elasticity","%",0,100,[20,55,90],"Spring response: illustrative normalized elasticity"),
"brushes":("Bristle stiffness","%",0,100,[15,45,85],"Procedural spring response: illustrative brush contact"),
"magnetic":("Attraction","relative",0,100,[10,40,90],"Custom attraction field, not electromagnetic field simulation"),
"viscosity":("Kinematic viscosity","m²/s",.000001,1,[.000001,.0001,.01],"Mantaflow liquid domain, viscosity mapped in SI"),
"surface_tension":("Surface tension","solver value",0,10,[0,.5,5],"Mantaflow surface tension coefficient; proxy cohesion in fallback"),
"fluidity":("Relative fluidity","%",0,100,[10,50,90],"Inverse viscosity mapping; illustrative scale"),
}
SCENES={k:v[0] for k,v in PROPERTIES.items()}
PROFILES={"Draft":(360,24,8,24),"Balanced":(1080,30,32,48),"Smooth 60 FPS":(1080,60,32,48),"Cinematic":(1440,60,80,80),"4K":(2160,60,128,112)}
def defaults(kind="bounce"):
 return {"schema":1,"title":"What if "+PROPERTIES[kind][0].lower()+" changed?","kind":kind,"values":PROPERTIES[kind][4],"seconds":3.0,"fps":30,"height":1080,"aspect":"9:16","samples":32,"fluid_resolution":48,"fluid_solver":"AUTO","device":"AUTO","background":"Warm beige","material":"Teal glass","sound":True,"show_hook":True,"seed":17,"pacing":"Fixed","color_mode":"Selected","final_comparison":False,"comparison_speed":1.0,"comparison_seconds":0.0,"foley_gain_db":-10,"foley_material":"Auto"}
def validate(p):
 if not isinstance(p,dict) or p.get("schema")!=1 or p.get("kind") not in PROPERTIES: raise ValueError("Not a NULL Physics Lab project: unsupported schema or solver.")
 d=defaults(p["kind"]);d.update({"aspect":"16:9","samples":48,"fluid_resolution":64});d.update(p);k=d["kind"];_,_,lo,hi,_,_=PROPERTIES[k]
 d["title"]=str(d["title"]).strip()[:150]
 if not d["title"]:raise ValueError("Enter a title.")
 if not isinstance(d["values"],list) or not 1<=len(d["values"])<=12:raise ValueError("Enter 1–12 trial values.")
 d["values"]=[float(v) for v in d["values"]]
 if k=="jelly_course" and len(d["values"]) not in (3,12):raise ValueError("Jelly course requires 12 values (4 per obstacle), or 3 values for preview.")
 if any(not math.isfinite(v) or not lo<=v<=hi for v in d["values"]):raise ValueError(f"Values must be between {lo} and {hi}.")
 if d["fps"] not in (8,12,24,30,60) or d["height"] not in (240,360,540,720,1080,1440,2160) or d["aspect"] not in ("16:9","9:16"):raise ValueError("Invalid output settings.")
 d["seconds"]=float(d["seconds"])
 if not math.isfinite(d["seconds"]) or not .5<=d["seconds"]<=20:raise ValueError("Trial duration must be 0.5–20 sec.")
 d["samples"]=int(d["samples"]);d["fluid_resolution"]=int(d["fluid_resolution"]);d["seed"]=int(d["seed"])
 if not 1<=d["samples"]<=512 or not 16<=d["fluid_resolution"]<=160:raise ValueError("Samples or fluid resolution outside safe supported range.")
 if d["fluid_solver"] not in ("AUTO","MANTAFLOW","PARTICLE"):raise ValueError("Invalid fluid solver.")
 if d["device"] not in ("AUTO","CPU","OPTIX","EEVEE"):raise ValueError("Invalid render device.")
 if d["background"] not in ("Warm beige","Light grey","Off-white","Charcoal","Muted blue") or d["material"] not in ("Teal glass","Violet glass","Amber glass","Brushed metal","Matte silicone"):raise ValueError("Invalid material or backdrop.")
 if d["pacing"] not in ("Fixed","Adaptive") or d["color_mode"] not in ("Selected","Progression"):raise ValueError("Invalid comparison style.")
 d["comparison_speed"]=float(d["comparison_speed"])
 if d["comparison_speed"] not in (.5,1.0):raise ValueError("Comparison speed must be 0.5 or 1.")
 d["final_comparison"]=bool(d["final_comparison"])
 d["comparison_seconds"]=float(d["comparison_seconds"])
 if not math.isfinite(d["comparison_seconds"]) or not 0<=d["comparison_seconds"]<=20 or 0<d["comparison_seconds"]<.5:raise ValueError("Final duration: 0 (inherit) or 0.5–20 seconds.")
 d["foley_gain_db"]=float(d["foley_gain_db"])
 if not math.isfinite(d["foley_gain_db"]) or not -24<=d["foley_gain_db"]<=0:raise ValueError("Foley level must be between -24 and 0 dB")
 if d["foley_material"] not in ("Auto","Gelatin","Slime","Rubber","Glass","Metal","Syrup","Water","Brush","Sand"):raise ValueError("Invalid Foley material")
 from scene_schema import audio_settings
 d["studio_audio"]=audio_settings(d.get("studio_audio"))
 if k=="brushes":
  d["brush_shape"]=d.get("brush_shape","pad")
  d["bristle_material"]=d.get("bristle_material","nylon_bristles")
  if d["bristle_material"] not in ("nylon_bristles","silicone_bristles"):raise ValueError("Unsupported bristle material")
  if d["brush_shape"] not in ("pad","sphere","cylinder"):raise ValueError("Brush shape must be pad, sphere or cylinder")
  d["bristle_count"]=int(d.get("bristle_count",192));d["bristle_length"]=float(d.get("bristle_length",.42));d["brush_rpm"]=float(d.get("brush_rpm",10))
  if not 48<=d["bristle_count"]<=480 or not .15<=d["bristle_length"]<=.52 or not -50<=d["brush_rpm"]<=50:raise ValueError("Brush parameter out of supported bounds")
 d["sound"]=bool(d["sound"]);d["show_hook"]=bool(d["show_hook"])
 return d
def dimensions(p):
 h=p["height"]
 return (round(h*16/9/2)*2,h) if p["aspect"]=="16:9" else (h,round(h*16/9/2)*2)
def read_project(path):return validate(json.loads(Path(path).read_text(encoding="utf-8")))
def save_json(path,data):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix(path.suffix+".tmp");tmp.write_text(json.dumps(data,indent=2),encoding="utf-8");tmp.replace(path)
def discover():
 b=shutil.which("blender")
 if not b and os.name=="nt":
  paths=list((Path(os.getenv("ProgramFiles","C:/Program Files"))/"Blender Foundation").glob("Blender */blender.exe"));b=str(sorted(paths,reverse=True)[0]) if paths else ""
 return {"blender":b or "blender","ffmpeg":shutil.which("ffmpeg") or "ffmpeg","ffprobe":shutil.which("ffprobe") or "ffprobe","output":str(DATA/"renders")}
def settings():
 d=discover()
 try:d.update(json.loads((DATA/"settings.json").read_text()))
 except (OSError,ValueError):
  for folder in ("NULL Jelly Lab ASMR","NULL Jelly Lab Foley","NULL Jelly Lab","NULL Satisfying Physics Studio 12","NULL Satisfying Physics Studio 11.1","NULL Satisfying Physics Studio 11","NULL Physics Lab 10"):
   try:
    old=json.loads((DATA.parent/folder/"settings.json").read_text(encoding="utf-8"))
    d.update({k:str(old[k]) for k in ("blender","ffmpeg","ffprobe") if old.get(k)})
    break
   except (OSError,ValueError,TypeError):pass
 return d
def log_check(cfg):
 lines=[]
 for name in ("blender","ffmpeg","ffprobe"):
  try:
   r=subprocess.run([cfg[name],"--version" if name=="blender" else "-version"],capture_output=True,text=True,timeout=15)
   lines.append(f"{name}: {'OK' if r.returncode==0 else 'FAILED'}  {(r.stdout or r.stderr).splitlines()[0]}")
  except Exception as e:lines.append(f"{name}: MISSING  {e}")
 return lines
def run_process(cmd,emit,cancel):
 flags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0
 p=subprocess.Popen([str(x) for x in cmd],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",creationflags=flags)
 import threading,queue
 q=queue.Queue()
 def reader():
  for ln in p.stdout:q.put(ln.rstrip())
  q.put(None)
 threading.Thread(target=reader,daemon=True).start()
 try:
  while True:
   if cancel():
    p.terminate()
    try:p.wait(4)
    except subprocess.TimeoutExpired:p.kill();p.wait()
    raise InterruptedError("Cancelled; frames kept.")
   try:ln=q.get(timeout=.15)
   except queue.Empty:continue
   if ln is None:break
   if ln.startswith("NULL ") or "Error:" in ln or "Traceback" in ln or "RuntimeError:" in ln:emit(ln)
   with open(cmd.log,"a",encoding="utf-8") if hasattr(cmd,"log") else _null() as f:
    if f:f.write(ln+"\n")
  if p.wait()!=0:raise RuntimeError(f"Process failed ({p.returncode}): {cmd[0]}")
 finally:
  if p.poll() is None:p.kill()
class _null:
 def __enter__(self):return None
 def __exit__(self,*a):pass
class Command(list):pass
def command(args,log):
 c=Command(args);c.log=log;return c
def synth(path,duration,kind,events,seed,material=None):
 """Original stereo Foley from measured impact timestamps (or illustrative cues).
 No voice/music. Normalize non-silent synth to -3 dBFS peak with saturation."""
 sr=48000;n=max(1,round(sr*duration));a=array.array("f",[0])*n;b=array.array("f",[0])*n;rng=random.Random(seed)
 # Consolidate simultaneous contacts so they do not overload the mix.
 cues=[]
 for t,amp in sorted(events):
  if not (math.isfinite(t) and math.isfinite(amp)) or t<0 or t>=duration:continue
  if cues and t-cues[-1][0]<.036:
   cues[-1]=(cues[-1][0],min(1.3,cues[-1][1]+amp*.32))
  else:cues.append((t,min(1.3,max(.10,amp))))
 hard=kind in ("bounce","magnetic","friction","gravity","density","damping")
 for t,amp in cues:
  start=round(t*sr);length=min(n-start,int((.27 if hard else .18)*sr));f0=(1180+rng.uniform(-55,55)) if hard else 105 if kind=="ring_softness" else 145
  if material=="Brushed metal":f0*=1.34
  elif material=="Matte silicone":f0*=.40
  elif kind=="ring_softness" and material and "glass" in material:f0=440+rng.uniform(-25,25)
  pan=rng.uniform(-.24,.24)
  for i in range(length):
   u=i/sr;attack=min(1,u/.0008);noise=rng.uniform(-1,1)
   x=amp*attack*(.44*math.sin(2*math.pi*f0*u)*math.exp(-u*19)+.20*math.sin(2*math.pi*f0*2.13*u)*math.exp(-u*36)+.10*math.sin(2*math.pi*f0*3.71*u)*math.exp(-u*63)+.16*noise*math.exp(-u*140)+.14*math.sin(2*math.pi*130*u)*math.exp(-u*34))
   a[start+i]+=x*(1-pan);b[start+i]+=x*(1+pan)
 if kind in ("viscosity","fluidity","surface_tension","brushes","stair_flow","stretch"):
  v=0
  for i in range(n):
   v=.94*v+.06*rng.uniform(-1,1);x=.22*v*max(0,min(1,i/(.15*sr),(n-i)/(.2*sr)));a[i]+=x;b[i]+=x*.93
 peak=max(max(map(abs,a)),max(map(abs,b)),1e-9);gain=min(3.0,.708/peak)
 pcm=array.array("h")
 for x,y in zip(a,b):pcm.extend((int(max(-1,min(1,x*gain))*32767),int(max(-1,min(1,y*gain))*32767)))
 if sys.byteorder!="little":pcm.byteswap()
 with wave.open(str(path),"wb") as w:w.setnchannels(2);w.setsampwidth(2);w.setframerate(sr);w.writeframes(pcm.tobytes())
def join_wav(paths,destination):
 # Combine exact sample counts before a single AAC encode, avoiding padding between trials.
 with wave.open(str(destination),"wb") as dest:
  dest.setnchannels(2);dest.setsampwidth(2);dest.setframerate(48000)
  for path in paths:
   with wave.open(str(path),"rb") as src:
    if (src.getnchannels(),src.getsampwidth(),src.getframerate())!=(2,2,48000):raise ValueError("Invalid trial PCM")
    while True:
     pcm=src.readframes(65536)
     if not pcm:break
     dest.writeframesraw(pcm)
def render_project(p,preview=False):
 p=validate(p)
 if preview and p["kind"]=="jelly_course":p=dict(p,height=240,fps=24,samples=8,seconds=4.0,values=[p["values"][3],p["values"][7],p["values"][11]] if len(p["values"])==12 else p["values"])
 elif preview:p=dict(p,height=360,fps=24,samples=8,fluid_resolution=24,comparison_seconds=min(3,p["comparison_seconds"]),seconds=min(3,p["seconds"]),values=([p["values"][0],p["values"][-1]] if len(p["values"])>1 else p["values"]))
 return p
def render(p,cfg,emit=print,cancel=lambda:False,preview=False,preflight_only=False,audio_only=False):
 p=render_project(p,preview and not audio_only)
 job=Path(cfg["output"])/(re.sub(r"[^a-zA-Z0-9_-]+","-",p["title"]).strip("-")[:48]+"-"+uuid.uuid4().hex[:8]);job.mkdir(parents=True)
 save_json(job/"project.json",p);log=job/"render.log";start=time.monotonic();clips=[];plan=build_plan(p);total=sum(x["frames"] for x in plan);done=0
 emit(f"NULL JOB {job}")
 if not preflight_only:emit(f"NULL ETA TOTAL {total}")
 for i,trial_plan in enumerate(plan,1):
  value=trial_plan["value"];frames=trial_plan["frames"]
  if cancel():raise InterruptedError("Cancelled.")
  trial=job/f"trial-{i:02d}";trial.mkdir();spec=dict(p,**trial_plan,trial=i,output=str(trial.resolve()),preflight_only=preflight_only,audio_only=audio_only);save_json(trial/"spec.json",spec)
  emit(f"NULL TRIAL {i}/{len(plan)} | {value:g} | {frames} frames | offset {done} / {total}")
  cmd=command([cfg["blender"],"-b","--factory-startup","--python-exit-code","2","-P",str(ROOT/"blender_worker.py"),"--",str(trial/"spec.json")],log)
  def progress(line):
   emit(line)
   m=re.fullmatch(r"NULL FRAME (\d+)/(\d+)",line)
   if m and not preflight_only:emit(f"NULL ETA FRAME {done+int(m[1])}")
  try:run_process(cmd,progress,cancel)
  except RuntimeError:
   if p["kind"] not in ("viscosity","fluidity","surface_tension") or p["fluid_solver"]!="AUTO":
    report=trial/"preflight.json"
    if report.exists():
     saved=json.loads(report.read_text())
     if saved.get("status")=="FAIL":raise RuntimeError(f"Collision audit failed. Report: {report}\n"+str(saved.get("violations",[])[:1]))
    raise RuntimeError(f"Blender failed. See {log}")
   emit("NULL FLUID native bake failed. Retrying with labelled particle-fluid approximation. See render.log.")
   if not preflight_only:emit(f"NULL ETA FRAME {done}")
   spec["fluid_solver"]="PARTICLE";save_json(trial/"spec.json",spec)
   for old in trial.glob("frame-*.png"):old.unlink()
   for name in ("preflight.json","solver.json","events.json"):
    (trial/name).unlink(missing_ok=True)
   run_process(cmd,progress,cancel)
  done+=frames
  if preflight_only:continue
  if not audio_only and not all((trial/f"frame-{j:05d}.png").exists() for j in range(1,frames+1)):raise RuntimeError(f"Missing frames; inspect {log}")
  ev=json.loads((trial/"events.json").read_text()) if (trial/"events.json").exists() else []
  settings_audio=dict(p["studio_audio"],seed=p["studio_audio"]["seed"]+i)
  if not p["sound"] or not settings_audio["enabled"]:
   synth(trial/"audio.wav",frames/p["fps"],"silent",[],p["seed"]+i,p["material"])
  elif p["kind"]=="bounce" and settings_audio["preserve_marble"]:
   # Original v12 sound path untouched, including original seed and peak normalization.
   synth(trial/"audio.wav",frames/p["fps"],"bounce",ev,p["seed"]+i,p["material"])
   save_json(trial/"audio_plan.json",{"profile":"Original marble v12","source_events":len(ev)})
  else:
   from acoustics import render_audio,legacy_cues
   trace=trial/"foley.json"
   if p["kind"]=="jelly_course" and not trace.exists():raise RuntimeError("Missing jelly contact trace")
   data=json.loads(trace.read_text()) if p["kind"]=="jelly_course" else None
   typed=legacy_cues(spec,ev,data)
   save_json(trial/"audio_events.json",typed)
   emit(f"NULL FOLEY | {len(typed)} material-pair events")
   from continuous_audio import render_for_trace
   render_for_trace(trial/"audio.wav",frames/p["fps"],typed,settings_audio,trial/"continuous_contacts.json",trial/"audio_plan.json")
  if audio_only:continue
  clip=trial/"clip.mp4"
  cmd=[cfg["ffmpeg"],"-hide_banner","-y","-framerate",str(p["fps"]),"-i",str(trial/"frame-%05d.png"),"-c:v","libx264","-preset","fast","-crf","18","-pix_fmt","yuv420p","-movflags","+faststart",str(clip)]
  run_process(command(cmd,log),emit,cancel);clips.append(clip)
 if preflight_only:
  emit(f"NULL PREFLIGHT REPORT {job}")
  return job
 if audio_only:
  join_wav(sorted(job.glob("trial-*/audio.wav")),job/"joined-audio.wav");return job
 listing=job/"concat.txt";listing.write_text("".join("file '"+str(c.relative_to(job)).replace(os.sep,"/")+"'\n" for c in clips),encoding="utf-8")
 final=job/"NULL-Experiment.mp4"
 join_wav([c.parent/"audio.wav" for c in clips],job/"joined-audio.wav")
 run_process(command([cfg["ffmpeg"],"-hide_banner","-y","-f","concat","-safe","0","-i",str(listing),"-i",str(job/"joined-audio.wav"),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","160k","-movflags","+faststart",str(final)],log),emit,cancel)
 probe=subprocess.run([cfg["ffprobe"],"-v","error","-select_streams","v:0","-show_entries","stream=width,height,avg_frame_rate","-of","json",str(final)],capture_output=True,text=True,check=True)
 if not json.loads(probe.stdout).get("streams"):raise RuntimeError("FFprobe did not verify a video stream.")
 solvers=[json.loads((c.parent/"solver.json").read_text()) if (c.parent/"solver.json").exists() else {"solver":"unknown"} for c in clips]
 save_json(job/"result.json",{"file":str(final),"solvers":solvers,"probe":json.loads(probe.stdout),"elapsed":time.monotonic()-start,"preview":preview,"preflight":[json.loads((c.parent/"preflight.json").read_text()) for c in clips]})
 emit(f"NULL DONE {final} | {time.monotonic()-start:.1f}s")
 return final
