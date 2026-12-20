"""Local, dependency-free Windows desktop studio (Tk/ttk)."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import threading,queue,time,os,sys,subprocess,shutil,json
from pathlib import Path
from core import *
BG="#0d111a";PANEL="#151c29";FIELD="#222d40";TEXT="#f1f5fe";MUTED="#a7b6ce";ACC="#74e2ce";PURPLE="#9d92ff"
def open_path(path):
 path=str(path)
 if os.name=="nt":os.startfile(path)
 elif sys.platform=="darwin":subprocess.Popen(["open",path])
 else:subprocess.Popen(["xdg-open",path])
def fmt(t):
 t=int(max(0,t));return f"{t//60}m {t%60:02d}s"
class App(tk.Tk):
 def __init__(self):
  super().__init__();self.title("NULL / Jelly Lab • ASMR Edition");self.geometry("1260x780");self.minsize(940,660);self.configure(bg=BG)
  self.cfg=settings();Path(self.cfg["output"]).mkdir(parents=True,exist_ok=True);self.jobs=[];self.messages=queue.Queue();self.stop=threading.Event();self.busy=False;self.current=None;self.result=None;self.approved=False;self.started=0.;self.total_frames=0;self.offset=0;self.trial=0;self.frame=0;self.nframes=0;self.project_file=None;self.template={};self.last_sec_per_frame=None;self.closing=False;self.preview_frames=[];self._thumb_path=None
  self.style=ttk.Style(self);self.style.theme_use("clam")
  self.style.configure(".",background=PANEL,foreground=TEXT,font=("Segoe UI",10),fieldbackground=FIELD,bordercolor=FIELD,darkcolor=FIELD,lightcolor=FIELD,troughcolor=BG)
  self.style.configure("TButton",background=FIELD,foreground=TEXT,padding=(12,8),borderwidth=0)
  self.style.map("TButton",background=[("active","#334454"),("disabled","#1c222d")],foreground=[("disabled",MUTED)])
  self.style.configure("Accent.TButton",background=ACC,foreground="#0b2625",font=("Segoe UI",10,"bold"));self.style.map("Accent.TButton",background=[("active","#99e8db")])
  self.style.configure("TEntry",padding=6,insertcolor=TEXT);self.style.configure("TCombobox",padding=5,selectbackground=FIELD,selectforeground=TEXT)
  self.style.map("TCombobox",fieldbackground=[("readonly",FIELD)],foreground=[("readonly",TEXT)],selectbackground=[("readonly",FIELD)])
  self.style.configure("Treeview",background=FIELD,fieldbackground=FIELD,rowheight=28,foreground=TEXT);self.style.map("Treeview",background=[("selected","#33534f")])
  self.style.configure("TNotebook",background=PANEL,borderwidth=0);self.style.configure("TNotebook.Tab",background=FIELD,foreground=MUTED,padding=(14,9));self.style.map("TNotebook.Tab",background=[("selected","#36465c")],foreground=[("selected",TEXT)])
  self.style.configure("Treeview.Heading",background=PANEL,foreground=MUTED);self.style.configure("Horizontal.TProgressbar",background=ACC,troughcolor=FIELD,borderwidth=0)
  self.vars={};self.make_ui();self.load(read_project(ROOT/"examples"/"Jelly-Obstacle-Course.json"));self.restore_queue();self.bind("<Control-o>",lambda e:self.open_project());self.bind("<Control-s>",lambda e:self.save_project());self.bind("<Control-n>",lambda e:self.new());self.after(100,self.poll);self.protocol("WM_DELETE_WINDOW",self.close)
 def v(self,k,default=""):self.vars[k]=tk.StringVar(value=default);return self.vars[k]
 def label(self,parent,text,small=False,**kw):return tk.Label(parent,text=text,bg=PANEL,fg=MUTED if small else TEXT,font=("Segoe UI",9 if small else 11),anchor="w",**kw)
 def btn(self,parent,text,cmd,accent=False):return ttk.Button(parent,text=text,command=cmd,style="Accent.TButton" if accent else "TButton")
 def panel(self,parent):
  return tk.Frame(parent,bg=PANEL,highlightbackground="#293441",highlightthickness=1,padx=16,pady=14)
 def title_label(self,parent,text):return tk.Label(parent,text=text,bg=PANEL,fg=TEXT,font=("Segoe UI",16,"bold"),anchor="w")
 def row(self,parent,i,text,k,choices=None):
  self.label(parent,text,True).grid(row=i,column=0,sticky="w",pady=4,padx=(0,8))
  var=self.v(k)
  w=ttk.Combobox(parent,textvariable=var,values=choices,state="readonly") if choices else ttk.Entry(parent,textvariable=var)
  w.grid(row=i,column=1,sticky="ew",pady=4);return w
 def make_ui(self):
  top=tk.Frame(self,bg=BG,padx=20,pady=13);top.pack(fill="x")
  brand=tk.Frame(top,bg=BG);brand.pack(side="left")
  tk.Label(brand,text="NULL / PHYSICS",bg=BG,fg=TEXT,font=("Segoe UI",23,"bold")).pack(anchor="w")
  tk.Label(brand,text="SATISFYING PHYSICS STUDIO  12.0",bg=BG,fg=ACC,font=("Segoe UI",9,"bold")).pack(anchor="w")
  self.btn(top,"Settings",self.show_settings).pack(side="right",padx=(6,0));self.btn(top,"Check tools",self.check).pack(side="right")
  body=tk.PanedWindow(self,orient="horizontal",bg=BG,sashwidth=8,bd=0,showhandle=False);body.pack(fill="both",expand=True,padx=18,pady=(0,8))
  left=self.panel(body);right=self.panel(body);body.add(left,minsize=420,stretch="always");body.add(right,minsize=440,stretch="always")
  self.title_label(left,"Design experiment").pack(fill="x")
  bar=tk.Frame(left,bg=PANEL);bar.pack(fill="x",pady=(9,8))
  for label,cmd in [("New",self.new),("Open JSON",self.open_project),("Save JSON",self.save_project),("Library",self.examples)]:self.btn(bar,label,cmd).pack(side="left",padx=(0,4))
  book=ttk.Notebook(left);book.pack(fill="both",expand=True)
  def tab(text):
   f=tk.Frame(book,bg=PANEL);book.add(f,text=text);outer=tk.Frame(f,bg=PANEL);outer.pack(fill="both",expand=True,pady=8)
   cv=tk.Canvas(outer,bg=PANEL,highlightthickness=0);sb=ttk.Scrollbar(outer,orient="vertical",command=cv.yview);cv.configure(yscrollcommand=sb.set);sb.pack(side="right",fill="y");cv.pack(side="left",fill="both",expand=True)
   pane=tk.Frame(cv,bg=PANEL,padx=8);pane.columnconfigure(1,weight=1);win=cv.create_window(0,0,anchor="nw",window=pane)
   pane.bind("<Configure>",lambda e:cv.configure(scrollregion=cv.bbox("all")));cv.bind("<Configure>",lambda e:cv.itemconfigure(win,width=e.width))
   def wheel(e):
    if e.num in (4,5):cv.yview_scroll(-1 if e.num==4 else 1,"units")
    else:cv.yview_scroll(-int(e.delta/120) or (-1 if e.delta>0 else 1),"units")
   cv.bind("<Enter>",lambda e:cv.bind_all("<MouseWheel>",wheel));cv.bind("<Leave>",lambda e:cv.unbind_all("<MouseWheel>"))
   cv.bind("<Button-4>",wheel);cv.bind("<Button-5>",wheel)
   return pane
  form=tab("01  Experiment");look=tab("02  Studio & output");advanced=tab("03  Solver")
  self.row(form,0,"Title","title");kind=self.row(form,1,"Physics property","kind",list(PROPERTIES));kind.bind("<<ComboboxSelected>>",lambda e:self.kind_changed())
  self.hint=self.label(form,"",True,wraplength=360,justify="left");self.hint.grid(row=2,columnspan=2,sticky="ew",pady=(4,12))
  self.row(form,3,"Trial values","values");self.row(form,4,"Max seconds per trial","seconds")
  self.row(form,9,"Bounce pacing","pacing",["Fixed","Adaptive"])
  self.comparison=tk.BooleanVar(value=False);ttk.Checkbutton(form,text="Include final side-by-side bounce",variable=self.comparison,command=self.update_summary).grid(row=10,columnspan=2,sticky="w",pady=5)
  self.row(form,11,"Final comparison speed","comparison_speed",["1.0","0.5"])
  self.row(form,12,"Final duration (0 = same)","comparison_seconds")
  self.label(form,"Comparison order",True).grid(row=5,columnspan=2,sticky="w",pady=(12,3))
  self.cards=tk.Canvas(form,bg=BG,height=69,highlightthickness=0);self.cards.grid(row=6,columnspan=2,sticky="ew");self.cards.bind("<Configure>",lambda e:self.update_summary())
  self.summary=self.label(form,"",True,wraplength=360,justify="left");self.summary.grid(row=7,columnspan=2,sticky="ew",pady=8)
  self.label(form,"Preview uses first and last values. Adaptive pacing and final comparison are currently bounce-only. Audit runs without images.",True,wraplength=355,justify="left").grid(row=8,columnspan=2,sticky="ew",pady=6)
  self.row(look,0,"Quality preset","profile",list(PROFILES)).bind("<<ComboboxSelected>>",lambda e:self.profile_changed())
  self.row(look,1,"Output short edge","height",[240,360,540,720,1080,1440,2160]);self.row(look,2,"Aspect ratio","aspect",["16:9","9:16"]);self.row(look,3,"Frames per second","fps",[8,12,24,30,60])
  self.row(look,4,"Object material","material",["Teal glass","Violet glass","Amber glass","Brushed metal","Matte silicone"])
  self.row(look,5,"Plain background","background",["Warm beige","Light grey","Off-white","Charcoal","Muted blue"])
  self.row(look,9,"Trial colours","color_mode",["Selected","Progression"])
  self.sound=tk.BooleanVar(value=True);ttk.Checkbutton(look,text="Recorded, synchronized Foley",variable=self.sound).grid(row=6,columnspan=2,sticky="w",pady=8)
  self.row(look,10,"Foley level (dB)","foley_gain_db",["-24","-18","-14","-10","-6","-3","0"])
  self.row(look,11,"Sound material (legacy)","foley_material",["Auto","Gelatin","Slime","Rubber","Glass","Metal","Syrup","Water","Brush","Sand"])
  self.hook=tk.BooleanVar(value=True);ttk.Checkbutton(look,text="Opening question (where applicable)",variable=self.hook).grid(row=7,columnspan=2,sticky="w",pady=8)
  self.label(look,"Balanced: 1080p, 30 fps. Smooth: 1080p, 60 fps. Use Auto for OptiX if available. More frames cost more rendering time.",True,wraplength=355,justify="left").grid(row=8,columnspan=2,sticky="ew",pady=12)
  self.row(advanced,0,"Renderer","device",["AUTO","OPTIX","CPU","EEVEE"]);self.row(advanced,1,"Cycles samples","samples")
  self.row(advanced,2,"Fluid grid resolution","fluid_resolution");self.row(advanced,3,"Fluid solver","fluid_solver",["AUTO","MANTAFLOW","PARTICLE"]);self.row(advanced,4,"Random seed","seed")
  self.label(advanced,"Rigid tests audit sampled sphere/box contacts before rendering. Guided models audit sampled bounds; native soft bodies and fluids are limited checks; review motion before exporting. AUTO fluid fallback is labelled illustrative.",True,wraplength=355,justify="left").grid(row=5,columnspan=2,sticky="ew",pady=12)
  actions=tk.Frame(left,bg=PANEL);actions.pack(fill="x",pady=(10,5))
  self.btn(actions,"Audit only",lambda:self.add(False,True,True)).pack(side="left",padx=(0,4));self.btn(actions,"Preview extremes",lambda:self.add(True,True)).pack(side="left",fill="x",expand=True)
  actions2=tk.Frame(left,bg=PANEL);actions2.pack(fill="x")
  self.btn(actions2,"Add to queue",lambda:self.add(False,False)).pack(side="left",padx=(0,4));self.btn(actions2,"Queue + start",lambda:self.add(False,True),True).pack(side="left",fill="x",expand=True)
  self.title_label(right,"Render workspace").pack(fill="x")
  self.tree=ttk.Treeview(right,columns=("mode","status"),show="tree headings",height=5);self.tree.heading("#0",text="Experiment");self.tree.heading("mode",text="Mode");self.tree.heading("status",text="Status");self.tree.column("#0",width=190);self.tree.column("mode",width=72,stretch=False);self.tree.column("status",width=96,stretch=False);self.tree.pack(fill="x",pady=(8,4));self.tree.bind("<<TreeviewSelect>>",self.select_result)
  b=tk.Frame(right,bg=PANEL);b.pack(fill="x")
  self.start_btn=self.btn(b,"Start queue",self.start,True);self.start_btn.pack(side="left",padx=(0,4));self.cancel_btn=self.btn(b,"Cancel",self.cancel);self.cancel_btn.pack(side="left",padx=(0,4));self.btn(b,"Remove",self.remove).pack(side="left")
  self.progress=ttk.Progressbar(right,maximum=100);self.progress.pack(fill="x",pady=(9,3))
  self.status=self.label(right,"Ready to simulate",True);self.status.pack(fill="x")
  rbook=ttk.Notebook(right);rbook.pack(fill="both",expand=True,pady=(8,0))
  review=tk.Frame(rbook,bg=PANEL);activity=tk.Frame(rbook,bg=PANEL);rbook.add(review,text="Preview & export");rbook.add(activity,text="Activity / audit")
  self.thumb=tk.Label(review,bg=BG,fg=MUTED,text="Render an experiment to preview motion",height=6);self.thumb.pack(fill="both",expand=True,pady=(6,3))
  self.scrub=ttk.Scale(review,from_=0,to=1,orient="horizontal",command=self.scrub_frame);self.scrub.pack(fill="x",pady=4);self.scrub.state(["disabled"])
  self.review=self.label(review,"Select a completed render or audit.",True,wraplength=400,justify="left");self.review.pack(fill="x")
  b=tk.Frame(review,bg=PANEL);b.pack(fill="x",pady=4)
  self.play_btn=self.btn(b,"Play MP4",self.play);self.play_btn.pack(side="left",padx=(0,4));self.approve_btn=self.btn(b,"Approve",self.approve);self.approve_btn.pack(side="left",padx=(0,4));self.export_btn=self.btn(b,"Export MP4",self.export,True);self.export_btn.pack(side="left")
  b=tk.Frame(review,bg=PANEL);b.pack(fill="x",pady=(0,4))
  self.btn(b,"Open renders",lambda:open_path(self.cfg["output"])).pack(side="left",padx=(0,4));self.btn(b,"Open previous",self.open_previous).pack(side="left")
  self.audit_btn=self.btn(b,"Audit report",self.open_audit);self.audit_btn.pack(side="left",padx=4)
  self.log=tk.Text(activity,bg=BG,fg=MUTED,font=("Consolas",9),bd=0,wrap="word",state="disabled");self.log.pack(fill="both",expand=True,pady=5)
  self.footer=tk.Label(self,bg=BG,fg=MUTED,text="Local studio  |  Ctrl+O Open  •  Ctrl+S Save  •  Native & explicitly labelled models",font=("Segoe UI",9));self.footer.pack(pady=(0,8))
  for k,v in self.vars.items():v.trace_add("write",lambda *_:self.after_idle(self.update_summary))
  self.refresh_buttons()
 def refresh_buttons(self):
  for widget,enabled in ((self.start_btn,not self.busy),(self.cancel_btn,self.busy),(self.play_btn,bool(self.result)),(self.approve_btn,bool(self.result) and not getattr(self,"result_preview",True)),(self.export_btn,self.approved)):
   widget.state(["!disabled"] if enabled else ["disabled"])
  self.audit_btn.state(["!disabled"] if getattr(self,"audit_folder",None) else ["disabled"])
 def update_summary(self):
  try:
   p=self.read();plan=build_plan(p);total=sum(x["frames"] for x in plan);w,h=dimensions(p)
   rate=f"  |  Est. {fmt(total*self.last_sec_per_frame)} at last render speed" if self.last_sec_per_frame else ""
   self.summary.configure(text=f"{len(plan)} clips  |  {w} × {h}  |  {total} frames  |  {total/p['fps']:.2f} sec{rate}")
   cv=self.cards;cv.delete("all");width=max(cv.winfo_width(),300);vals=p["values"];shown=vals[:6];cell=(width-12)/len(shown)
   for i,v in enumerate(shown):
    x=6+i*cell;cv.create_rectangle(x,7,x+cell-5,62,fill="#24394b",outline="#31556a")
    cv.create_text(x+cell/2-2,22,text=f"{i+1:02d}",fill=MUTED,font=("Segoe UI",9))
    text=f"{v*100:g}%" if p["kind"] in ("bounce","damping","friction") else f"{v:g}"
    cv.create_text(x+cell/2-2,43,text=text,fill=ACC,font=("Segoe UI",12,"bold"))
   if len(vals)>6:self.summary.configure(text=self.summary.cget("text")+"  |  +"+str(len(vals)-6)+" additional trials")
  except Exception:
   if hasattr(self,"summary"):self.summary.configure(text="Enter valid trial values and output settings.");self.cards.delete("all")
 def scrub_frame(self,value):
  if not self.preview_frames:return
  idx=min(len(self.preview_frames)-1,max(0,round(float(value))))
  path=self.preview_frames[idx]
  if self._thumb_path==path:return
  try:
   pic=tk.PhotoImage(file=str(path));factor=max(1,math.ceil(max(pic.width()/360,pic.height()/190)));self.img=pic.subsample(factor);self.thumb.configure(image=self.img,height=0,text="");self._thumb_path=path
  except Exception:pass
 def open_audit(self):
  folder=getattr(self,"audit_folder",None)
  if folder:open_path(folder)
 def say(self,x):
  self.log.configure(state="normal");self.log.insert("end",str(x)+"\n");self.log.see("end");self.log.configure(state="disabled")
 def kind_changed(self):
  k=self.vars["kind"].get();p=PROPERTIES[k];self.vars["values"].set(", ".join(str(x) for x in p[4]));self.hint.configure(text=f"{p[3]} maximum / {p[2]} minimum · {p[1]}\n{p[5]}")
 def profile_changed(self):
  z=PROFILES[self.vars["profile"].get()]
  for k,v in zip(("height","fps","samples","fluid_resolution"),z):self.vars[k].set(str(v))
 def load(self,p):
  self.template=dict(p)
  for k,v in p.items():
   if k in self.vars:self.vars[k].set(", ".join(map(str,v)) if k=="values" else (f"{v:g}" if k=="foley_gain_db" else str(v)))
  self.sound.set(p["sound"]);self.hook.set(p["show_hook"]);self.comparison.set(p["final_comparison"]);self.vars["profile"].set(next((k for k,v in PROFILES.items() if v==(p["height"],p["fps"],p["samples"],p["fluid_resolution"])),"Custom"))
  q=PROPERTIES[p["kind"]];self.hint.configure(text=f"Range {q[2]}–{q[3]} · {q[1]}\n{q[5]}")
 def read(self):
  d=dict(self.template);d.update({k:v.get() for k,v in self.vars.items() if k!="profile"});d["schema"]=1;d["values"]=[float(v.strip()) for v in d["values"].split(",") if v.strip()]
  for k in ("fps","height","samples","fluid_resolution","seed"):d[k]=int(d[k])
  d["seconds"]=float(d["seconds"]);d["comparison_speed"]=float(d["comparison_speed"]);d["comparison_seconds"]=float(d["comparison_seconds"]);d["final_comparison"]=self.comparison.get();d["sound"]=self.sound.get();d["show_hook"]=self.hook.get();return validate(d)
 def new(self):self.project_file=None;self.load(defaults())
 def open_project(self):
  path=filedialog.askopenfilename(filetypes=[("NULL physics project","*.json")],initialdir=ROOT/"examples")
  if path:
   try:self.load(read_project(path));self.project_file=path;self.say("Opened "+path)
   except Exception as e:messagebox.showerror("Cannot open",str(e))
 def save_project(self):
  try:d=self.read()
  except Exception as e:messagebox.showerror("Project",str(e));return
  path=filedialog.asksaveasfilename(defaultextension=".json",filetypes=[("Physics project","*.json")],initialdir=DATA,initialfile="experiment.json")
  if path:save_json(path,d);self.project_file=path;self.say("Saved "+path)
 def examples(self):
  dlg=tk.Toplevel(self);dlg.title("Experiment library");dlg.configure(bg=PANEL);dlg.geometry("650x540")
  self.title_label(dlg,"Ready-to-run experiments").pack(fill="x",padx=16,pady=12)
  listing=tk.Listbox(dlg,bg=FIELD,fg=TEXT,selectbackground="#3e746d",selectforeground=TEXT,font=("Segoe UI",11),bd=0,activestyle="none");listing.pack(fill="both",expand=True,padx=16)
  entries=[]
  for path in sorted((ROOT/"examples").rglob("*.json")):
   p=read_project(path);entries.append((path,p));listing.insert("end",("Legacy  |  " if path.parent.name=="legacy" else "")+p["title"])
  def choose():
   if listing.curselection():
    path,p=entries[listing.curselection()[0]];self.load(p);self.project_file=None;dlg.destroy()
  listing.bind("<Double-Button-1>",lambda e:choose());self.btn(dlg,"Load selected experiment",choose,True).pack(fill="x",padx=16,pady=12)
 def add(self,prev,autostart,audit=False):
  try:p=self.read()
  except Exception as e:messagebox.showerror("Project",str(e));return
  item={"id":uuid.uuid4().hex,"project":p,"preview":prev,"audit":audit,"status":"Pending","path":None};self.jobs.append(item);self.tree.insert("","end",iid=item["id"],text=p["title"],values=("Audit" if audit else "Draft" if prev else "Full","Pending"));self.persist_queue()
  if autostart and not self.busy:self.start()
 def persist_queue(self):
  try:save_json(DATA/"queue.json",self.jobs)
  except OSError as e:self.say("Queue save failed: "+str(e))
 def restore_queue(self):
  try:
   data=json.loads((DATA/"queue.json").read_text())
   for j in data:
    j["project"]=validate(j["project"])
    if j["status"]=="Rendering":j["status"]="Pending"
    self.jobs.append(j);self.tree.insert("","end",iid=j["id"],text=j["project"]["title"],values=("Audit" if j.get("audit") else "Draft" if j["preview"] else "Full",j["status"]))
  except Exception:pass
 def start(self):
  if self.busy:return
  pending=[j for j in self.jobs if j["status"]=="Pending"]
  if not pending:messagebox.showinfo("Queue","Add an experiment first.");return
  self.stop.clear();self.busy=True;self.refresh_buttons();cfg=dict(self.cfg)
  def worker():
   start=time.monotonic();ok=fail=0
   for j in pending:
    if self.stop.is_set():break
    self.messages.put(("start",j["id"]))
    try:
     result=render(j["project"],cfg,lambda x:self.messages.put(("log",x)),self.stop.is_set,j["preview"],j.get("audit",False));self.messages.put(("end",j["id"],"Audited" if j.get("audit") else "Ready",str(result)));ok+=1
    except InterruptedError as e:self.messages.put(("end",j["id"],"Cancelled",str(e)));break
    except Exception as e:self.messages.put(("end",j["id"],"Failed",str(e)));fail+=1
   self.messages.put(("finish",f"{ok} ready · {fail} failed · Total {fmt(time.monotonic()-start)}"))
  threading.Thread(target=worker,daemon=True).start()
 def cancel(self):self.stop.set();self.say("Cancel requested; completed frame files are retained.")
 def remove(self):
  for j in list(self.jobs):
   if j["id"] in self.tree.selection() and j["status"]=="Pending" and not self.busy:self.tree.delete(j["id"]);self.jobs.remove(j)
  self.persist_queue()
 def poll(self):
  try:
   while True:
    msg=self.messages.get_nowait();kind=msg[0]
    if kind=="start":
     self.current=next(j for j in self.jobs if j["id"]==msg[1]);self.current["status"]="Rendering";self.tree.set(msg[1],"status","Rendering");self.started=time.monotonic();self.trial=0;self.frame=0;self.total_frames=0;self.progress["value"]=0;self.persist_queue()
    elif kind=="log":
     line=msg[1];self.say(line)
     a=re.search(r"NULL TRIAL (\d+)/(\d+).*\| (\d+) frames \| offset (\d+) / (\d+)",line)
     if line.startswith("NULL JOB "):self.audit_folder=Path(line[9:]);self.refresh_buttons()
     if a:self.trial=int(a[1]);self.total_frames=int(a[5]);self.offset=int(a[4]);self.nframes=int(a[3]);self.frame=self.offset
     a=re.search(r"NULL FRAME (\d+)/(\d+)",line)
     if a:self.frame=self.offset+int(a[1])
    elif kind=="end":
     j=next(j for j in self.jobs if j["id"]==msg[1]);j["status"]=msg[2];j["path"]=msg[3] if msg[2] in ("Ready","Audited") else None;self.tree.set(j["id"],"status",j["status"]);j["elapsed_seconds"]=round(time.monotonic()-self.started);self.say(f"{j['status']}: {msg[3]} ({fmt(j['elapsed_seconds'])})");self.persist_queue()
     if j["status"] in ("Ready","Audited"):
      if j["status"]=="Ready" and self.total_frames:self.last_sec_per_frame=(time.monotonic()-self.started)/self.total_frames
      self.tree.selection_set(j["id"]);self.select_result();self.progress["value"]=100;self.update_summary()
     self.current=None
    elif kind=="finish":
     self.busy=False;self.refresh_buttons();self.status.configure(text=msg[1]);self.say(msg[1]);self.bell()
     if os.name=="nt":
      try:import winsound;winsound.MessageBeep(winsound.MB_OK)
      except Exception:pass
     if not self.closing:messagebox.showinfo("Queue finished",msg[1])
  except queue.Empty:pass
  if self.current:
   elapsed=time.monotonic()-self.started
   if self.current.get("audit"):
    self.status.configure(text=f"Auditing trial {self.trial or 1} · {fmt(elapsed)} elapsed")
   elif self.total_frames and self.frame:
    eta=elapsed/self.frame*(self.total_frames-self.frame);self.progress["value"]=100*self.frame/self.total_frames;self.status.configure(text=f"{self.frame}/{self.total_frames} frames · {fmt(elapsed)} elapsed · ETA ~{fmt(eta)}")
   else:self.status.configure(text=f"Preparing / baking · {fmt(elapsed)} elapsed")
  self.after(100,self.poll)
 def select_result(self,e=None):
  sel=self.tree.selection()
  if not sel:return
  j=next((j for j in self.jobs if j["id"]==sel[0]),None)
  if j and j["status"]=="Ready" and self.result!=Path(j["path"]):self.set_result(j["path"],j["preview"])
  elif j and j["status"]=="Audited":
   self.audit_folder=Path(j["path"]);self.result=None;self.approved=False;self.preview_frames=[];self.scrub.state(["disabled"]);self.thumb.configure(text="Audit complete",image="",height=6)
   try:results=[json.loads(x.read_text()) for x in self.audit_folder.glob("trial-*/preflight.json")]
   except (OSError,ValueError):results=[]
   self.review.configure(text="Audit: "+", ".join(r["status"] for r in results)+" | Open audit report for details");self.refresh_buttons()
 def set_result(self,path,preview=False):
  self.result=Path(path);self.result_preview=preview;self.approved=False;self.review.configure(text=f"{self.result.name} · {'Draft preview only' if preview else 'Full render awaiting approval'}");self.thumb.configure(text="Render ready",image="",height=6)
  self.audit_folder=self.result.parent;self.preview_frames=sorted(self.result.parent.glob("trial-*/frame-*.png"));self._thumb_path=None
  self.scrub.configure(to=max(1,len(self.preview_frames)-1));self.scrub.state(["!disabled"] if self.preview_frames else ["disabled"])
  if self.preview_frames:self.scrub.set(len(self.preview_frames)//2);self.scrub_frame(len(self.preview_frames)//2)
  self.refresh_buttons()
 def play(self):
  if not self.result or not self.result.exists():messagebox.showinfo("Preview","Select a completed render first.");return
  open_path(self.result)
 def approve(self):
  if not self.result or not self.result.exists():messagebox.showinfo("Approve","Select a completed render.");return
  if self.result_preview:messagebox.showinfo("Draft","Render the full experiment before approving.");return
  self.approved=True;self.refresh_buttons();self.review.configure(text="Approved for export · "+self.result.name)
 def export(self):
  if not self.approved or not self.result:messagebox.showinfo("Export","Approve a full render first.");return
  path=filedialog.asksaveasfilename(defaultextension=".mp4",filetypes=[("MP4","*.mp4")],initialfile="NULL-Experiment.mp4")
  if path:
   try:shutil.copy2(self.result,path);self.say("Exported "+path)
   except shutil.SameFileError:self.say("Output is already at selected destination.")
   except OSError as e:messagebox.showerror("Export",str(e))
 def open_previous(self):
  p=filedialog.askopenfilename(filetypes=[("MP4 video","*.mp4")],initialdir=self.cfg["output"])
  if p:
   try:prev=json.loads((Path(p).parent/"result.json").read_text()).get("preview",True)
   except Exception:prev=True
   self.set_result(p,prev)
 def check(self):
  self.say("Checking Blender and FFmpeg…")
  def worker():
   for line in log_check(dict(self.cfg)):self.messages.put(("log",line))
  threading.Thread(target=worker,daemon=True).start()
 def show_settings(self):
  dlg=tk.Toplevel(self);dlg.title("Local dependencies");dlg.configure(bg=PANEL);dlg.geometry("760x300");dlg.columnconfigure(1,weight=1);vs={}
  for idx,k in enumerate(("blender","ffmpeg","ffprobe","output")):
   self.label(dlg,k).grid(row=idx,column=0,padx=12,pady=9,sticky="w");v=tk.StringVar(value=self.cfg[k]);vs[k]=v;ttk.Entry(dlg,textvariable=v).grid(row=idx,column=1,sticky="ew",pady=9)
   def browse(key=k,var=v):
    x=filedialog.askdirectory() if key=="output" else filedialog.askopenfilename()
    if x:var.set(x)
   self.btn(dlg,"Browse",browse).grid(row=idx,column=2,padx=8)
  def save():
   d={k:v.get().strip().strip('"') for k,v in vs.items()}
   if not all(d.values()):messagebox.showerror("Settings","All paths required.");return
   try:Path(d["output"]).mkdir(parents=True,exist_ok=True);save_json(DATA/"settings.json",d)
   except OSError as e:messagebox.showerror("Settings",str(e));return
   self.cfg=d;dlg.destroy();self.check()
  self.btn(dlg,"Save settings",save,True).grid(row=4,column=1,sticky="e",pady=10)
 def close(self):
  if self.busy:
   if not messagebox.askyesno("Render in progress","Cancel rendering and close after the process stops?"):return
   self.closing=True;self.stop.set();self.after(300,self.close_when_done)
  else:self.destroy()
 def close_when_done(self):
  if self.busy:self.after(300,self.close_when_done)
  else:self.destroy()
if __name__=="__main__":App().mainloop()
