"""A complete 12-second project: full-rate audio/preflight, low-resolution motion, rescore."""
import json,subprocess,hashlib,shutil,time
from pathlib import Path
from core import discover
from studio_render import render,rescore
from ultimate_generator import generate
from approval import checks
root=Path(__file__).resolve().parent;out=root/'qa-pipeline';out.mkdir(exist_ok=True);proof=root/'proof'/'ultimate';cfg=dict(discover(),output=str(out))
p=generate('rigid','single drop','glass','oak','12-18 seconds')
start=time.monotonic();pre=render(p,cfg,print,preview=True,device='CPU',audio_only=True)
n=checks(pre);preview=render(p,cfg,print,preview=True,device='CPU',test_profile=(128,4,12));checks(preview.parent)
remix=rescore(preview.parent,dict(p['audio'],intensity=25),cfg)
def hash_video(path):
 return hashlib.sha256(subprocess.check_output([cfg['ffmpeg'],'-v','error','-i',str(path),'-map','0:v','-c','copy','-f','h264','-'])).hexdigest()
h1,h2=hash_video(preview),hash_video(remix);assert h1==h2
shutil.copyfile(preview,proof/'12s-full-length-preview.mp4');shutil.copyfile(remix,proof/'12s-audio-only-remix.mp4')
report=dict(project=p,preflight_reports=n,preflight_fps=60,preview_profile='128×228 12fps 4 samples CPU',preview_result=json.loads((preview.parent/'result.json').read_text()),remix_preserved_video_sha256=h1,remix_video_identical=h1==h2,elapsed_s=round(time.monotonic()-start,2))
(proof/'pipeline-report.json').write_text(json.dumps(report,indent=2))
