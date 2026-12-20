"""Project-level orchestration. No network access while rendering."""
import subprocess,json,time,uuid,re,math,os,wave,shutil
from pathlib import Path
from core import ROOT,settings,save_json,run_process,command,join_wav,render as legacy_render,validate as legacy_validate
from scene_schema import validate,duration
from trial_plan import build_plan
from acoustics import render_audio
from continuous_audio import render_for_trace
from render_profiles import MODES,profile_samples
from render_titles import video_name,original_video
def run(cmd,log,emit,cancel):
 run_process(command([str(x) for x in cmd],log),emit,cancel)
def worker_for(s):
 if s['type']=='lab' and (s['family']=='liquid' or s['family']=='mixed' and s['material'] in ('water','honey')):
  return 'fluid_worker.py'
 return 'lab_worker.py' if s['type']=='lab' else 'scene_worker.py'
def render(plan,cfg,emit=print,cancel=lambda:False,preview=False,device='AUTO',audio_only=False,test_profile=None):
 p=validate(plan);job=Path(cfg['output'])/(re.sub(r'[^a-zA-Z0-9_-]+','-',p['title'])[:48]+'-'+uuid.uuid4().hex[:8]);job.mkdir(parents=True)
 log=job/'render.log';save_json(job/'scene.json',p);start=time.monotonic()
 # Preview preserves scene timing. Use lower resolution/sampling, not frame-skipping simulation timing.
 short,samples=(360,8) if preview else {'Draft':(540,16),'Balanced':(1080,32),'High':(1080,64),**{m:(1080,64) for m in MODES}}[p['quality']]
 fps=p['fps']
 if test_profile:short,samples,fps=test_profile
 width,height=(short,round(short*16/9/2)*2) if p['aspect']=='9:16' else (round(short*16/9/2)*2,short)
 clips=[];wavs=[];manifest=[];emit('NULL JOB '+str(job))
 total=sum(sum(t["frames"] for t in build_plan(dict(s["experiment"],fps=fps,seconds=s["seconds"],final_comparison=False))) if s["type"]=="experiment" else max(1,round(s["seconds"]*fps)) for s in p["shots"])
 offset=0
 if not audio_only:emit(f"NULL ETA TOTAL {total}")
 for i,s in enumerate(p['shots'],1):
  if cancel():raise InterruptedError('Cancelled.')
  folder=job/f'shot-{i:02d}';folder.mkdir()
  mode=p['quality'] if not preview and not test_profile and p['quality'] in MODES else None
  shot_samples=profile_samples(mode,s) if mode else samples
  optimized=mode in MODES[:2]
  emit(f'NULL QUALITY {mode or p["quality"]}: {shot_samples} samples')
  emit(f'NULL SHOT {i}/{len(p["shots"])} | {s["label"]}')
  if s['type']=='experiment':
   ex=dict(s['experiment'],height=short,fps=fps,samples=shot_samples,optimization=mode if optimized else None,seconds=s['seconds'],device=device,aspect=p['aspect'],background=p['background'],studio_audio=p['audio'],sound=p['audio']['enabled'])
   # Legacy plan stays in its original solver and is not mixed with unrelated objects.
   ex['final_comparison']=False
   def specialist_emit(line):
    if line.startswith("NULL ETA TOTAL "):return
    if line.startswith("NULL ETA FRAME "):emit(f"NULL ETA FRAME {offset+int(line.split()[-1])}")
    else:emit(line)
   res=legacy_render(ex,dict(cfg,output=str(folder/'specialist')),specialist_emit,cancel,False,audio_only=audio_only)
   offset+=sum(t["frames"] for t in build_plan(ex))
   if audio_only:
    wavs.append(res/'joined-audio.wav');continue
   wav=res.parent/'joined-audio.wav';v=folder/'video.mp4'
   run([cfg['ffmpeg'],'-v','error','-y','-i',res,'-map','0:v:0','-c:v','copy',v],log,emit,cancel)
   clips.append(v);wavs.append(wav)
   for t in sorted(res.parent.glob('trial-*')):
    spec=json.loads((t/'spec.json').read_text());trace=t/'audio_events.json'
    manifest.append(dict(type='legacy',path=str(t.relative_to(job)),seconds=spec['frames']/spec['fps'],event_file=str(trace.relative_to(job)) if trace.exists() else None,original_marble=spec['kind']=='bounce',spec=str((t/'spec.json').relative_to(job))))
  else:
   frames=max(1,round(s['seconds']*fps));length=frames/fps
   spec=dict(shot=s,output=str(folder.resolve()),frames=frames,fps=fps,width=width,height=height,aspect=p['aspect'],background=p['background'],samples=shot_samples,optimization=mode if optimized else None,device=device,audio_only=audio_only)
   save_json(folder/'spec.json',spec)
   def shot_emit(line):
    emit(line)
    m=re.fullmatch(r"NULL FRAME (\d+)/(\d+)",line)
    if m and not audio_only:emit(f"NULL ETA FRAME {offset+int(m[1])}")
   try:run([cfg['blender'],'-b',*(['-t','4'] if os.name!='nt' else []),'--factory-startup','--python-exit-code','2','-P',ROOT/worker_for(s),'--',folder/'spec.json'],log,shot_emit,cancel)
   except RuntimeError as e:
    report=folder/'preflight.json'
    if report.exists():
     audit=json.loads(report.read_text())
     if audit['status']=='FAIL':raise RuntimeError('Collision preflight rejected shot: '+str(audit['violations'][:2])+' | '+str(report)) from e
    if worker_for(s)=='fluid_worker.py':raise RuntimeError('Native liquid bake/render failed. No particle proxy was used. See '+str(log)) from e
    raise RuntimeError('Blender worker failed. See '+str(log)) from e
   events=json.loads((folder/'audio_events.json').read_text());wav=folder/'audio.wav';a=dict(p['audio'],seed=p['audio']['seed']+i)
   render_for_trace(wav,length,events if a['enabled'] else [],a,folder/'continuous_contacts.json',folder/'audio_plan.json');wavs.append(wav)
   manifest.append(dict(type=s['type'],path=str(folder.relative_to(job)),seconds=length,event_file=str((folder/'audio_events.json').relative_to(job)),original_marble=False))
   if not audio_only:
    if not all((folder/f'frame-{f:05d}.png').exists() for f in range(1,frames+1)):raise RuntimeError('Missing modular shot frames.')
    v=folder/'video.mp4';run([cfg['ffmpeg'],'-v','error','-y','-framerate',fps,'-i',folder/'frame-%05d.png','-c:v','libx264','-preset','fast','-crf',18,'-pix_fmt','yuv420p',v],log,emit,cancel);clips.append(v)
   offset+=frames
 save_json(job/'audio_manifest.json',manifest);join_wav(wavs,job/'joined-audio.wav')
 if audio_only:return job
 # All shot clips use the same H.264 settings and dimensions. Remux without second lossy encode.
 listfile=job/'concat.txt';listfile.write_text(''.join("file '"+str(c.relative_to(job)).replace(os.sep,'/')+"'\n" for c in clips),encoding='utf-8')
 final=job/video_name(p,preview);run([cfg['ffmpeg'],'-v','error','-y','-f','concat','-safe','0','-i',listfile,'-i',job/'joined-audio.wav','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',final],log,emit,cancel)
 probe=json.loads(subprocess.check_output([cfg['ffprobe'],'-v','error','-show_entries','stream=codec_type,width,height,avg_frame_rate:format=duration','-of','json',str(final)],text=True))
 if {x['codec_type'] for x in probe['streams']}!={'video','audio'}:raise RuntimeError('Final stream verification failed')
 vs=next(x for x in probe['streams'] if x['codec_type']=='video')
 if (vs['width'],vs['height'])!=(width,height):raise RuntimeError('Final resolution mismatch')
 num,den=map(int,vs['avg_frame_rate'].split('/'))
 if not den or abs(num/den-fps)>.04:raise RuntimeError('Final frame-rate mismatch')
 expected=sum(x['seconds'] for x in manifest)
 if abs(float(probe['format']['duration'])-expected)>.12:raise RuntimeError('Final duration mismatch')
 from approval import fingerprint
 save_json(job/'result.json',dict(revision=fingerprint(p,device),file=str(final),elapsed=round(time.monotonic()-start,2),probe=probe,preview=preview,device=device));emit('NULL DONE '+str(final));return final
