"""Accessible library and manual experiment builder; Tkinter, no new dependencies."""
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
import json,random
from pathlib import Path
from ultimate_generator import *
from ui_theme import BG,ROW,ROW_ALT,stripe_tree
from render_history import queued_states,key as history_key
def open_generator(studio,initial_status="All statuses"):
 w=tk.Toplevel(studio.r);w.title('NULL Ultimate | Experiment generator');w.geometry('1240x740');w.minsize(980,580);w.configure(bg=BG)
 index=json.loads((ROOT/'projects'/'index.json').read_text());tabs=ttk.Notebook(w);tabs.pack(fill='both',expand=True,padx=14,pady=14)
 lib=ttk.Frame(tabs,padding=12);build=ttk.Frame(tabs,padding=12);tabs.add(lib,text='  Project library  ');tabs.add(build,text='  Manual generator  ')
 toolbar=ttk.Frame(lib);toolbar.pack(fill='x');family=tk.StringVar(value='All families');fmt=tk.StringVar(value='Any duration');query=tk.StringVar();status_filter=tk.StringVar(value=initial_status)
 for var,vals in [(family,['All families',*FAMILIES]),(fmt,['Any duration',*FORMATS])]:ttk.Combobox(toolbar,textvariable=var,values=vals,state='readonly',width=21).pack(side='left',padx=4)
 ttk.Entry(toolbar,textvariable=query).pack(side='left',fill='x',expand=True,padx=4)
 ttk.Combobox(toolbar,textvariable=status_filter,values=['All statuses','Preview ready','Approved','Final done','Not previewed','Queued / running','Failed'],state='readonly',width=17).pack(side='left',padx=4)
 # Checkmarks are independent of the current keyboard/highlight selection.
 # A stable ID set keeps checked rows across all search and filter changes.
 table=ttk.Frame(lib);table.pack(fill='both',expand=True,pady=8)
 tree=ttk.Treeview(table,columns=('title','family','seconds','preview','final'),show='tree headings',selectmode='browse')
 tree.heading('#0',text='Pick');tree.heading('title',text='Experiment');tree.heading('family',text='Family');tree.heading('seconds',text='Seconds');tree.heading('preview',text='Preview');tree.heading('final',text='Final render')
 tree.column('#0',width=62,minwidth=62,stretch=False,anchor='center');tree.column('title',width=470,minwidth=200);tree.column('family',width=105,minwidth=85,stretch=False);tree.column('seconds',width=80,minwidth=65,stretch=False,anchor='center')
 tree.column('preview',width=108,minwidth=80,stretch=False,anchor='center');tree.column('final',width=108,minwidth=80,stretch=False,anchor='center')
 sb=ttk.Scrollbar(table,command=tree.yview);sb.pack(side='right',fill='y');tree.config(yscrollcommand=sb.set);tree.pack(side='left',fill='both',expand=True)
 stripe_tree(tree)
 for row_tag,bg in [('even',ROW),('odd',ROW_ALT)]:
  tree.tag_configure(row_tag+'-complete',background=bg,foreground='#67E8C6');tree.tag_configure(row_tag+'-failed',background=bg,foreground='#FF9A99')
 def checkbox(marked):
  im=tk.PhotoImage(master=w,width=18,height=18)
  im.put('#AABCCF',to=(0,0,18,18));im.put('#142333',to=(1,1,17,17))
  if marked:
   im.put('#67E8C6',to=(1,1,17,17))
   for i in range(4):
    x,y=4+i,8+i;im.put('#102A25',to=(x,y,x+2,y+2))
   for i in range(7):
    x,y=7+i,11-i;im.put('#102A25',to=(x,y,x+2,y+2))
  return im
 images={False:checkbox(False),True:checkbox(True)}
 lookup={str(e['id']):e for e in index}
 checked=set();plans={}
 for e in index:
  try:plans[str(e['id'])]=validate(json.loads((ROOT/'projects'/e['path']).read_text()))
  except Exception:pass
 statuses={};counter=ttk.Label(lib,text='',foreground='#67E8C6');counter.pack(fill='x')
 summary=ttk.Label(lib,text='',wraplength=850);summary.pack(fill='x')
 detail_label=ttk.Label(lib,text='',wraplength=850);detail_label.pack(fill='x')
 controls=ttk.Frame(lib);controls.pack(fill='x',pady=(6,0))
 def update_summary():
  shown=set(tree.get_children());hidden=len(checked-shown)
  summary.config(text=f'{len(checked)} checked  |  {len(shown)} shown'+(f'  |  {hidden} checked outside current filter' if hidden else '')+'  |  Click a box or press Space.')
 def paint(iid):
  if tree.exists(iid):tree.item(iid,image=images[iid in checked])
 def toggle(iid):
  if iid not in lookup:return
  if iid in checked:checked.remove(iid)
  else:checked.add(iid)
  paint(iid);update_summary()
 def select_visible():
  checked.update(tree.get_children())
  for iid in tree.get_children():paint(iid)
  update_summary()
 def clear():
  checked.clear()
  for iid in tree.get_children():paint(iid)
  update_summary()
 def refresh(*_):
  focus=tree.focus();scroll=tree.yview()[0] if tree.get_children() else 0
  tree.delete(*tree.get_children())
  device=studio.device.get();pending=queued_states(studio.jobs,studio.active_job);statuses.clear()
  for iid,p in plans.items():statuses[iid]=studio.history.state(p,device,pending)
  previews=sum(bool(studio.history.preview(p,device)) for p in plans.values());finals=sum(bool(studio.history.final(p,device)) for p in plans.values())
  counter.config(text=f'Library ({device}): previews {previews}/{len(index)}  |  final renders {finals}/{len(index)}')
  shown=0
  for e in index:
   if family.get() not in ('All families',e['family']) or fmt.get()!='Any duration' and not e['path'].startswith(fmt.get()) or query.get().lower() not in e['title'].lower():continue
   iid=str(e['id']);pv,fn=statuses.get(iid,('Invalid','—'));fl=status_filter.get()
   if fl=='Preview ready' and not pv.startswith('✓'):continue
   if fl=='Approved' and pv!='✓ Approved':continue
   if fl=='Final done' and not fn.startswith('✓'):continue
   if fl=='Not previewed' and pv.startswith('✓'):continue
   if fl=='Queued / running' and not ({pv,fn}&{'Queued','Running'}):continue
   if fl=='Failed' and 'Failed' not in (pv,fn):continue
   tag='complete' if pv.startswith('✓') or fn.startswith('✓') else 'failed' if 'Failed' in (pv,fn) else ''
   tree.insert('','end',iid=iid,image=images[iid in checked],values=(e['title'],e['family'],round(e['duration']),pv,fn),tags=(('odd' if shown%2 else 'even')+('-'+tag if tag else ''),))
   shown+=1
  if focus and tree.exists(focus):tree.focus(focus);tree.selection_set(focus)
  tree.yview_moveto(scroll)
  detail_label.config(text='Green tick = saved output. Preview ready is not the same as approved.')
  update_summary()
 for v in (family,fmt,query,status_filter):v.trace_add('write',refresh)
 refresh()
 def pulse():
  if not w.winfo_exists():return
  stamp=(studio.history.version,studio.queue_revision,studio.device.get())
  if stamp!=pulse.last:refresh();pulse.last=stamp
  w.after(800,pulse)
 pulse.last=None;w.after(800,pulse)
 ttk.Button(controls,text='Check all shown',command=select_visible).pack(side='left',padx=4)
 ttk.Button(controls,text='Clear all checks',command=clear).pack(side='left',padx=4)
 def selected():
  return [e for e in index if str(e['id']) in checked]
 def current():
  iid=tree.focus()
  return lookup.get(iid) if iid else None
 def use(e):
  try:studio.set_plan(json.loads((ROOT/'projects'/e['path']).read_text()));studio.validate_ui();w.destroy()
  except Exception as exc:messagebox.showerror('Open project',str(exc),parent=w)
 def pick():
  es=selected()
  if len(es)>1:
   messagebox.showinfo('Open project','To open in the editor, check just one project. To add multiple projects, use Queue checked previews.',parent=w);return
  e=es[0] if es else current()
  if e:use(e)
 def click(event):
  iid=tree.identify_row(event.y)
  if iid and tree.identify_column(event.x)=='#0':
   tree.focus(iid);tree.selection_set(iid);tree.focus_set();toggle(iid);return 'break'
 def space(event):
  iid=tree.focus()
  if iid:toggle(iid)
  return 'break'
 tree.bind('<Button-1>',click)
 tree.bind('<space>',space)
 def rand():
  ids=tree.get_children()
  if ids:use(lookup[random.choice(ids)])
 def fresh():
  f=family.get() if family.get()!='All families' else random.choice(list(FAMILIES))
  format_name=fmt.get() if fmt.get()!='Any duration' else random.choice(list(FORMATS))
  for _ in range(30):
   rec=random.choice(options(f));mat=random.choice(material_options(f));fix='steel' if f=='brush' else random.choice(FIXTURES)
   try:
    p=generate(f,rec,mat,fix,format_name,STANDARD_LEVELS,round(random.uniform(.75,1.2),2),round(random.uniform(.75,1.2),2))
    studio.set_plan(p);studio.validate_ui();w.destroy();return
   except ValueError:continue
  messagebox.showerror('Generator','No supported combination found. Select another family.',parent=w)
 def enqueue(final=False):
  es=selected()
  if not es:
   messagebox.showinfo('Queue','Check the projects you want to queue first.',parent=w);return
  if len(es)>20 and not messagebox.askyesno('Large preview batch',f'Add up to {len(es)} jobs to the queue? This may take a long time.',parent=w):return
  added=[];errors=[];added_ids=[];skipped=0
  from approval import approved
  pending=queued_states(studio.jobs,studio.active_job);device=studio.device.get()
  for e in es:
   try:
    p=plans[str(e['id'])];k=history_key(p,device)
    if (not final and studio.history.preview(p,device)) or (final and (studio.history.final(p,device) or not approved(p,device))) or (not final) in pending.get(k,{}):skipped+=1;continue
    added.append(dict(plan=p,preview=not final,device=device));added_ids.append(str(e['id']))
   except Exception as exc:errors.append(e['title']+': '+str(exc))
  if added:
   before=len(studio.jobs);studio.jobs.extend(added)
   try:studio.persist()
   except Exception as exc:
    del studio.jobs[before:];messagebox.showerror('Queue',str(exc),parent=w);return
   studio.refresh();checked.difference_update(added_ids)
   for iid in tree.get_children():paint(iid)
   update_summary()
  msg=f'{len(added)} job(s) added. {skipped} skipped (already complete/queued or not approved). Start queue from the main window.'
  if errors:messagebox.showwarning('Queue',msg+'\n'+'\n'.join(errors[:8]),parent=w)
  else:messagebox.showinfo('Queue',msg,parent=w)
  refresh()
 row=ttk.Frame(lib);row.pack(fill='x',pady=8)
 for name,fn in [('Open selected',pick),('Surprise me',rand),('Generate new variation',fresh),('Queue checked previews',enqueue)]:ttk.Button(row,text=name,command=fn,style='Accent.TButton' if name=='Queue checked previews' else 'TButton').pack(side='left',padx=4)
 def review():
  e=current()
  if not e:return
  try:
   p=plans[str(e['id'])];rec=studio.history.preview(p,studio.device.get())
   if not rec:raise ValueError('No completed preview for this project/device.')
   studio.review_record(rec,play=True)
  except Exception as exc:messagebox.showerror('Review preview',str(exc),parent=w)
 def approve():
  e=current()
  if not e:return
  rec=studio.history.preview(plans[str(e['id'])],studio.device.get())
  if not rec:return messagebox.showinfo('Approval','Complete and review this preview first.',parent=w)
  studio.preview_record=rec;studio.approve_preview();refresh()
 def play_final():
  from studio import open_file
  e=current()
  if not e:return
  path=studio.history.final(plans[str(e['id'])],studio.device.get())
  if path:open_file(path)
  else:messagebox.showinfo('Final','No finished final for this project/device.',parent=w)
 actions=ttk.Frame(lib);actions.pack(fill='x',pady=(0,5))
 for label,fn in [('Play preview',review),('Approve highlighted + queue final',approve),('Queue checked approved finals',lambda:enqueue(True)),('Play final',play_final),('Refresh status',refresh)]:ttk.Button(actions,text=label,command=fn).pack(side='left',padx=3)
 def double(event):
  iid=tree.identify_row(event.y)
  if iid:
   if tree.identify_column(event.x)=='#0':return click(event)
   use(lookup[iid])
  return 'break'
 tree.bind('<Double-1>',double)
 def detail(_=None):
  e=current()
  if e:detail_label.config(text=e['scope']+' | '+e['validation'])
 tree.bind('<<TreeviewSelect>>',detail)
 ttk.Label(build,text='Build a new comparison',font=('Segoe UI',19,'bold')).pack(anchor='w',pady=(0,10))
 v={};boxes={}
 for key,val,choices in [('Family','rigid',list(FAMILIES)),('Apparatus','single drop',list(options('rigid'))),('Material','glass',list(material_options('rigid'))),('Fixture','oak',list(FIXTURES)),('Duration','12-18 seconds',list(FORMATS)),('Levels','0,25,50,75,100',None),('Sample scale','1.0',None),('Actuator scale','1.0',None)]:
  row=ttk.Frame(build);row.pack(fill='x',pady=4);ttk.Label(row,text=key,width=20).pack(side='left');v[key]=tk.StringVar(value=val)
  widget=ttk.Combobox(row,textvariable=v[key],values=choices,state='readonly') if choices else ttk.Entry(row,textvariable=v[key]);widget.pack(side='left',fill='x',expand=True);boxes[key]=widget
 desc=ttk.Label(build,text='',wraplength=800);desc.pack(fill='x',pady=10)
 def change(*_):
  f=v['Family'].get();boxes['Apparatus'].config(values=options(f));v['Apparatus'].set(options(f)[0]);boxes['Material'].config(values=material_options(f));v['Material'].set(material_options(f)[0]);boxes['Fixture'].config(values=('steel',) if f=='brush' else FIXTURES);v['Fixture'].set('steel');v['Levels'].set('100,75,50,25,0' if descending(f,v['Material'].get()) else '0,25,50,75,100');desc.config(text=SCOPE.get(f,'Bullet rigid spheres and static fixtures' if f=='rigid' else 'Spring bristles; one-way probe contact'))
 v['Family'].trace_add('write',change);change()
 def make(save=False):
  try:
   p=generate(v['Family'].get(),v['Apparatus'].get(),v['Material'].get(),v['Fixture'].get(),v['Duration'].get(),tuple(map(float,v['Levels'].get().split(','))),float(v['Sample scale'].get()),float(v['Actuator scale'].get()))
   if save:
    file=filedialog.asksaveasfilename(parent=w,defaultextension='.json',initialfile='experiment.json',filetypes=[('JSON','*.json')])
    if file:save_json(file,p)
   studio.set_plan(p);studio.validate_ui();w.destroy()
  except Exception as e:messagebox.showerror('Unsupported settings',str(e),parent=w)
 ttk.Button(build,text='Build and open in editor',command=make,style='Accent.TButton').pack(anchor='w',pady=5)
 ttk.Button(build,text='Save JSON and open',command=lambda:make(True)).pack(anchor='w')
