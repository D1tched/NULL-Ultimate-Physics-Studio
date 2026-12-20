"""CPU position-based experimental models. NumPy is bundled in Blender.
Stable fixed substeps, constraint projection and contact telemetry; no hidden animated deformation."""
import numpy as np, math
from lab_schema import SCOPE
def smooth(x):x=np.clip(x,0.,1.);return x*x*(3-2*x)
def setup(s):
 f,r,m=s['family'],s['recipe'],s['material'];size=s['size'];level=s['level']/100
 particles=f in ('liquid','granular','magnetic') or f=='mixed' and r in ('splitter','channel','obstacle')
 sheet=f=='cloth' or f=='elastic' and 'stretch' in r or f=='mixed' and (m=='cotton' or r=='drape')
 if particles:
  rad=.105*size if f!='liquid' and m not in ('honey','water') else .105*size
  n=(4,4,5) if f=='granular' or f=='mixed' and m in ('dry_sand','glass_beads') else (5,4,4);spacing=(2.08+(.36*(1-level) if f=='granular' else 0))*rad
  p=np.array([(i*spacing,j*spacing,k*spacing) for i in range(n[0]) for j in range(n[1]) for k in range(n[2])],float);p-=p.mean(axis=0);p[:,2]+=2.25+.35*(s['drive']-1)
  p[:,0]-=.45*s['drive'] if r in ('channel','sweep') else 0
  if f=='magnetic':p[:,2]-=1.53;p[:,0]-=(1.8 if r=='dual attract' else 1.5) if r!='sweep' else -.85
  return p,[],np.empty((0,2),int),rad,np.zeros(len(p),bool),True
 nx,ny,nz=(13,11,1) if sheet else (7,5,5) if s['geometry']=='brick' else (6,6,5)
 dx=.18*size if sheet else .21*size
 p=np.array([(i*dx,j*dx,k*dx) for i in range(nx) for j in range(ny) for k in range(nz)],float);p-=p.mean(axis=0)
 p[:,2]+=(1.75+.35*(s['drive']-1)) if sheet or r in ('drop','ridge') else .75
 ind=lambda i,j,k:(i*ny+j)*nz+k
 edges=[];faces=[]
 for i in range(nx):
  for j in range(ny):
   for k in range(nz):
    a=ind(i,j,k)
    for di,dj,dk in ((1,0,0),(0,1,0),(0,0,1),(1,1,0),(1,-1,0),(1,0,1),(0,1,1),(1,1,1),(1,-1,1),(2,0,0),(0,2,0),(0,0,2)):
     b=(i+di,j+dj,k+dk)
     if 0<=b[0]<nx and 0<=b[1]<ny and 0<=b[2]<nz:edges.append((a,ind(*b)))
    if i<nx-1 and j<ny-1 and (k==0 or k==nz-1):
     faces.append((a,ind(i+1,j,k),ind(i+1,j+1,k),ind(i,j+1,k)) if k else (a,ind(i,j+1,k),ind(i+1,j+1,k),ind(i+1,j,k)))
    if nz>1 and i<nx-1 and k<nz-1 and j in (0,ny-1):
     face=(a,ind(i+1,j,k),ind(i+1,j,k+1),ind(i,j,k+1));faces.append(face if j==0 else face[::-1])
    if nz>1 and j<ny-1 and k<nz-1 and i in (0,nx-1):
     face=(a,ind(i,j+1,k),ind(i,j+1,k+1),ind(i,j,k+1));faces.append(face if i==nx-1 else face[::-1])
 pins=np.zeros(len(p),bool)
 if r in ('stretch','asymmetric stretch'):
  pins=(np.abs(p[:,0])>np.max(abs(p[:,0]))-.001)
 elif r=='sphere press' and sheet:
  pins=(np.abs(p[:,0])>np.max(abs(p[:,0]))-.001)&(np.abs(p[:,1])>np.max(abs(p[:,1]))-.001)
 elif r=='drape':
  pins=(p[:,1]>np.max(p[:,1])-.001) & (abs(p[:,0])>np.max(abs(p[:,0]))-.001)
 return p,faces,np.asarray(edges,int),.025,pins,False