def rescore(job,settings_audio,cfg,emit=print,cancel=lambda:False):
 from scene_schema import audio_settings
 from core import synth
 job=Path(job);a=audio_settings(settings_audio);manifest=json.loads((job/'audio_manifest.json').read_text())
 source=original_video(job)
 if not source.is_file():raise ValueError('No original video in this job.')
 folder=job/('audio-variation-'+uuid.uuid4().hex[:8]);folder.mkdir();wavs=[]
 for i,e in enumerate(manifest,1):
  if cancel():raise InterruptedError('Cancelled.')
  p=folder/f'{i:03d}.wav'
  if not a['enabled']:render_audio(p,e['seconds'],[],a)
  elif e.get('original_marble') and a['preserve_marble']:
   old=job/e['path']/'audio.wav'
   if not old.exists():raise ValueError('Original marble sound cache missing')
   shutil.copyfile(old,p)
  else:
   if e.get('event_file'):ev=json.loads((job/e['event_file']).read_text())
   elif e.get('spec'):
    from acoustics import legacy_cues
    s=json.loads((job/e['spec']).read_text());old=json.loads((job/e['path']/'events.json').read_text());ev=legacy_cues(s,old)
   else:raise ValueError('Contact trace missing')
   trace_path=job/e['path']/'continuous_contacts.json'
   spec_path=job/e['path']/'spec.json'
   # Older modular jobs contain sampled events with missed rebounds. Recompute
   # only contact telemetry at original resolution-independent timing, no PNGs.
   if e['type']=='rigid' and spec_path.is_file():
    scratch=folder/f'telemetry-{i:03d}';scratch.mkdir()
    spec=json.loads(spec_path.read_text());spec.update(output=str(scratch.resolve()),audio_only=True)
    save_json(scratch/'spec.json',spec)
    run([cfg['blender'],'-b',*(['-t','4'] if os.name!='nt' else []),'--factory-startup','--python-exit-code','2','-P',ROOT/worker_for(spec['shot']),'--',scratch/'spec.json'],folder/'log.txt',emit,cancel)
    ev=json.loads((scratch/'audio_events.json').read_text());trace_path=scratch/'continuous_contacts.json'
   render_for_trace(p,e['seconds'],ev,dict(a,seed=a['seed']+i),trace_path,folder/f'{i:03d}.json')
  wavs.append(p)
 join_wav(wavs,folder/'mix.wav');dest=folder/(source.stem+' - Audio Remix.mp4')
 run([cfg['ffmpeg'],'-v','error','-y','-i',source,'-i',folder/'mix.wav','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',dest],folder/'log.txt',emit,cancel);return dest
