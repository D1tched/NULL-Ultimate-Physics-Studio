"""Headless interaction test using a Tk widget double; actual project JSON validation."""
import importlib.util, sys, unittest, tempfile, json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parent
APP=ROOT.parent
sys.path.insert(0,str(APP))
spec=importlib.util.spec_from_file_location('patched_generator',APP/'generator_ui.py')
ui=importlib.util.module_from_spec(spec);spec.loader.exec_module(ui)
from render_history import History,key,queued_states
import approval
from ultimate_generator import generate
class Var:
 def __init__(self,value=''): self.v=value;self.callbacks=[]
 def get(self):return self.v
 def set(self,v):
  self.v=v
  for cb in self.callbacks:cb()
 def trace_add(self,_,cb):self.callbacks.append(cb)
class Widget:
 all=[]
 def __init__(self,*a,**kw):
  self.kw=kw;self.rows={};self.binds={};self.focused='';self.vars=kw.get('textvariable');Widget.all.append(self)
 def __getattr__(self,n):return lambda *a,**kw:None
 def config(self,**kw):self.kw.update(kw)
 def insert(self,*a,**kw):self.rows[kw['iid']]=kw
 def delete(self,*ids):
  for i in ids:self.rows.pop(i,None)
  self.focused=''
 def get_children(self):return tuple(self.rows)
 def yview(self):return (0.,1.)
 def exists(self,i):return i in self.rows
 def item(self,i,**kw):self.rows[i].update(kw)
 def bind(self,e,fn):self.binds[e]=fn
 def focus(self,i=None):
  if i is not None:self.focused=i
  return self.focused
 def identify_row(self,y):return y
 def identify_column(self,x):return x