def fixtures(s,t,dur):
 r=s['recipe'];u=t/max(dur,1e-9);drive=s['drive'];size=s['size'];cycle=smooth(u/.32)-smooth((u-.57)/.35)
 if r in ('sphere press','double press','platen'):
  sheet=s['family']=='cloth' or s['family']=='mixed' and s['material']=='cotton'
  soft=1-s['level']/100 if sheet or s['family']=='elastic' or s['family']=='mixed' and s['material']=='rubber' else s['level']/100
  top=2.78 if sheet else 2.23
  # Same calibrated load proxy: compliance sets travel. Full soft endpoint
  # reaches near floor; stiff endpoint stops at first contact, not inside specimen.
  sample_top=1.75+.35*(drive-1) if sheet else .75+.42*size
  rr=.09 if r=='platen' else .42 if r=='double press' else .56
  clearance=.08 if sheet else .16*size
  target=rr+clearance+(sample_top-clearance)*(1-soft)**1.15
  z=top+(target-top)*float(cycle)
  if r=='platen':return [('box',(0,0,z),(2.0,2.0,.18))]
  if r=='double press':return [('sphere',(-.44,0,z),.42),('sphere',(.44,0,z),.42)]
  return [('sphere',(0,0,z),.56)]
 if r in ('ridge','drape','obstacle'):return [('sphere',(0,0,.53),.53)]
 if r=='splitter':return [('sphere',(0,0,.95),.43)]
 if r=='channel':return [('sphere',(.37,0,.55),.54),('sphere',(-.55,0,.78),.40)]
 if r=='attract':return [('sphere',(0,0,.45),.31)]
 if r=='sweep':return [('sphere',(-1.1+2.2*float(smooth(u/.92)),0,.42),.31)]
 if r=='dual attract':return [('sphere',(-.65,0,.42),.31),('sphere',(.65,0,.42),.31)]
 return []
def project(p,kind,c,rad,particle_radius):
 c=np.asarray(c);q=p-c
 if kind=='sphere':
  d=np.linalg.norm(q,axis=1);normal=q/np.maximum(d[:,None],1e-8);normal[d<1e-8]=(0,0,1);gap=d-rad-particle_radius
 else:
  h=np.asarray(rad)/2;v=np.abs(q)-h;outer=np.maximum(v,0);d=np.linalg.norm(outer,axis=1);gap=d+np.minimum(0,np.max(v,axis=1))-particle_radius
  normal=np.sign(q)*outer/np.maximum(d[:,None],1e-8)
  inside=d<1e-8;axis=np.argmax(v,axis=1);normal[inside]=0;normal[np.where(inside)[0],axis[inside]]=np.where(q[np.where(inside)[0],axis[inside]]>=0,1,-1)
 mask=gap<0;p[mask]-=normal[mask]*gap[mask,None]
 return gap,normal,mask
