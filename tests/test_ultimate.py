import unittest,json,math,tempfile
from pathlib import Path
from collections import Counter
from unittest.mock import patch
from scene_schema import validate,duration,VERSION
from ultimate_generator import ROOT,FAMILIES,signature,generate,FORMATS,descending
from approval import approved,register,checks,format_folder
from core import defaults
class Ultimate(unittest.TestCase):
 def test_all_projects(self):
  index=json.loads((ROOT/'projects'/'index.json').read_text());self.assertEqual(len(index),500)
  self.assertEqual(Counter(r['family'] for r in index),Counter(FAMILIES))
  sigs=set()
  standard=[0,25,50,75,100]
  for r in index:
   p=validate(json.loads((ROOT/'projects'/r['path']).read_text()))
   self.assertEqual((p['fps'],p['aspect'],p['quality']),(60,'9:16','Intelligent Quality'))
   self.assertEqual(duration(p),r['duration']);self.assertEqual(format_folder(p),r['path'].split('/')[0])
   levels=[]
   for shot in p['shots']:
    if shot['type']=='experiment':levels.extend(shot['experiment']['values'])
    elif shot['type']=='lab':levels.append(shot['level'])
    else:
     vals={o['restitution']*100 for o in shot['objects'] if o['motion']=='dynamic'};self.assertEqual(len(vals),1);levels.extend(vals)
   self.assertEqual(levels,(standard[::-1] if descending(r["family"],p["shots"][0].get("material")) else standard)*round(r["duration"]/12))
   sig=signature(p);self.assertEqual(sig,r['signature']);self.assertNotIn(sig,sigs);sigs.add(sig)
  self.assertEqual(len(list((ROOT/'projects').rglob('*.json'))),501)
 def test_generation(self):
  p=generate('cloth','drape','cotton','steel','30-45 seconds')
  self.assertEqual(duration(p),36);self.assertEqual(len(p['shots']),15);self.assertEqual(len({s['recipe'] for s in p['shots']}),3)
  with self.assertRaises(ValueError):generate('mixed','drape','honey','steel')
  with self.assertRaises(ValueError):generate('brush','sphere','rubber','steel')
 def test_gate(self):
  with tempfile.TemporaryDirectory() as d,patch('approval.PATH',Path(d)/'approval.json'):
   p=generate('rigid','single drop','glass','oak')
   v=Path(d)/'preview.mp4';a=Path(d)/'audio.wav';v.touch();a.touch()
   self.assertFalse(approved(p,'AUTO'));register(p,'AUTO',v,a);self.assertTrue(approved(p,'AUTO'));self.assertFalse(approved(p,'CPU'))
   q=dict(p,fps=30);self.assertFalse(approved(q,'AUTO'))
   a.unlink();self.assertFalse(approved(p,'AUTO'))
 def test_checks(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'preflight.json'
   with self.assertRaises(RuntimeError):checks(d)
   p.write_text('{"status":"PASS"}');self.assertEqual(checks(d),1)
   p.write_text('{"status":"FAIL"}')
   with self.assertRaises(RuntimeError):checks(d)
 def test_pair_definitions(self):
  data=json.loads((ROOT/'material-pairs.json').read_text());self.assertEqual(len(data),2211)
  self.assertEqual(len({tuple(sorted((x['a'],x['b']))) for x in data}),2211)
 def test_old_examples(self):
  from core import validate as old
  for file in (ROOT/'examples').glob('*.json'):old(json.loads(file.read_text()))
  for file in (ROOT/'unified_examples').glob('*.json'):validate(json.loads(file.read_text()))
