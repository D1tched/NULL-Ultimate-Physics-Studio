import json,tempfile,unittest,sys,wave,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scene_schema import validate,audio_settings,duration
from director import offline,spec,solid
from acoustics import render_audio
class AutonomousTests(unittest.TestCase):
 def test_compile(self):
  p=offline('Compare 3 purple glass balls bouncing on metal for 48 seconds')
  self.assertEqual(duration(p),48);self.assertEqual(len(p['shots']),5)
  self.assertEqual([s['objects'][0]['restitution'] for s in p['shots']],[0,.25,.5,.75,1]);self.assertEqual(p['audio']['intensity'],35);self.assertEqual(p['audio']['exaggeration'],65)
 def test_unsupported(self):
  for q in ['shatter 3 glass balls','magnetic fluid','make a cake']:
   with self.assertRaises(ValueError):offline(q)
 def test_bad_schema(self):
  p=spec('bad',[dict(type='rigid',seconds=1,label='bad',objects=[dict(solid('ball','glass',(0,0,2)),radius=float('nan'))])])
  with self.assertRaises(ValueError):validate(p)
 def test_audio_unique_and_deterministic(self):
  with tempfile.TemporaryDirectory() as t:
   def test(a,b,name):
    p=Path(t)/(name+'.wav');report=p.with_suffix('.json')
    st=render_audio(p,1,[dict(time=.3,a=a,b=b,kind='impact',strength=.9,pan=0)],audio_settings({}),report)
    self.assertLess(st['peak_dbfs'],-10);self.assertGreater(st['peak_dbfs'],-80)
    with wave.open(str(p)) as w:self.assertEqual(w.getnframes(),48000)
    self.assertEqual(len(json.loads(report.read_text())['played_events']),1)
    return hashlib.sha256(p.read_bytes()).hexdigest()
   a=test('glass','wood','a');b=test('rubber','metal','b');c=test('gelatin','metal','c')
   self.assertEqual(len({a,b,c}),3);self.assertEqual(a,test('glass','wood','d'))
 def test_example_projects(self):
  for f in (Path(__file__).resolve().parents[1]/'studio_examples').glob('*.json'):validate(json.loads(f.read_text()))
if __name__=='__main__':unittest.main()
