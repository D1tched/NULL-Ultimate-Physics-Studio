"""Local studio. Tkinter only, no additional Python downloads."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import threading,queue,json,time,sys,os,subprocess,shutil
from pathlib import Path
from core import ROOT,DATA,settings,save_json,log_check,validate as old_validate,render as legacy_render
from scene_schema import validate,duration,VERSION
from director import offline,ollama
from studio_render import render,rescore
from asset_library import import_sample
from acoustics import BASE
from render_profiles import MODES,profile_samples
from approval import approved,register,checks,format_folder,ULT_DATA
from generator_ui import open_generator
from render_history import History,key,exists
from auto_final import AutoBatch
from render_titles import project_title,name_legacy_result
from ui_theme import BG,PANEL,FG,MUTED,ACC,SELECT,SELECT_FG,apply_theme,stripe_tree
def open_file(p):
 if os.name=='nt':os.startfile(str(p))
 elif sys.platform=='darwin':subprocess.Popen(['open',str(p)])
 else:subprocess.Popen(['xdg-open',str(p)])
def clock(seconds):
 seconds=max(0,round(seconds));h,r=divmod(seconds,3600);m,s=divmod(r,60)
 return f'{h}h {m:02d}m {s:02d}s' if h else f'{m}m {s:02d}s'
class Studio:
 def __init__(self,root):
  self.r=root;self.cfg=settings();
  try:self.cfg.update(json.loads((ULT_DATA/'settings.json').read_text()))
  except (OSError,ValueError):pass
  self.messages=queue.Queue();self.busy=False;self.cancel=threading.Event();self.jobs=[];self.active_job=None;self.running_queue=False;self.last=None;self.origin=None;self.preview_record=None;self.history=History();self.batch_done={True:0,False:0};self.batch_failed=0;self.queue_revision=0;self.auto=AutoBatch();self.auto_mode=tk.BooleanVar(master=root,value=False)
  root.title('NULL / Ultimate Physics Studio');root.geometry('1280x820');root.minsize(800,600);root.configure(bg=BG)
  apply_theme(root)
  head=ttk.Frame(root,padding=16);head.pack(fill='x');ttk.Label(head,text='NULL / ULTIMATE',font=('Segoe UI',21,'bold'),foreground=ACC).pack(side='left')
  for name,fn in [('Generator / library',lambda:open_generator(self)),('Settings',self.settings),('Materials',self.materials),('Dependencies',self.check),('Import Foley',self.assets),('Legacy studio',lambda:subprocess.Popen([sys.executable,str(ROOT/'app.py')]))]:ttk.Button(head,text=name,command=fn,style='Accent.TButton' if name=='Generator / library' else 'TButton').pack(side='right',padx=3)
  panes=ttk.Panedwindow(root,orient='horizontal');panes.pack(fill='both',expand=True,padx=16,pady=(0,12));left=ttk.Frame(panes,padding=10);right=ttk.Frame(panes,padding=10);panes.add(left,weight=3);panes.add(right,weight=2)
  ttk.Label(left,text='Describe an experiment',font=('Segoe UI',14,'bold')).pack(anchor='w')
  self.prompt=tk.Text(left,height=4,wrap='word',bg=PANEL,fg=FG,insertbackground=FG,relief='flat',font=('Segoe UI',11));self.prompt.pack(fill='x',pady=8);self.prompt.insert('1.0','Compare 3 purple glass balls bouncing on metal for 48 seconds')
  row=ttk.Frame(left);row.pack(fill='x');self.mode=tk.StringVar(value='Offline');ttk.Combobox(row,textvariable=self.mode,values=['Offline','Local Ollama'],state='readonly',width=15).pack(side='left');self.model=tk.StringVar(value='qwen2.5:3b');ttk.Entry(row,textvariable=self.model,width=18).pack(side='left',padx=5);ttk.Button(row,text='Build scene',command=self.compile).pack(side='right')
  ttk.Label(left,text='Review and edit project',font=('Segoe UI',14,'bold')).pack(anchor='w',pady=(14,5))
  ed=ttk.Frame(left);ed.pack(fill='both',expand=True);self.editor=tk.Text(ed,wrap='none',bg=PANEL,fg=FG,insertbackground=FG,font=('Consolas',10),undo=True,relief='flat');scroll=ttk.Scrollbar(ed,command=self.editor.yview);self.editor.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');self.editor.pack(fill='both',expand=True)
  row=ttk.Frame(left);row.pack(fill='x',pady=6)
  for name,fn in [('Open JSON',self.load),('Save JSON',self.save),('Validate',self.validate_ui),('Example',self.example)]:ttk.Button(row,text=name,command=fn).pack(side='left',padx=2)
  profile=ttk.Frame(left);profile.pack(fill='x',pady=3);self.fps=tk.StringVar(value='60');self.quality=tk.StringVar(value='Balanced');self.aspect=tk.StringVar(value='9:16')
  for label,var,vals in [('FPS',self.fps,['12','24','30','60']),('Quality',self.quality,['Draft','Balanced','High',*MODES]),('Aspect',self.aspect,['9:16','16:9'])]:
   ttk.Label(profile,text=label).pack(side='left');ttk.Combobox(profile,textvariable=var,values=vals,state='readonly',width=20 if label=='Quality' else 5).pack(side='left',padx=4)
  aud=ttk.Frame(left);aud.pack(fill='x',pady=3);self.vol=tk.DoubleVar(value=35);self.ex=tk.DoubleVar(value=65);self.freq=tk.StringVar(value='Balanced')
  for name,var in [('Intensity',self.vol),('Exaggeration',self.ex)]:
   ttk.Label(aud,text=name).pack(side='left');ttk.Spinbox(aud,from_=0,to=100,textvariable=var,width=4).pack(side='left',padx=3)
  ttk.Combobox(aud,textvariable=self.freq,values=['Major interactions','Balanced','Full simulation'],state='readonly',width=18).pack(side='left',padx=3)
  row=ttk.Frame(left);row.pack(fill='x',pady=6)
  for name,fn in [('Queue preview',lambda:self.enqueue(True)),('Queue full render',lambda:self.enqueue(False)),('Test audio',self.audio_test)]:ttk.Button(row,text=name,command=fn).pack(side='left',padx=3)
  self.device=tk.StringVar(value='AUTO');ttk.Combobox(row,textvariable=self.device,values=['AUTO','OPTIX','CPU','EEVEE'],state='readonly',width=8).pack(side='right')
  ttk.Label(right,text='Render queue',font=('Segoe UI',14,'bold')).pack(anchor='w');self.list=tk.Listbox(right,height=8,bg=PANEL,fg=FG,selectbackground=SELECT,selectforeground=SELECT_FG,relief='flat',font=('Segoe UI',10));self.list.pack(fill='x',pady=8)
  self.batch_status=ttk.Label(right,text='Preview 0/0 | Final 0/0',foreground=ACC,wraplength=420);self.batch_status.pack(fill='x')
  self.recent_status=ttk.Label(right,text='Completed outputs appear in Generator / library',wraplength=420,foreground=ACC);self.recent_status.pack(fill='x',pady=(0,5))
  row=ttk.Frame(right);row.pack(fill='x')
  for t,fn in [('Start queue',self.start),('Batch previews',self.batch),('Remove',self.remove),('Cancel',self.stop)]:ttk.Button(row,text=t,command=fn).pack(side='left',padx=2)
  auto_row=ttk.Frame(right);auto_row.pack(fill='x',pady=(4,0))
  ttk.Checkbutton(auto_row,text='Auto-final after 5 min (opt in)',variable=self.auto_mode,command=self.change_auto).pack(side='left')
  ttk.Button(auto_row,text='Review / skip',command=self.auto_review).pack(side='right')
  auto_row=ttk.Frame(right);auto_row.pack(fill='x',pady=(2,4))
  self.auto_label=ttk.Label(auto_row,text='Auto-final off',foreground=ACC);self.auto_label.pack(side='left',fill='x',expand=True)
  self.auto_pause=ttk.Button(auto_row,text='Pause',command=self.toggle_auto_timer);self.auto_pause.pack(side='right',padx=2)
  ttk.Button(auto_row,text='Cancel timer',command=self.cancel_auto).pack(side='right',padx=2)
  self.progress=ttk.Progressbar(right,mode='indeterminate');self.progress.pack(fill='x',pady=8);self.status=ttk.Label(right,text='Ready',wraplength=390);self.status.pack(fill='x')
  self.eta=ttk.Label(right,text='ETA: —',wraplength=390,foreground=ACC);self.eta.pack(fill='x',pady=(3,0))
  ttk.Label(right,text='Review output',font=('Segoe UI',14,'bold')).pack(anchor='w',pady=(12,4));self.out=ttk.Label(right,text='No completed render',wraplength=390);self.out.pack(fill='x')
  row=ttk.Frame(right);row.pack(fill='x',pady=4)
  for t,fn in [('Play',self.play),('Folder',self.folder),('Export MP4',self.export)]:ttk.Button(row,text=t,command=fn).pack(side='left',padx=2)
  ttk.Button(right,text='Open saved preview',command=self.open_preview).pack(fill='x',pady=3)
  ttk.Button(right,text='Completed projects / review previews',command=lambda:open_generator(self,'Preview ready')).pack(fill='x',pady=3)
  ttk.Button(right,text='Approve reviewed preview + queue full render',command=self.approve_preview).pack(fill='x',pady=5)
  ttk.Button(right,text='Remix last render (no video rerender)',command=self.remix).pack(fill='x',pady=5)
  ttk.Button(right,text='Build long-form compilation',command=self.compilation).pack(fill='x',pady=3)
  ttk.Label(right,text='Activity',foreground=MUTED).pack(anchor='w');self.log=tk.Text(right,height=10,bg=PANEL,fg=FG,wrap='word',relief='flat',font=('Consolas',9),state='disabled');self.log.pack(fill='both',expand=True)
  self.example();self.restore()
  try:
   n=self.history.import_existing(self.cfg['output'])
   if n:self.say(f'Recovered {n} existing completed output(s).')
  except Exception as e:self.say('History recovery: '+str(e))
  try:
   rec=json.loads((ULT_DATA/'last-preview.json').read_text())
   if Path(rec['file']).is_file():
    self.preview_record=rec;self.last=Path(rec['file']);self.origin=self.last.parent;self.out.config(text=rec['file'])
  except (OSError,ValueError,KeyError):pass
  root.after(100,self.poll);root.protocol('WM_DELETE_WINDOW',self.close)
 def say(self,s):self.log.configure(state='normal');self.log.insert('end',str(s)+'\n');self.log.see('end');self.log.configure(state='disabled')
 def set_plan(self,p):
  self.editor.delete('1.0','end');self.editor.insert('1.0',json.dumps(p,indent=2));a=p.get('audio',p.get('studio_audio',{}));self.vol.set(a.get('intensity',35));self.ex.set(a.get('exaggeration',65));self.freq.set(a.get('frequency','Balanced'));self.fps.set(str(p.get('fps',60)));self.quality.set(p.get('quality',p.get('optimization') or 'Balanced'));self.aspect.set(p.get('aspect','9:16'))
 def plan(self):
  p=json.loads(self.editor.get('1.0','end'));a=dict(p.get('audio',p.get('studio_audio',{})),intensity=self.vol.get(),exaggeration=self.ex.get(),frequency=self.freq.get())
  if p.get('format')==VERSION:p.update(audio=a,fps=int(self.fps.get()),quality=self.quality.get(),aspect=self.aspect.get());return validate(p)
  p['studio_audio']=a
  if self.quality.get() in MODES:
   mode=self.quality.get();p['samples']=profile_samples(mode,dict(type='experiment',experiment=p));p['optimization']=mode if mode in MODES[:2] else None
  p['fps']=int(self.fps.get());p['aspect']=self.aspect.get();return old_validate(p)
 def example(self):self.set_plan(json.loads((ROOT/'unified_examples'/'05-Marble-30s-Approved-Style.json').read_text()))
 def load(self):
  p=filedialog.askopenfilename(filetypes=[('JSON projects','*.json')])
  if p:
   try:self.set_plan(json.loads(Path(p).read_text(encoding='utf-8-sig')));self.validate_ui()
   except Exception as e:messagebox.showerror('Open',str(e))
 def save(self):
  try:
   p=self.plan();f=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('JSON','*.json')],initialfile='experiment.json')
   if f:save_json(f,p)
  except Exception as e:messagebox.showerror('Save',str(e))
 def validate_ui(self):
  try:
   p=self.plan();s=duration(p) if p.get('format')==VERSION else p['seconds']*len(p['values']);self.say(f'Valid project | planned {s:.1f} s');self.status.config(text=f'Valid project · {s:.1f} s')
  except Exception as e:messagebox.showerror('Validation',str(e))
 def thread(self,fn):
  if self.busy:messagebox.showinfo('Busy','Wait for the current task.');return
  self.busy=True;self.cancel.clear();self.start_time=time.monotonic();self.eta_total=0;self.eta_frames=0;self.eta_last=None;self.eta.config(text="Elapsed: 0s | ETA: waiting for render");self.progress.configure(mode="indeterminate",value=0);self.progress.start(10)
  def work():
   try:self.messages.put(('result',fn()))
   except Exception as e:self.messages.put(('error',str(e)))
   finally:self.messages.put(('done',None))
  threading.Thread(target=work,daemon=True).start()
 def compile(self):
  prompt=self.prompt.get('1.0','end').strip();mode=self.mode.get();model=self.model.get()
  self.thread(lambda:('plan',ollama(prompt,model) if mode=='Local Ollama' else offline(prompt)))
 def check(self):
  cfg=dict(self.cfg);self.thread(lambda:('text','\n'.join(log_check(cfg))))
 def settings(self):
  w=tk.Toplevel(self.r);w.title('Dependency paths');w.configure(bg=BG);w.geometry('760x280');vars={}
  for k in ('blender','ffmpeg','ffprobe','output'):
   row=ttk.Frame(w,padding=8);row.pack(fill='x');ttk.Label(row,text=k,width=12).pack(side='left');v=tk.StringVar(value=self.cfg[k]);vars[k]=v;ttk.Entry(row,textvariable=v).pack(side='left',fill='x',expand=True)
   def browse(v=v,k=k):
    path=filedialog.askdirectory() if k=='output' else filedialog.askopenfilename()
    if path:v.set(path)
   ttk.Button(row,text='Browse',command=browse).pack(side='right')
  def save():
   self.cfg={k:v.get().strip() for k,v in vars.items()};save_json(ULT_DATA/'settings.json',self.cfg);w.destroy()
  ttk.Button(w,text='Save settings',command=save).pack(pady=8)
 def materials(self):
  from material_catalog import CATALOG
  w=tk.Toplevel(self.r);w.title('Material catalogue · 66 presets');w.configure(bg=BG);w.geometry('760x580')
  from lab_schema import MATS
  pairtop=ttk.Frame(w,padding=8);pairtop.pack(fill='x')
  a,b=tk.StringVar(value='glass'),tk.StringVar(value='oak')
  for v in (a,b):ttk.Combobox(pairtop,textvariable=v,values=list(CATALOG),state='readonly',width=19).pack(side='left',padx=3)
  def describe():
   records=json.loads((ROOT/'material-pairs.json').read_text());key=sorted([a.get(),b.get()])
   p=next(x for x in records if sorted([x['a'],x['b']])==key)
   messagebox.showinfo('Material pair',p['status']+'\nAudio: '+', '.join(p['audio_parents'])+'\nCatalogue recipes: '+(', '.join(p.get('catalogue_experiments',[])) or 'None'),parent=w)
  ttk.Button(pairtop,text='Inspect pair',command=describe).pack(side='left',padx=5)
  tree=ttk.Treeview(w,columns=('family','coverage'),show='tree headings')
  tree.heading('#0',text='Material');tree.heading('family',text='Family');tree.heading('coverage',text='Physics coverage')
  tree.column('#0',width=155);tree.column('family',width=120);tree.column('coverage',width=420)
  sb=ttk.Scrollbar(w,orient='vertical',command=tree.yview);tree.configure(yscrollcommand=sb.set);sb.pack(side='right',fill='y');tree.pack(fill='both',expand=True)
  stripe_tree(tree)
  for i,(name,p) in enumerate(CATALOG.items()):tree.insert('','end',text=name,tags=('odd' if i%2 else 'even',),values=(p['family'],p['coverage']+' | '+', '.join(f for f,ms in MATS.items() if name in ms)))
 def compilation(self):
  if self.busy:messagebox.showinfo('Busy','Wait for the current task.');return
  files=filedialog.askopenfilenames(filetypes=[('Finished videos','*.mp4')])
  if not files:return
  files=list(files);w=tk.Toplevel(self.r);w.title('Compilation order');w.configure(bg=BG);w.geometry('650x400');w.transient(self.r);w.grab_set()
  ttk.Label(w,text='Select a clip and move it up or down. Output: landscape 1080p / 60 FPS.').pack(pady=10)
  lb=tk.Listbox(w,bg=PANEL,fg=FG,selectbackground=SELECT,selectforeground=SELECT_FG);lb.pack(fill='both',expand=True,padx=12)
  def refresh(i=0):
   lb.delete(0,'end')
   for f in files:lb.insert('end',Path(f).parent.name+' / '+Path(f).name)
   lb.selection_set(i)
  def move(delta):
   if not lb.curselection():return
   i=lb.curselection()[0];j=i+delta
   if 0<=j<len(files):files[i],files[j]=files[j],files[i];refresh(j)
  refresh();row=ttk.Frame(w);row.pack(pady=8)
  ttk.Button(row,text='Move up',command=lambda:move(-1)).pack(side='left',padx=3)
  ttk.Button(row,text='Move down',command=lambda:move(1)).pack(side='left',padx=3)
  def go():
   folder=Path(self.cfg['output'])/'4-10 minute compilations';folder.mkdir(parents=True,exist_ok=True)
   dest=filedialog.asksaveasfilename(parent=w,defaultextension='.mp4',initialdir=str(folder),initialfile='Render-Theory-Compilation.mp4',filetypes=[('MP4','*.mp4')])
   if not dest:return
   from compilation import compile_clips
   cfg=dict(self.cfg);ordered=list(files);w.destroy()
   self.thread(lambda:('file',str(compile_clips(ordered,dest,cfg,lambda s:self.messages.put(('log',s)),self.cancel.is_set,duration_bounds=(240,600)))))
  ttk.Button(row,text='Create compilation',command=go).pack(side='left',padx=3)
 def assets(self):
  w=tk.Toplevel(self.r);w.title('Import licensed material-pair Foley');w.configure(bg=BG);w.geometry('650x400');entries={}
  fields=[('file',''),('material A','glass'),('material B','wood'),('action','impact'),('license','Own recording'),('source / permission',''),('author','')]
  for key,value in fields:
   row=ttk.Frame(w,padding=5);row.pack(fill='x');ttk.Label(row,text=key,width=20).pack(side='left');v=tk.StringVar(value=value);entries[key]=v
   options=list(BASE) if key.startswith('material') else ['impact','roll'] if key=='action' else ['Own recording','CC0','CC BY','Commercial permission'] if key=='license' else None
   (ttk.Combobox(row,textvariable=v,values=options,state='readonly') if options else ttk.Entry(row,textvariable=v)).pack(side='left',fill='x',expand=True)
   if key=='file':
    ttk.Button(row,text='Browse',command=lambda v=v:v.set(filedialog.askopenfilename() or v.get())).pack(side='right')
  def submit():
   a=[entries[k].get() for k,_ in fields];cfg=self.cfg['ffmpeg'];w.destroy();self.thread(lambda:('text',str(import_sample(*a,cfg))))
  ttk.Button(w,text='Register reusable audio',command=submit).pack(pady=8)
 def audio_test(self):
  try:
   p=self.plan();cfg=dict(self.cfg);device=self.device.get()
   emit=lambda s:self.messages.put(('log',s))
   if p.get('format')!=VERSION:
    self.thread(lambda:('audio',str(legacy_render(dict(p,device=device),cfg,emit,self.cancel.is_set,audio_only=True)/'joined-audio.wav')))
   else:self.thread(lambda:('audio',str(render(p,cfg,emit,self.cancel.is_set,True,device,audio_only=True)/'joined-audio.wav')))
  except Exception as e:messagebox.showerror('Audio test',str(e))
 def enqueue(self,preview):
  try:
   p=self.plan();device=self.device.get()
   if not preview and not approved(p,device):raise ValueError('Run and review a full-length preview first. Any edits require a new preview.')
   self.jobs.append(dict(plan=p,preview=preview,device=device));self.refresh();self.persist()
  except Exception as e:messagebox.showerror('Queue',str(e))
 def batch(self):
  files=filedialog.askopenfilenames(filetypes=[('JSON projects','*.json')]);added=[];errors=[]
  for f in files:
   try:
    p=json.loads(Path(f).read_text(encoding='utf-8-sig'))
    if p.get('format')==VERSION:
     p['quality']=self.quality.get();p=validate(p)
    else:
     p=old_validate(p)
     if self.quality.get() in MODES:
      mode=self.quality.get();p['samples']=profile_samples(mode,dict(type='experiment',experiment=p));p['optimization']=mode if mode in MODES[:2] else None
    added.append(dict(plan=p,preview=True,device=self.device.get()))
   except Exception as e:errors.append(Path(f).name+': '+str(e))
  self.jobs.extend(added);self.persist();self.refresh()
  if errors:messagebox.showwarning('Skipped invalid projects','\n'.join(errors))
 def refresh(self):
  self.queue_revision+=1
  self.list.delete(0,'end')
  for j in self.jobs:self.list.insert('end',('Running · ' if j is self.active_job else 'Preview · ' if j['preview'] else 'Final · ')+j['plan']['title'])
  counts={k:sum(bool(j['preview'])==k for j in self.jobs) for k in (True,False)}
  self.batch_status.config(text=f"Previews {self.batch_done[True]}/{self.batch_done[True]+counts[True]}  |  Finals {self.batch_done[False]}/{self.batch_done[False]+counts[False]}"+(f" | Failed attempts {self.batch_failed}" if self.batch_failed else ''))
 def persist(self):save_json(ULT_DATA/'queue.json',self.jobs)
 def restore(self):
  try:
   path=ULT_DATA/'queue.json'
   self.jobs=json.loads((path if path.exists() else DATA/'queue.json').read_text())
   for j in self.jobs:
    if not j.get('preview') and not approved(j['plan'],j['device']):j['preview']=True
   self.refresh()
  except Exception:pass
 def remove(self):
  if self.list.curselection():
   i=self.list.curselection()[0]
   if self.jobs[i] is self.active_job:return
   self.jobs.pop(i);self.refresh();self.persist()
 def start(self):
  if self.busy:return
  if self.auto.waiting:return messagebox.showinfo('Auto-final','Use Pause / Resume or Cancel timer to control the review countdown.')
  if not self.jobs:messagebox.showinfo('Queue','Add a preview or full render first.');return
  if not getattr(self,'batch_paused',False):
   self.batch_done={True:0,False:0};self.batch_failed=0;self.auto.reset(self.auto_mode.get())
  elif not self.auto_mode.get():self.auto.reset(False)
  elif not self.auto.enabled:self.auto.reset(True)
  self.batch_paused=False;self.running_queue=True;self.next_job()
 def next_job(self):
  if self.auto.enabled:
   first=next((i for i,j in enumerate(self.jobs) if j['preview']),None)
   if first is not None:
    self.jobs.insert(0,self.jobs.pop(first))
   elif self.auto.items:
    if not self.auto.waiting:
     self.auto.arm();self.status.config(text='Previews complete. Auto-final review countdown.');self.say('Auto-final: 5-minute review window. Pause or skip any candidate before expiry.');self.update_auto_label()
    return
   else:self.auto.reset(False)
  if not self.jobs:
   self.running_queue=False;self.batch_paused=False;self.status.config(text='Batch complete: all queued jobs finished');self.say('All queued jobs finished. Review completed previews in the library.');self.refresh();return
  j=self.jobs[0];p=j['plan']
  if not j['preview'] and not approved(p,j['device']):
   j['preview']=True;self.say('Unapproved full render converted to preview.')
  self.active_job=j;self.refresh();self.persist();cfg=dict(self.cfg);cfg['output']=str(Path(cfg['output'])/format_folder(p)/('Previews' if j['preview'] else 'Final'))
  def work():
   emit=lambda s:self.messages.put(('log',s))
   if j['preview']:
    emit('Full-FPS physics and audio preflight (no image rendering)')
    if p.get('format')==VERSION:
     pre=render(p,dict(cfg,output=str(Path(cfg['output'])/'preflight')),emit,self.cancel.is_set,True,j['device'],audio_only=True)
    else:
     pre=legacy_render(dict(p,device=j['device']),dict(cfg,output=str(Path(cfg['output'])/'preflight')),emit,self.cancel.is_set,audio_only=True)
    n=checks(pre)
    emit(f'Preflight reports: {n}; LIMITED audits require visual review. Rendering full-length audiovisual preview.')
    if p.get('format')==VERSION:
     f=render(p,cfg,emit,self.cancel.is_set,True,j['device'],test_profile=(240,8,min(24,p['fps'])))
    else:
     f=legacy_render(dict(p,device=j['device'],height=240,samples=8,fps=min(24,p['fps'])),cfg,emit,self.cancel.is_set,False)
    checks(Path(f).parent)
    if p.get('format')!=VERSION:f=name_legacy_result(f,p,True)
    return ('preview',dict(file=str(f),plan=p,device=j['device'],preflight=str(pre/'joined-audio.wav'),revision=key(p,j['device'])))
   if not approved(p,j['device']):raise RuntimeError('Preview approval missing; full render blocked.')
   if p.get('format')==VERSION:f=render(p,cfg,emit,self.cancel.is_set,False,j['device'])
   else:f=name_legacy_result(legacy_render(dict(p,device=j['device']),cfg,emit,self.cancel.is_set,False),p,False)
   return ('file',str(f))
  self.thread(work)
 def open_preview(self):
  file=filedialog.askopenfilename(title='Select ultimate-preview.json in a completed preview folder',filetypes=[('Preview record','ultimate-preview.json')])
  if not file:return
  try:
   rec=json.loads(Path(file).read_text());checks(Path(rec['file']).parent)
   if not Path(rec['preflight']).is_file() or not Path(rec['file']).is_file():raise ValueError('Preview or full-FPS preflight missing')
   self.review_record(rec)
  except Exception as e:messagebox.showerror('Preview',str(e))
 def review_record(self,rec,play=False):
  from approval import brush_plan
  checks(Path(rec['file']).parent)
  if not exists(rec['preflight']) or not exists(rec['file']):raise ValueError('Preview or preflight missing')
  if brush_plan(rec['plan']) and rec.get('revision')!=key(rec['plan'],rec['device']):raise ValueError('Old brush preview: rerender the rectangular brush bed before approval.')
  self.preview_record=rec;self.last=Path(rec['file']);self.origin=self.last.parent;self.out.config(text=rec['file']);self.set_plan(rec['plan']);self.device.set(rec['device'])
  if play:open_file(rec['file'])
 def approve_preview(self):
  rec=self.preview_record
  if not rec:return messagebox.showinfo('Preview','Complete a preview, play it, and listen first.')
  if not messagebox.askyesno('Approve preview','Have you watched the entire preview, checked collisions and pacing, and listened to the audio? Some solvers have limited audits. This queues the exact reviewed plan at final quality.'):return
  try:
   self.review_record(rec)
   register(rec['plan'],rec['device'],rec['file'],rec['preflight'])
   self.history.record(rec['plan'],rec['device'],'preview',rec)
   if not any(not j['preview'] and key(j['plan'],j['device'])==key(rec['plan'],rec['device']) for j in self.jobs):
    self.jobs.append(dict(plan=rec['plan'],device=rec['device'],preview=False));self.persist()
   self.refresh();self.say('Approved exact reviewed project. Start queue to render final.');self.preview_record=None
  except Exception as e:messagebox.showerror('Approval',str(e))
 def change_auto(self):
  if self.auto_mode.get():
   if not messagebox.askyesno('Enable automatic final renders?','After every preview in the batch completes, wait five minutes, then authorize and start full renders without individual manual approval. Preflight checks still apply, but a visual review is not guaranteed. You can pause or skip videos. Enable for the next queue?'):
    self.auto_mode.set(False)
  else:
   if self.auto.waiting:self.running_queue=False
   self.auto.reset(False)
  self.update_auto_label()
 def update_auto_label(self):
  if self.auto.waiting:
   m,s=divmod(self.auto.remaining(),60);self.auto_label.config(text=f"{'Paused' if self.auto.paused is not None else 'Auto-final in'} {m:02d}:{s:02d} | {len(self.auto.items)} previews")
   self.auto_pause.config(text='Resume' if self.auto.paused is not None else 'Pause',state='normal')
  else:
   self.auto_label.config(text=f'Auto-final: {len(self.auto.items)} ready' if self.auto.enabled else 'Auto-final armed for next queue' if self.auto_mode.get() else 'Auto-final off')
   self.auto_pause.config(text='Pause',state='disabled')
 def toggle_auto_timer(self):
  self.auto.toggle();self.update_auto_label()
 def cancel_auto(self):
  was=self.auto.waiting;self.auto.reset(False);self.auto_mode.set(False)
  if was:
   self.running_queue=False;self.batch_paused=True;self.status.config(text='Auto-final cancelled. Previews retained.')
  self.update_auto_label()
 def auto_review(self):
  w=tk.Toplevel(self.r);w.title('Review automatic final batch');w.configure(bg=BG);w.geometry('850x460')
  ttk.Label(w,text='Highlight a preview to play; select unwanted projects and exclude them.',wraplength=800).pack(fill='x',padx=12,pady=8)
  info=ttk.Label(w,text='',foreground=ACC);info.pack(fill='x',padx=12)
  lb=tk.Listbox(w,selectmode='extended',bg=PANEL,fg=FG,selectbackground=SELECT,selectforeground=SELECT_FG);lb.pack(fill='both',expand=True,padx=12,pady=6)
  ids=[]
  def update():
   selected={ids[i] for i in lb.curselection() if i<len(ids)}
   new=list(self.auto.items)
   if new!=ids:
    ids[:]=new;lb.delete(0,'end')
    for i,k in enumerate(ids):
     lb.insert('end',project_title(self.auto.items[k]['plan']))
     if k in selected:lb.selection_set(i)
   m,s=divmod(self.auto.remaining(),60);info.config(text=f"{len(ids)} candidates | "+(f"{'Paused' if self.auto.paused is not None else 'Remaining'} {m:02d}:{s:02d}" if self.auto.waiting else 'Waiting for previews'))
   w.after(400,update)
  def play_one():
   sel=lb.curselection()
   if sel:
    rec=self.auto.items.get(ids[sel[0]])
    if rec and exists(rec['file']):open_file(rec['file'])
  def skip():
   for i in lb.curselection():self.auto.discard(ids[i])
   if not self.auto.items and self.auto.waiting:self.cancel_auto()
   self.update_auto_label()
  row=ttk.Frame(w);row.pack(fill='x',padx=12,pady=8)
  for label,fn in [('Play selected',play_one),('Exclude selected from auto-final',skip),('Pause / resume timer',self.toggle_auto_timer),('Cancel auto-final',self.cancel_auto)]:ttk.Button(row,text=label,command=fn).pack(side='left',padx=3)
  update()
 def check_auto(self):
  self.update_auto_label()
  if self.busy or not self.auto.due():return
  # Any newly queued previews extend the batch and get their own review time.
  if any(j['preview'] for j in self.jobs):
   self.auto.unarm();self.running_queue=True;self.next_job();return
  recs=self.auto.take();added=[];skipped=[]
  for rec in recs:
   try:
    p,dev=rec['plan'],rec['device']
    if rec.get('revision')!=key(p,dev) or not exists(rec['file']) or not exists(rec['preflight']):raise ValueError('Preview/preflight missing or changed')
    checks(Path(rec['file']).parent);checks(Path(rec['preflight']).parent)
    if self.history.final(p,dev):continue
    if not approved(p,dev):register(p,dev,rec['file'],rec['preflight'],mode='auto-after-countdown')
    if not any(not j['preview'] and key(j['plan'],j['device'])==key(p,dev) for j in self.jobs):
     added.append(dict(plan=p,device=dev,preview=False))
   except Exception as e:skipped.append(str(rec.get('plan',{}).get('title','Project'))+': '+str(e))
  self.jobs.extend(added);self.persist();self.refresh();self.say(f'Auto-final: {len(added)} new final jobs queued; {len(skipped)} skipped.')
  for e in skipped:self.say('Auto-final skipped: '+e)
  self.running_queue=True;self.next_job()
 def stop(self):
  self.cancel_auto();self.running_queue=False;self.batch_paused=True;self.cancel.set()

 def poll(self):
  try:
   while True:
    k,v=self.messages.get_nowait()
    if k=='log':
     if v.startswith('NULL ETA TOTAL '):
      self.eta_total=int(v.split()[-1]);self.eta_frames=0;self.progress.stop();self.progress.configure(mode='determinate',maximum=self.eta_total,value=0)
     elif v.startswith('NULL ETA FRAME '):
      self.eta_frames=max(0,min(self.eta_total,int(v.split()[-1])));self.eta_last=time.monotonic();self.progress.configure(value=self.eta_frames)
     else:self.say(v);self.status.config(text=str(v)[:160])
    elif k=='error':
     self.say('FAILED: '+v);self.status.config(text='Failed: '+v[:120]);self.running_queue=False;self.batch_paused=True
     if self.active_job is not None:
      j=self.active_job;self.batch_failed+=1
      try:self.history.record(j['plan'],j['device'],'preview_error' if j['preview'] else 'final_error',v)
      except Exception as e:self.say('History write failed: '+str(e))
     messagebox.showerror('Task failed',v)
    elif k=='result':
     a,b=v
     if a=='plan':self.set_plan(b);self.say('Scene compiled. Review scope and run preview before final rendering.')
     elif a=='audio':
      self.say('Audio simulation complete: '+b);open_file(b)
     elif a in ('file','preview'):
      if a=='preview':
       self.preview_record=b;save_json(ULT_DATA/'last-preview.json',b);save_json(Path(b['file']).parent/'ultimate-preview.json',b);rec=b;b=b['file']
      else:self.preview_record=None
      if self.active_job is not None:
       j=self.active_job
       if a=='preview' and hasattr(self,'auto'):self.auto.add(key(j['plan'],j['device']),rec)
       try:self.history.record(j['plan'],j['device'],'preview' if a=='preview' else 'final',rec if a=='preview' else b)
       except Exception as e:self.say('History write failed: '+str(e))
       self.batch_done[bool(j['preview'])]+=1;self.recent_status.config(text=('✓ Preview ready: ' if a=='preview' else '✓ Final complete: ')+j['plan']['title'])
       self.jobs.remove(j);self.active_job=None;self.persist();self.refresh()
      self.last=Path(b);self.origin=self.last.parent if (self.last.parent/'audio_manifest.json').is_file() else None;self.out.config(text=str(b));self.say('Completed in %.1f s'%(time.monotonic()-self.start_time));self.status.config(text='Render complete · %.1fs'%(time.monotonic()-self.start_time))
      try:
       if os.name=='nt':import winsound;winsound.MessageBeep()
       else:self.r.bell()
      except Exception:pass
     else:self.say(b);messagebox.showinfo('Result',b)
    elif k=='done':
     self.busy=False;self.active_job=None;self.refresh();self.progress.stop();self.eta.config(text=f"Elapsed: {clock(time.monotonic()-self.start_time)} | Task ended")
     if getattr(self,'running_queue',False):self.next_job()
  except queue.Empty:pass
  if self.busy:
   elapsed=time.monotonic()-self.start_time
   if self.eta_total and self.eta_frames>=self.eta_total:msg=f'Frames: {self.eta_total}/{self.eta_total} | Finalizing audio/video\nElapsed: {clock(elapsed)} | Encoding ETA unavailable'
   elif self.eta_total and self.eta_frames and self.eta_last:
    rate=(self.eta_last-self.start_time)/self.eta_frames;remaining=max(0,rate*(self.eta_total-self.eta_frames)-(time.monotonic()-self.eta_last));msg=f'{100*self.eta_frames/self.eta_total:.1f}% | {self.eta_frames}/{self.eta_total} frames | {rate:.2f} s/frame\nElapsed: {clock(elapsed)} | ETA: {clock(remaining)}\nEstimated total: {clock(elapsed+remaining)} (encoding extra)'
   else:msg=f'Elapsed: {clock(elapsed)} | ETA: waiting for completed frames' if self.eta_total else f'Elapsed: {clock(elapsed)} | ETA: unavailable for this task'
   self.eta.config(text=msg);self.r.title('NULL / Ultimate Physics Studio · '+clock(elapsed))
  else:self.r.title('NULL / Ultimate Physics Studio')
  if hasattr(self,'auto'):
   try:self.check_auto()
   except Exception as e:
    self.auto.reset(False);self.running_queue=False;self.batch_paused=True
    self.say('Auto-final stopped: '+str(e));self.status.config(text='Auto-final stopped; inspect Activity');self.update_auto_label()
  self.r.after(150,self.poll)
 def play(self):
  if self.last and self.last.exists():open_file(self.last)
 def folder(self):open_file(self.last.parent if self.last else Path(self.cfg['output']))
 def export(self):
  if not self.last:return messagebox.showinfo('Export','Complete a render first.')
  if (self.last.parent/'ultimate-preview.json').exists() or self.origin and (self.origin/'ultimate-preview.json').exists():return messagebox.showinfo('Export','This is a low-resolution preview. Approve and render final first.')
  if not messagebox.askyesno('Approve','Have you reviewed the video and its audio?'):return
  f=filedialog.asksaveasfilename(defaultextension='.mp4',initialfile=self.last.name,filetypes=[('MP4','*.mp4')])
  if f:shutil.copyfile(self.last,f)
 def remix(self):
  if not self.last:return messagebox.showinfo('Remix','Complete a new-format scene first.')
  job=self.origin or self.last.parent
  if not (job/'audio_manifest.json').is_file():return messagebox.showinfo('Remix','Use original modular render folder; legacy remix is available in legacy studio.')
  a=dict(intensity=self.vol.get(),exaggeration=self.ex.get(),frequency=self.freq.get());cfg=dict(self.cfg)
  self.thread(lambda:('file',str(rescore(job,a,cfg,lambda s:self.messages.put(('log',s)),self.cancel.is_set))))
 def close(self):
  if self.busy and not messagebox.askyesno('Exit','Cancel current task and exit?'):return
  self.cancel.set();self.r.destroy()
if __name__=='__main__':
 r=tk.Tk();Studio(r);r.mainloop()
