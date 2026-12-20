"""Headless timer, exact plan, naming, and approval integration tests."""
import unittest,sys,tempfile,json
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parent
APP=ROOT.parent
sys.path.insert(0,str(APP))
from auto_final import AutoBatch
from render_titles import video_name,project_title,original_video,shot_title
from ultimate_generator import generate
from scene_schema import validate
import approval,studio
from render_history import History,key
class Test(unittest.TestCase):
 def test_timer(self):
  t=[0.];a=AutoBatch(lambda:t[0]);a.reset(True)
  a.add('a',{'id':'a'});a.add('b',{'id':'b'});self.assertFalse(a.waiting)
  t[0]=10;a.arm();self.assertEqual(a.remaining(),300);t[0]=130;self.assertEqual(a.remaining(),180)
  a.toggle();t[0]=999;self.assertEqual(a.remaining(),180);self.assertFalse(a.due());a.discard('b')
  a.toggle();t[0]=1178;self.assertFalse(a.due());t[0]=1179;self.assertTrue(a.due())
  self.assertEqual(a.take(),[{'id':'a'}]);self.assertFalse(a.enabled);self.assertFalse(a.waiting)
  a.reset(True);a.add('c',{});a.arm();a.reset(False);self.assertEqual(a.take(),[])
 def test_all_names(self):
  entries=json.loads((APP/'projects/index.json').read_text());names=[]
  for e in entries:
   p=validate(json.loads((APP/'projects'/e['path']).read_text()));name=video_name(p)
   self.assertLessEqual(len(name),120);self.assertTrue(name.endswith(' - FINAL.mp4'))
   self.assertTrue(video_name(p,True).endswith(' - PREVIEW.mp4'));names.append(name)
   for s in p['shots']:self.assertTrue(len(shot_title(s))>3)
  self.assertEqual(len(set(names)),500)
  p=generate('brush','sphere','silicone_bristles','steel')
  self.assertIn('Silicone Bristles vs Steel Ball',project_title(p));self.assertIn('Brush Bed',project_title(p))
  p=generate('liquid','pour','water','concrete')
  self.assertIn('Water vs Concrete',project_title(p))
 def test_auto_dispatch(self):
  t=[0.]
  with tempfile.TemporaryDirectory() as d,patch.object(approval,'PATH',Path(d)/'approvals.json'):
   root=Path(d);app=studio.Studio.__new__(studio.Studio)
   app.auto=AutoBatch(lambda:t[0]);app.auto.reset(True);app.busy=False;app.jobs=[];app.history=History(root/'history.json')
   app.update_auto_label=lambda:None;app.refresh=lambda:None;app.persist=lambda:None;app.say=lambda _:None
   started=[];app.next_job=lambda:started.append(True)
   plans=[generate('rigid','single drop',m,'steel') for m in ('glass','copper','aluminium')]
   for i,p in enumerate(plans):
    folder=root/str(i);folder.mkdir();f=folder/'preview.mp4';f.write_bytes(b'fixture')
    a=folder/'preflight.wav';a.write_bytes(b'fixture');(folder/'preflight.json').write_text(json.dumps({'status':'FAIL' if i==1 else 'PASS'}))
    rec=dict(plan=p,device='AUTO',file=str(f),preflight=str(a),revision=key(p,'AUTO'));app.auto.add(key(p,'AUTO'),rec)
   app.auto.discard(key(plans[2],'AUTO'));app.auto.arm()
   t[0]=299;app.check_auto();self.assertEqual(app.jobs,[])
   t[0]=300;app.check_auto();self.assertEqual(len(app.jobs),1);self.assertFalse(app.jobs[0]['preview']);self.assertTrue(started)
   self.assertTrue(approval.approved(plans[0],'AUTO'));self.assertFalse(approval.approved(plans[1],'AUTO'));self.assertFalse(approval.approved(plans[2],'AUTO'))
   self.assertEqual(approval.records()[key(plans[0],'AUTO')]['mode'],'auto-after-countdown')
   app.check_auto();self.assertEqual(len(app.jobs),1)
 def test_wait_for_new_previews(self):
  t=[0.];app=studio.Studio.__new__(studio.Studio);app.auto=AutoBatch(lambda:t[0]);app.auto.reset(True);app.auto.add('a',{'id':'a'});app.auto.arm();app.busy=False;app.jobs=[{'preview':True}]
  app.update_auto_label=lambda:None;started=[];app.next_job=lambda:started.append(True)
  t[0]=300;app.check_auto();self.assertFalse(app.auto.waiting);self.assertTrue(app.auto.items);self.assertTrue(started)
 def test_source_lookup(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);f=p/'Material - FINAL.mp4';f.write_bytes(b'x');(p/'result.json').write_text(json.dumps({'file':str(f)}))
   self.assertEqual(original_video(p),f)
if __name__=='__main__':unittest.main(verbosity=2)
