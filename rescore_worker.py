import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from jelly_solver import solve
from jelly_audio_telemetry import telemetry
specpath,out=sys.argv[sys.argv.index('--')+1:]
p=json.loads(Path(specpath).read_text())
h,e,a=solve(p['jelly_obstacle'],p['value'],p['fps'],p['frames'])
if a['status']!='PASS':raise RuntimeError('Solver audit failed')
Path(out).write_text(json.dumps(telemetry(h,p['jelly_obstacle'],p['value'],p['fps'],e)))
