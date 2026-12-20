import argparse,json
from core import *
from scene_schema import VERSION
from studio_render import render as modular_render
parser=argparse.ArgumentParser(description="NULL Autonomous Physics Studio")
parser.add_argument("project",nargs="?");parser.add_argument("--preview",action="store_true");parser.add_argument("--preflight",action="store_true");parser.add_argument("--audio-only",action="store_true");parser.add_argument("--check",action="store_true");parser.add_argument("--output");parser.add_argument("--blender");parser.add_argument("--device",choices=['AUTO','CPU','OPTIX','EEVEE'],default='AUTO')
a=parser.parse_args();cfg=settings()
if a.output:cfg["output"]=a.output
if a.blender:cfg["blender"]=a.blender
if a.check:print("\n".join(log_check(cfg)))
elif a.project:
 p=json.loads(Path(a.project).read_text(encoding='utf-8-sig'))
 if p.get('format')==VERSION:print(modular_render(p,cfg,preview=a.preview,audio_only=a.audio_only or a.preflight,device=a.device))
 elif a.audio_only:parser.error('Audio-only uses modular rigid scenes; existing specialist render folders support legacy rescore.')
 else:print(render(dict(p,device=a.device),cfg,preview=a.preview,preflight_only=a.preflight))
else:parser.print_help()