def solve(s,fps,frames):
 if s['family']=='liquid' or s['family']=='mixed' and s['material'] in ('water','honey'):raise RuntimeError('Liquid shots require native Mantaflow via fluid_worker.py; particle proxy disabled.')
 p,faces,edges,rad,pins,particles=setup(s);initial=p.copy();vel=np.zeros_like(p);n=len(p);f=s['family'];r=s['recipe'];m=s['material'];level=s['level']/100
 liquid=f=='liquid' or f=='mixed' and m in ('honey','water');granular=f=='granular' or f=='mixed' and not liquid and particles
 bias={'gelatin':1.,'agar':.82,'silicone_gel':1.1,'hydrogel':.9,'putty':.68,'rubber':1.,'silicone':.91,'tpu':1.13,'neoprene':.84,'latex':.95,'cotton':1.,'silk':.77,'denim':1.15,'felt':.82,'sponge':.69,'memory_foam':.54,'eva_foam':.95,'expanded_polystyrene':1.14,'cardboard':1.2,'open_cell_foam':.61}.get(m,1.)
 from scene_schema import MATERIALS
 fixture_friction=MATERIALS[s['fixture']]['friction']
 dur=frames/fps;sub=max(3,math.ceil(180/fps));dt=1/fps/sub;history=[];fix_history=[];events=[];rows=[];internal_rows=[];violations=[];maxpen=0.;max_pair_pen=0.;max_strain=0.;last_contact=0.;last_cue=-10;prior_hit=0.
 if len(edges):
  a,b=edges.T;rest=np.linalg.norm(p[a]-p[b],axis=1);degree=np.bincount(np.r_[a,b],minlength=n).clip(1)
 else:
  ia,ib=np.triu_indices(n,1)
 for frame in range(frames):
  moving=0.;active=0.;hit=0.;penetration=0.;internal_motion=0.;internal_contact=0
  for j in range(sub if frame else 0):
   t=((frame-1)*sub+j+1)*dt;old=p.copy();obs=fixtures(s,t,dur)
   vel[:,2]-=9.81*dt;vel*=math.exp(-(.7 if particles else .35)*dt)
   if f=='magnetic':
    for _,c,_ in obs:
     d=np.asarray(c)-p;dist=np.linalg.norm(d,axis=1);vel+=d/np.maximum(dist[:,None],.05)*np.minimum(36,1.5+level*18*{'steel_pellets':1.,'steel':.85,'cast_iron':.65}.get(m,1.)/(dist*dist+.3))[:,None]*dt
   p+=vel*dt
   anchor=initial.copy()
   if r in ('stretch','asymmetric stretch'):
    u=t/dur;cycle=float(smooth(u/.40)-smooth((u-.6)/.35));anchor[:,0]+=(np.sign(anchor[:,0]) if r=='stretch' else (anchor[:,0]>0))*cycle*s['drive']*.80*(1-level)**1.3
   stiff=(.92-.88*level**1.3) if f in ('jelly','compression') or f=='mixed' and m=='gelatin' else (.025+.95*level**1.6)
   stiff=min(.98,stiff*bias)
   for it in range(5 if not particles else 10):
    if len(edges):
     delta=p[b]-p[a];d=np.linalg.norm(delta,axis=1);c=delta*((d-rest)/np.maximum(d,1e-8)*stiff*.65)[:,None]
     for axis in range(3):p[:,axis]+=(np.bincount(a,c[:,axis],minlength=n)-np.bincount(b,c[:,axis],minlength=n))/degree
    if particles:
     delta=p[ib]-p[ia];d=np.linalg.norm(delta,axis=1);near=d<2*rad;forces=np.zeros_like(d);forces[near]=(d[near]-2*rad)*.60
     if liquid or granular and m in ('wet_sand','kinetic_sand'):
      band=(d>=2*rad)&(d<3.1*rad);forces[band]=(d[band]-2*rad)*(.008+.025*level if liquid else .002+.008*level**2)
     c=delta*(forces/np.maximum(d,1e-8))[:,None];engaged=forces!=0;cnt=np.bincount(np.r_[ia[engaged],ib[engaged]],minlength=n).clip(1)
     for axis in range(3):p[:,axis]+=(np.bincount(ia,c[:,axis],minlength=n)-np.bincount(ib,c[:,axis],minlength=n))/np.maximum(1,cnt*.7)
    p[pins]=anchor[pins]
    if (f=='cloth' or f=='mixed' and m=='cotton') and level>=.999: p[:]=initial
    ground=p[:,2]<rad;p[ground,2]=rad
    for k,c,rr in obs:project(p,k,c,rr,rad)
   # Last projection resolves collider penetration before recording.
   for _ in range(4):
    p[:,2]=np.maximum(p[:,2],rad)
    for k,c,rr in obs:project(p,k,c,rr,rad)
   p[:,2]=np.maximum(p[:,2],rad)
   vel=(p-old)/dt;vel*=np.minimum(1,5/np.maximum(np.linalg.norm(vel,axis=1),1e-8))[:,None];ground=p[:,2]<rad+.003
   vel[ground,:2]*=(1-.15*fixture_friction)*(.94-.20*level if liquid else max(.05,.97-.88*level-{'dry_sand':.02,'wet_sand':.12,'gravel':.08,'glass_beads':-.08,'steel_pellets':-.03,'kinetic_sand':.18}.get(m,0.)) if granular else .85)
   contact=ground.copy()
   for k,c,rr in obs:
    gap,normal,mask=project(p,k,c,rr,rad+.0015);contact|=gap<.006
    vn=np.sum(vel*normal,axis=1);hit=max(hit,float(np.max(np.where(mask,np.maximum(0,-vn),0))))
   p[:,2]=np.maximum(p[:,2],rad)
   if pins.any():
    moving=max(moving,float(np.mean(np.linalg.norm(vel[pins],axis=1)))*.45);active=max(active,.12)
   if granular and particles:
    delta=p[ib]-p[ia];near=np.linalg.norm(delta,axis=1)<2.2*rad;aa,bb=ia[near],ib[near]
    if len(aa):
     diff=(vel[bb]-vel[aa])*(.025+.38*level**2);deg=np.bincount(np.r_[aa,bb],minlength=n).clip(1)
     for axis in range(3):vel[:,axis]+=(np.bincount(aa,diff[:,axis],minlength=n)-np.bincount(bb,diff[:,axis],minlength=n))/deg
   if liquid:
    delta=p[ib]-p[ia];near=np.linalg.norm(delta,axis=1)<3.2*rad;aa,bb=ia[near],ib[near];diff=(vel[bb]-vel[aa])*min(.48,(.04+.42*level)*{'water':.55,'oil':.78,'glycerin':1.08,'liquid_soap':1.14,'paint':.93,'liquid_chocolate':1.22,'honey':1.35,'syrup':1.26,'slime':1.45,'oobleck':1.1,'ferrofluid':.8,'toothpaste':1.5}.get(m,1.));deg=np.bincount(np.r_[aa,bb],minlength=n).clip(1)
    for axis in range(3):vel[:,axis]+=(np.bincount(aa,diff[:,axis],minlength=n)-np.bincount(bb,diff[:,axis],minlength=n))/deg
   speed=np.linalg.norm(vel,axis=1);fraction=float(np.mean(contact))
   if contact.any():
    # Sparse real contact should remain audible; scale by active patch size
    # rather than dividing force/speed by all airborne nodes.
    contact_speed=float(np.mean(np.maximum(0,speed[contact]-.022)))
    moving=max(moving,contact_speed*math.sqrt(fraction)*1.75)
   active=max(active,fraction)
   if particles:
    close=np.linalg.norm(p[ia]-p[ib],axis=1)<2.06*rad
    if close.any():
     rel=np.linalg.norm(vel[ia[close]]-vel[ib[close]],axis=1)
     internal_motion=max(internal_motion,float(np.mean(np.maximum(0,rel-.018)))*min(1.,math.sqrt(int(close.sum())/n))*1.6)
     internal_contact=max(internal_contact,int(close.sum()))
   if len(edges):max_strain=max(max_strain,float(np.max(np.abs(np.linalg.norm(p[a]-p[b],axis=1)/rest-1))))
   if not np.all(np.isfinite(p)) or np.max(abs(p))>12 or np.max(abs(p[:,:2]))>4.15:raise RuntimeError('Unstable / escaped specimen')
  obs=fixtures(s,frame/fps,dur)
  for k,c,rr in obs:
   tmp=p.copy();gap,_,_=project(tmp,k,c,rr,rad);penetration=max(penetration,float(max(0,-gap.min())))
  maxpen=max(maxpen,penetration)
  if particles:
   gap=np.linalg.norm(p[ia]-p[ib],axis=1)-2*rad
   pp=max(0.,float(-gap.min()));max_pair_pen=max(max_pair_pen,pp)
   if pp>rad*.60:violations.append([frame,'particle overlap',round(pp,5)])
  if float(p[:,2].min())<rad-.005:violations.append([frame,'floor penetration'])
  if penetration>.04:violations.append([frame,round(penetration,5)])
  # Contact-area onsets and distinct load pulses. No force-only magnetic cue.
  if (active>last_contact+.025 or (hit>.32 and hit>prior_hit+.22 and active>.005)) and frame/fps-last_cue>.085:
   k='impact' if particles and not liquid else 'land' if liquid else 'press'
   events.append(dict(time=frame/fps,a=m,b=s['fixture'],kind=k,strength=min(.95,.07+max(0,active-last_contact)*.85+hit*.14),pan=0,source='solver contact onset or normal-load proxy'));last_cue=frame/fps
  prior_hit=hit
  rows.append([min(1,moving*.8),0 if active>.005 else 1,0]);last_contact=active
  internal_rows.append([min(.85,internal_motion*.65),0 if internal_contact else 1,0])
  history.append(p.copy());fix_history.append(obs)
 report=dict(status='FAIL' if violations else 'PASS',scope=SCOPE[f]+'; sampled node-to-fixture audit, not mesh self-contact',frames=frames,max_penetration_m=maxpen,max_particle_overlap_m=max_pair_pen,max_relative_link_strain=max_strain,violations=violations[:20],max_displacement=float(np.max(np.linalg.norm(history[-1]-initial,axis=1))),events=len(events))
 return dict(history=history,fixtures=fix_history,faces=faces,radius=rad,particles=particles,liquid=liquid,events=events,trace=dict(fps=fps,scope='simulated surface contact and motion',pairs=[dict(materials=[m,s['fixture']],rows=rows)]+([dict(materials=[m,m],rows=internal_rows)] if particles and m!=s['fixture'] else [])),report=report,pins=pins)
