"""Rebuild jelly audio for an existing NULL job without touching its video."""
import json,subprocess,sys,tempfile,uuid,math
from pathlib import Path
from core import ROOT,settings,join_wav
from jelly_foley import synth_jelly
def main():
    raw=sys.argv[1] if len(sys.argv)>1 else input("Paste the existing jelly render job folder path: ")
    job=Path(raw.strip().strip('"'))
    src=job/'NULL-Experiment.mp4'
    if not src.is_file():raise ValueError("Expected the original job folder with NULL-Experiment.mp4 and trial folders.")
    specs=sorted(job.glob('trial-*/spec.json'))
    if not specs:raise ValueError("No saved trial specs, cannot synchronize without them.")
    raw_gain=sys.argv[2] if len(sys.argv)>2 else input("Foley level in dB (Enter = -10, quieter = -14): ")
    gain=float(raw_gain or -10)
    if not math.isfinite(gain) or not -24<=gain<=0:raise ValueError("Choose a level from -24 to 0 dB.")
    cfg=settings();duration=0
    with tempfile.TemporaryDirectory(prefix="null-foley-") as tmp:
        tmp=Path(tmp);wavs=[]
        for i,p in enumerate(specs,1):
            spec=json.loads(p.read_text())
            if spec.get('kind')!='jelly_course':raise ValueError("Rescore supports only jelly_course jobs.")
            length=spec['frames']/spec['fps'];duration+=length
            trace=tmp/f'{i}.json';wav=tmp/f'{i}.wav'
            print(f"Audio-only solve {i}/{len(specs)}",flush=True)
            cached=p.parent/"foley.json"
            c=json.loads(cached.read_text()) if cached.is_file() else {}
            if c.get("fps")==spec["fps"] and c.get("mode")==spec["jelly_obstacle"] and c.get("softness")==spec["value"] and len(c.get("frames",[]))==spec["frames"]:
                trace.write_text(json.dumps(c))
            else:subprocess.run([cfg['blender'],'-b','--factory-startup','--python-exit-code','2','-P',str(ROOT/'rescore_worker.py'),'--',str(p.resolve()),str(trace)],check=True)
            synth_jelly(wav,length,json.loads(trace.read_text()),spec['seed']+i,ROOT/'foley_samples',gain);wavs.append(wav)
        probe=subprocess.run([cfg['ffprobe'],'-v','error','-select_streams','v:0','-show_entries','stream=duration','-of','json',str(src)],check=True,capture_output=True,text=True)
        vd=float(json.loads(probe.stdout)['streams'][0]['duration'])
        if abs(vd-duration)>.06:raise ValueError(f"Video length {vd} doesn't match saved trials {duration}; refusing to misalign audio.")
        joined=tmp/'joined.wav';join_wav(wavs,joined)
        dest=job/f'NULL-Experiment-Foley-{uuid.uuid4().hex[:6]}.mp4'
        subprocess.run([cfg['ffmpeg'],'-n','-i',str(src),'-i',str(joined),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',str(dest)],check=True)
        print(f"New video: {dest}\nOriginal untouched.")
if __name__=='__main__':main()
