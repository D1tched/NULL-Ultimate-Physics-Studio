"""Create a standard 1080p landscape compilation from finished clips, without Blender."""
import json,subprocess,tempfile,uuid
from pathlib import Path
from core import command,run_process
def compile_clips(files,destination,cfg,emit=print,cancel=lambda:False,duration_bounds=None):
 files=[Path(x).resolve() for x in files];dest=Path(destination).resolve()
 if not 2<=len(files)<=80 or len(set(files))!=len(files):raise ValueError('Select 2–80 distinct clips.')
 if dest in files or dest.exists():raise ValueError('Choose a new destination; originals are never overwritten.')
 if not dest.parent.is_dir():raise ValueError('Destination folder missing')
 with tempfile.TemporaryDirectory(prefix='null-compilation-',dir=dest.parent) as d:
  root=Path(d);log=root/'ffmpeg.log';parts=[];total=0.
  if duration_bounds:
   lengths=[float(json.loads(subprocess.check_output([cfg['ffprobe'],'-v','error','-show_entries','format=duration','-of','json',str(src)],text=True))['format']['duration']) for src in files]
   if not duration_bounds[0]<=sum(lengths)<=duration_bounds[1]:raise ValueError(f'Choose clips totalling {duration_bounds[0]/60:g}–{duration_bounds[1]/60:g} minutes; selected {sum(lengths)/60:.2f} minutes.')
  for i,src in enumerate(files):
   if cancel():raise InterruptedError('Cancelled')
   probe=json.loads(subprocess.check_output([cfg['ffprobe'],'-v','error','-show_entries','stream=codec_type,duration:format=duration','-of','json',str(src)],text=True))
   length=float(probe['format']['duration'])
   if not any(s['codec_type']=='video' for s in probe['streams']) or not 0<length<=600:raise ValueError('Invalid source video: '+str(src))
   total+=length
   if total>900:raise ValueError('Maximum compilation length 15 minutes')
   target=root/f'{i:03d}.mp4';args=[cfg['ffmpeg'],'-v','error','-y','-i',str(src)]
   if not any(s['codec_type']=='audio' for s in probe['streams']):
    args+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-map','0:v:0','-map','1:a:0']
   else:args+=['-map','0:v:0','-map','0:a:0']
   args+=['-t',str(length),'-vf','scale=1920:1080:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0x141414,setsar=1,fps=60','-af','aresample=48000,apad','-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-ac','2',str(target)]
   emit(f'Compilation clip {i+1}/{len(files)}');run_process(command(args,log),emit,cancel);parts.append(target)
  listing=root/'concat.txt';listing.write_text(''.join("file '"+p.name+"'\n" for p in parts),encoding='utf-8')
  temp=root/'final.mp4';run_process(command([cfg['ffmpeg'],'-v','error','-y','-f','concat','-safe','0','-i',str(listing),'-c','copy','-movflags','+faststart',str(temp)],log),emit,cancel)
  p=json.loads(subprocess.check_output([cfg['ffprobe'],'-v','error','-show_entries','stream=codec_type,width,height,avg_frame_rate:format=duration','-of','json',str(temp)],text=True))
  if abs(float(p['format']['duration'])-total)>.15*len(files):raise ValueError('Compilation duration check failed')
  if {s['codec_type'] for s in p['streams']}!={'audio','video'}:raise ValueError('Missing compilation stream')
  if dest.exists():raise FileExistsError(dest)
  temp.replace(dest);return dest
