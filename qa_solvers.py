"""Full-rate representative numerical tests for the lab models (not all projects)."""
from lab_schema import RECIPES,MATS,validate_lab
from lab_solver import solve
from concurrent.futures import ProcessPoolExecutor
import json,time
from pathlib import Path
def job(t):
 f,r,m,v,seconds=t;start=time.monotonic()
 try:
  p=validate_lab(dict(family=f,recipe=r,material=m,fixture='steel',level=v))
  a=solve(p,60,60*seconds);return dict(family=f,recipe=r,material=m,level=v,seconds=seconds,elapsed=round(time.monotonic()-start,2),**a['report'])
 except Exception as e:return dict(family=f,recipe=r,material=m,level=v,seconds=seconds,status='FAIL',error=str(e))
if __name__=='__main__':
 tests=[]
 for f,rs in RECIPES.items():
  for idx,r in enumerate(rs):
   m=MATS[f][idx%len(MATS[f])]
   if f=='mixed':m='cotton' if r=='drape' else 'rubber' if r=='sphere press' else 'honey' if r=='channel' else 'dry_sand'
   tests.append((f,r,m,[15,55,90][idx%3],4 if idx==0 else 2))
 results=[]
 with ProcessPoolExecutor(max_workers=3) as pool:
  for result in pool.map(job,tests):
   results.append(result);print(result,flush=True);Path('proof/ultimate/solver-report.json').write_text(json.dumps(results,indent=2))