class Test(unittest.TestCase):
 def test_project_selection(self):
  Widget.all=[]
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  app=SimpleNamespace(r=None,jobs=[],device=Var('AUTO'),persist=lambda:None,refresh=lambda:None,history=History(Path(temp.name)/'history.json'),active_job=None,queue_revision=0)
  widgets=['Frame','Notebook','Combobox','Entry','Treeview','Scrollbar','Label','Button']
  with patch.multiple(ui.ttk,**{k:Widget for k in widgets}),patch.multiple(ui.tk,Toplevel=Widget,PhotoImage=Widget,StringVar=Var),patch.multiple(ui.messagebox,showinfo=lambda *a,**kw:None,showwarning=lambda *a,**kw:None,showerror=lambda *a,**kw:self.fail(str(a)),askyesno=lambda *a,**kw:True):
   ui.open_generator(app)
   tree=next(w for w in Widget.all if w.rows)
   family=next(w.vars for w in Widget.all if w.vars and w.vars.get()=='All families')
   button=lambda name:next(w.kw['command'] for w in Widget.all if w.kw.get('text')==name)
   click=lambda iid:tree.binds['<Button-1>'](SimpleNamespace(y=iid,x='#0'))
   self.assertEqual(len(tree.rows),500)
   click('1');click('2');click('2')
   family.set('liquid')
   self.assertNotIn('1',tree.rows)
   first=next(iter(tree.rows));click(first)
   family.set('All families')
   button('Queue checked previews')()
   self.assertEqual(len(app.jobs),2)
   self.assertTrue(all(j['preview'] for j in app.jobs))
   self.assertTrue(app.jobs[0]['plan']['title'].startswith('001'))
   button('Queue checked previews')()
   self.assertEqual(len(app.jobs),2)
   family.set('liquid');button('Check all shown')()
   self.assertEqual(len(tree.rows),60)
   family.set('All families');button('Clear all checks')()
   button('Queue checked previews')()
   self.assertEqual(len(app.jobs),2)
   family.set('liquid');button('Check all shown')();button('Queue checked previews')()
   self.assertEqual(len(app.jobs),61) # one liquid already queued, no duplicate
 def test_history_and_revision(self):
  with tempfile.TemporaryDirectory() as d,patch.object(approval,'PATH',Path(d)/'approvals.json'):
   root=Path(d);p=generate('rigid','single drop','glass','steel');b=generate('brush','sphere','silicone_bristles','steel');dev='AUTO'
   h=History(root/'history.json');preview=root/'preview.mp4';preflight=root/'preflight.wav';final=root/'final.mp4'
   for f in (preview,preflight,final):f.write_bytes(b'fixture')
   rec=dict(file=str(preview),preflight=str(preflight),plan=p,device=dev)
   self.assertEqual(h.state(p,dev),('—','—'))
   h.record(p,dev,'preview',rec)
   self.assertEqual(h.state(p,dev),('✓ Ready','—'))
   self.assertFalse(approval.approved(p,dev))
   approval.register(p,dev,preview,preflight)
   self.assertEqual(h.state(p,dev),('✓ Approved','—'))
   h.record(p,dev,'final',final)
   h=History(root/'history.json')
   self.assertEqual(h.state(p,dev),('✓ Approved','✓ Done'))
   self.assertEqual(h.state(p,'CPU'),('—','—'))
   self.assertEqual(h.state(b,dev),('—','—'))
   job=dict(plan=p,device=dev,preview=False)
   self.assertEqual(h.state(p,dev,queued_states([job],job))[1],'Running')
   final.unlink();self.assertEqual(h.state(p,dev)[1],'—')
   preview.unlink();self.assertEqual(h.state(p,dev)[0],'—')
   h.record(b,dev,'preview_error','collision failure')
   self.assertEqual(h.state(b,dev),('Failed','—'))
   # Non-brush fingerprint unchanged, brush fingerprint intentionally changed.
   import hashlib
   old=lambda plan:hashlib.sha256(json.dumps(dict(plan=plan,device=dev,revision='physics-refinement-2026-12-21'),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
   self.assertEqual(key(p,dev),old(p));self.assertNotEqual(key(b,dev),old(b))
 def test_import_existing(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);p=generate('rigid','single drop','glass','steel');dev='AUTO';pv=root/'12-18 seconds'/'Previews'/'old';pv.mkdir(parents=True)
   video=pv/'video.mp4';video.write_bytes(b'fixture');audio=pv/'audio.wav';audio.write_bytes(b'fixture');(pv/'preflight.json').write_text('{"status":"PASS"}')
   (pv/'ultimate-preview.json').write_text(json.dumps(dict(plan=p,device=dev,file=str(video),preflight=str(audio))))
   f=root/'12-18 seconds'/'Final'/'old';f.mkdir(parents=True);v=f/'video.mp4';v.write_bytes(b'fixture')
   (f/'scene.json').write_text(json.dumps(p));(f/'result.json').write_text(json.dumps(dict(file=str(v),preview=False)));(f/'shot-01').mkdir();(f/'shot-01'/'spec.json').write_text(json.dumps(dict(device=dev)))
   h=History(root/'history.json');self.assertEqual(h.import_existing(root),2);self.assertTrue(h.preview(p,dev));self.assertTrue(h.final(p,dev))
   self.assertEqual(h.import_existing(root),0)
 def test_poll_completion(self):
  import studio,queue,time
  with tempfile.TemporaryDirectory() as d,patch.object(studio,'ULT_DATA',Path(d)),patch.object(studio,'open_file',lambda _:None):
   root=Path(d);p=generate('rigid','single drop','glass','steel');app=studio.Studio.__new__(studio.Studio)
   app.history=History(root/'history.json');app.jobs=[];app.batch_done={True:0,False:0};app.batch_failed=0;app.queue_revision=0;app.messages=queue.Queue()
   app.r=Widget();app.out=Widget();app.status=Widget();app.eta=Widget();app.progress=Widget();app.recent_status=Widget();app.say=lambda _:None;app.persist=lambda:None;app.refresh=lambda:None
   app.running_queue=False;app.busy=False;app.start_time=time.monotonic()
   for preview in (True,False):
    j=dict(plan=p,device='AUTO',preview=preview);app.jobs.append(j);app.active_job=j
    f=root/('preview.mp4' if preview else 'final.mp4');f.write_bytes(b'fixture')
    a=root/'preflight.wav';a.write_bytes(b'fixture')
    rec=dict(file=str(f),plan=p,device='AUTO',preflight=str(a),revision=key(p,'AUTO'))
    app.messages.put(('result',('preview',rec) if preview else ('file',str(f))))
    app.messages.put(('done',None));app.poll()
    self.assertEqual(app.batch_done[preview],1)
    self.assertEqual(app.jobs,[])
   self.assertEqual(app.history.state(p,'AUTO'),('✓ Ready','✓ Done'))
if __name__=='__main__':unittest.main(verbosity=2)
