import unittest,tempfile,json,wave,sys,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from material_catalog import CATALOG,describe_pair
from scene_schema import MATERIALS,audio_settings,validate
from continuous_audio import render_continuous,texture_pair,envelope
class Unified(unittest.TestCase):
 def test_pair_catalogue(self):
  self.assertEqual(len(CATALOG),66);pairs=[describe_pair(a,b) for a,b in itertools.combinations_with_replacement(CATALOG,2)]
  self.assertEqual(len(pairs),2211)
  for a,b in itertools.product(CATALOG,repeat=2):self.assertTrue(texture_pair(a,b))
 def test_continuous_no_air(self):
  e=envelope([[.7,0,0]]*20+[[0,1,0]]*20+[[.8,0,0]]*20,60)
  self.assertLess(e[30],.001);self.assertGreater(e[10],.6)
 def test_waveform_pairs(self):
  with tempfile.TemporaryDirectory() as d:
   checks=[]
   for i,(a,b) in enumerate([('glass','wood'),('honey','steel'),('gelatin','metal'),('sand','glass'),('brush','metal'),('water','ceramic'),('rubber','metal')]):
    p=Path(d)/f'{i}.wav';trace={'fps':60,'pairs':[{'materials':[a,b],'rows':[[0,1,0]]*12+[[.9,0,0]]*36+[[0,1,0]]*12}]}
    r=render_continuous(p,1,[],audio_settings({'intensity':65}),trace)
    with wave.open(str(p)) as w:self.assertEqual(w.getnframes(),48000)
    self.assertGreater(r['rms_dbfs'],-60);self.assertLess(r['peak_dbfs'],-1)
    checks.append(p.read_bytes())
   self.assertEqual(len(set(checks)),len(checks))
 def test_examples(self):
  for f in (Path(__file__).resolve().parents[1]/'unified_examples').glob('*.json'):validate(json.loads(f.read_text()))
if __name__=='__main__':unittest.main()
