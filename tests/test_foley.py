import sys,unittest,tempfile,wave,array,math,shutil,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from jelly_foley import synth_jelly,load_sample,synth_material
BANK=Path(__file__).resolve().parents[1]/"foley_samples"
class FoleyTests(unittest.TestCase):
 def test_gate_and_contact(self):
  fps=24;rows=[]
  for f in range(12):
   # No contact until frame 4, then a press and release.
   area=.13 if 4<=f<9 else 0
   rows.append([.4,[[area,.5 if area else 0.,1.5 if f==4 else 0.,0.,.3]]])
  t=dict(mode='press',softness=100,fps=fps,frames=rows,impacts=[[4/fps,.8]])
  with tempfile.TemporaryDirectory() as tmp:
   a=Path(tmp)/'a.wav';b=Path(tmp)/'b.wav'
   synth_jelly(a,.5,t,17);synth_jelly(b,.5,t,17)
   self.assertEqual(a.read_bytes(),b.read_bytes())
   with wave.open(str(a)) as w:
    self.assertEqual((w.getframerate(),w.getnchannels(),w.getnframes()),(48000,2,24000))
    x=array.array('h',w.readframes(w.getnframes()))
   self.assertEqual(max(map(abs,x[:2*4800])),0)
   self.assertGreater(max(map(abs,x)),1000);self.assertLess(max(map(abs,x)),32767)
 def test_real_sample(self):
  with tempfile.TemporaryDirectory() as tmp:
   shutil.copytree(BANK/"recordings",Path(tmp)/"recordings")
   p=Path(tmp)/'press.wav'
   with wave.open(str(p),'wb') as w:
    w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000)
    w.writeframes(array.array('h',(int(9000*math.sin(i/13)) for i in range(800))).tobytes())
   self.assertEqual(load_sample(tmp,'spread','press')[1],8000)
   t=dict(mode='press',softness=100,fps=24,frames=[[.4,[[0,0,0,0,0],[.12,.5,1,0,.2]]]]*12,impacts=[[.04,.8]])
   a=Path(tmp)/'a.wav';b=Path(tmp)/'b.wav'
   synth_jelly(a,.5,t,17);synth_jelly(b,.5,t,17,tmp)
   self.assertNotEqual(a.read_bytes(),b.read_bytes())
 def test_material_bank(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'sample.wav'
   for category in ('Gelatin','Slime','Rubber','Glass','Metal','Syrup','Water','Brush','Sand'):
    synth_material(p,1,'bounce',[(.1,.8)],17,'Violet glass',BANK,-10,category)
    with wave.open(str(p)) as w:
     x=array.array('h',w.readframes(w.getnframes()))
     self.assertGreater(max(map(abs,x)),0)
     self.assertLessEqual(max(map(abs,x)),8192)
 def test_licenses(self):
  rows=json.loads((BANK/'SOURCES.json').read_text())
  self.assertGreaterEqual(len(rows),35)
  for item in rows:
   self.assertEqual(item['license'],'CC0 1.0')
   self.assertTrue((BANK/'recordings'/item['file']).is_file())
if __name__=='__main__':unittest.main()
