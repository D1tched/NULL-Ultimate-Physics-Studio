import unittest,sys,tempfile,math,struct,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import *
from guided_models import GUIDED,model_vertices,check_vertices,stretch,ring,flow,surface_faces
from physics_audit import sphere_box_penetration,swept_depth,vertical_drop
class Tests(unittest.TestCase):
 def test_examples(self):
  for f in (ROOT/"examples").rglob("*.json"):self.assertIsInstance(read_project(f),dict)
 def test_legacy_partial(self):
  p=validate({"schema":1,"kind":"bounce"})
  self.assertEqual((p["aspect"],p["samples"],p["fluid_resolution"]),("16:9",48,64))
 def test_invalid(self):
  for bad in [{"schema":0},dict(defaults(),values=[float("nan")]),dict(defaults(),values=[10]),dict(defaults(),fluid_solver="UNKNOWN")]:
   with self.assertRaises(ValueError):validate(bad)
 def test_dimensions(self):
  self.assertEqual(dimensions(defaults()),(1080,1920))
  self.assertEqual(dimensions(dict(defaults(),aspect="16:9")),(1920,1080))
 def test_audio(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/"test.wav";synth(p,1,"bounce",[(.2,.8),(.21,.8)],17)
   with wave.open(str(p)) as w:
    self.assertEqual((w.getnframes(),w.getnchannels(),w.getframerate()),(48000,2,48000))
    x=struct.unpack("<"+"h"*96000,w.readframes(48000))
    self.assertEqual(max(map(abs,x[:int(.2*48000)*2])),0)
    self.assertGreater(max(map(abs,x)),2000);self.assertLessEqual(max(map(abs,x)),23200)
 def test_restitution_model(self):
  h=1.56;g=9.81;first=math.sqrt(2*h/g)
  for e in (0,.15,.45,.75,.98,1):
   t=first+g*first*e/g
   z,v,events=vertical_drop(t,h,e)
   self.assertAlmostEqual(z,h*e*e,places=7)
   self.assertGreaterEqual(z,0);self.assertTrue(events)
  self.assertAlmostEqual(vertical_drop(first+.4,h,0)[0],0)
 def test_box_and_sweep(self):
  self.assertAlmostEqual(sphere_box_penetration((1.25,0,0),(1,1,1),.25),0)
  self.assertAlmostEqual(sphere_box_penetration((1.10,0,0),(1,1,1),.25),.15)
  self.assertLess(sphere_box_penetration((1.5,0,0),(1,1,1),.25),0)
  self.assertGreater(swept_depth((-2,0,0),(2,0,0),(1,1,1),.25),.9)
  self.assertLess(swept_depth((-2,1.5,0),(2,1.5,0),(1,1,1),.25),0)
 def test_json_preserve_unknown(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/"test.json";v=dict(defaults(),user_note="do not drop");save_json(p,v)
   self.assertEqual(read_project(p)["user_note"],v["user_note"])
 def test_old_launch_library(self):
  for f in (ROOT/"examples"/"legacy").glob("*.json"):
   p=read_project(f);raw=json.loads(f.read_text())
   for k,v in raw.items():self.assertEqual(p[k],v)
 def test_adaptive_and_comparison_plan(self):
  p=validate(dict(defaults(),values=[0,.5,1],fps=60,seconds=2.4,pacing="Adaptive",color_mode="Progression",final_comparison=True,comparison_speed=.5))
  plan=build_plan(p);self.assertEqual(len(plan),4)
  self.assertLess(plan[0]["frames"],plan[1]["frames"]);self.assertEqual(plan[2]["frames"],144)
  self.assertEqual(plan[-1]["compare_values"],[0,.5,1]);self.assertEqual(plan[-1]["play_speed"],.5)
  self.assertEqual(plan[-1]["frames"],144)
 def test_legacy_fixed_plan(self):
  p=validate({"schema":1,"kind":"bounce","values":[.15,.55,.98],"seconds":2.5,"fps":60})
  self.assertEqual([x["frames"] for x in build_plan(p)],[150]*3)
 def test_unsupported_pacing(self):
  with self.assertRaises(ValueError):validate(dict(defaults(),pacing="Surprise"))
 def test_guided_models(self):
  for kind in GUIDED:
   for val in (0,50,100):
    for i in range(41):
     vs,_=model_vertices(kind,i/20,val,2)
     self.assertLessEqual(check_vertices(kind,vs),1e-6)
 def test_guided_distinct_values(self):
  self.assertNotEqual(ring(1.5,0),ring(1.5,100))
  self.assertGreater(stretch(.5,100)[1],stretch(.5,0)[1])
  self.assertGreater(flow(1,0)[1],flow(1,100)[1])
 def test_stretch_periodic(self):
  self.assertEqual(stretch(0,100),stretch(1,100))
 def test_comparison_duration(self):
  p=validate(dict(defaults(),fps=60,final_comparison=True,comparison_seconds=4))
  self.assertEqual(build_plan(p)[-1]["frames"],240)
 def test_join_pcm(self):
  with tempfile.TemporaryDirectory() as t:
   t=Path(t);a=t/"a.wav";b=t/"b.wav";out=t/"all.wav"
   synth(a,.12,"bounce",[],1);synth(b,.24,"ring_softness",[],2);join_wav([a,b],out)
   with wave.open(str(out)) as w:self.assertEqual(w.getnframes(),17280)
if __name__=="__main__":unittest.main()
