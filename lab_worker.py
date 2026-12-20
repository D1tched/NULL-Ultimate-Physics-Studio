"""Blender visualization of lab_solver trajectories; preflight before rendering."""
import bpy,sys,json,math
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from lab_solver import solve
from scene_schema import MATERIALS
from material_catalog import CATALOG
P=json.loads(Path(sys.argv[sys.argv.index('--')+1]).read_text());out=Path(P['output']);s=P['shot'];fps=P['fps'];N=P['frames']
def log(v):print('NULL '+str(v),flush=True)
log('SOLVING '+s['label']);a=solve(s,fps,N)
for name,data in [('preflight',a['report']),('audio_events',a['events']),('continuous_contacts',a['trace']),('solver',{'solver':a['report']['scope']})]:
 (out/(name+'.json')).write_text(json.dumps(data,indent=2))
log('PREFLIGHT '+a['report']['status'])
if a['report']['status']!='PASS':raise RuntimeError('Sampled node penetration exceeded tolerance')
if P.get('audio_only'):sys.exit(0)
bpy.ops.wm.read_factory_settings(use_empty=True);S=bpy.context.scene
S.frame_start=1;S.frame_end=N;S.render.fps=fps
def mat(name,color=None):
 d=MATERIALS.get(name);g=CATALOG.get(name,{}).get('family','')
 if d is None:
  col={'gel':(.46,.025,.68),'elastic':(.02,.55,.26),'liquid':(.025,.38,.72),'complex_fluid':(.78,.27,.025),'granular':(.72,.42,.11),'fibrous':(.065,.32,.72),'porous':(.9,.13,.22),'metal':(.52,.56,.62)}.get(g,(.48,.1,.3))
  d=dict(color=col,rough=.22 if g in ('gel','liquid','complex_fluid') else .58,metal=.7 if g=='metal' else 0,trans=.28 if g in ('gel','liquid','complex_fluid') else 0,ior=1.43)
 m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes.get('Principled BSDF')
 for k,v in [('Base Color',(*(color or d['color']),1)),('Roughness',d['rough']),('Metallic',d['metal']),('Transmission Weight',d['trans']),('IOR',d['ior'])]:n.inputs[k].default_value=v
 if g in ('fibrous','porous','granular') or name in ('oak','concrete'):
  ns=m.node_tree.nodes;ls=m.node_tree.links;noise=ns.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=85;b=ns.new('ShaderNodeBump');b.inputs['Strength'].default_value=.20;b.inputs['Distance'].default_value=.025;ls.new(noise.outputs['Fac'],b.inputs['Height']);ls.new(b.outputs['Normal'],n.inputs['Normal'])
 return m
bg={'Warm beige':(.69,.65,.58),'Light grey':(.65,.66,.67),'Off-white':(.85,.83,.78),'Charcoal':(.10,.105,.115),'Muted blue':(.38,.48,.58)}[P['background']]
def cube(name,xyz,size,ma,bevel=.04):
 bpy.ops.mesh.primitive_cube_add(size=1,location=xyz);o=bpy.context.object;o.name=name;o.dimensions=size;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(ma)
 if bevel:
  b=o.modifiers.new('Machined edges','BEVEL');b.width=min(bevel,min(size)*.2);b.segments=3;o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def sphere(name,xyz,r,ma):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16,radius=r,location=xyz);o=bpy.context.object;o.name=name;o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
floor=mat(s['fixture']);specimen=mat(s['material']);stage=mat(s['fixture']);stage.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=max(.38,stage.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value);cube('Test platform',(0,0,-.16),(8.5,8.5,.32),stage)
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.34));bpy.context.object.data.materials.append(mat('Backdrop',bg))
obs=[]
for i,(kind,c,r) in enumerate(a['fixtures'][0]):obs.append(sphere('Probe '+str(i),c,r,floor) if kind=='sphere' else cube('Platen',c,r,floor,.025))
particles=[];mesh=None;meta=None;grips=[]
# Anchor widgets follow the actual fixed nodes. These are visualization of constraints, not additional contacts.
if a['pins'].any():
 import numpy as np
 points=a['history'][0];pin_ids=np.flatnonzero(a['pins'])
 for sign in (-1,1):
  ids=pin_ids[np.sign(points[pin_ids,0])==sign]
  if len(ids):
   c=points[ids].mean(axis=0);dy=max(.18,float(np.ptp(points[ids,1]))+.12)
   grip=cube('Constraint grip',c,(.12,dy,.12),floor,.015);grips.append((grip,ids))
   if s['recipe']=='drape':cube('Rear support',(float(c[0]),float(c[1])+.08,float(c[2])/2),(.075,.075,float(c[2])),floor,.008)

if a['particles']:
 if a['liquid']:
  meta=bpy.data.metaballs.new('Cohesive particle surface');meta.resolution=.075;meta.render_resolution=.055;meta.threshold=.65
  ob=bpy.data.objects.new('Liquid proxy surface',meta);S.collection.objects.link(ob);meta.materials.append(specimen)
  for p in a['history'][0]:
   e=meta.elements.new();e.co=p;e.radius=a['radius']*1.65
 else:
  first=sphere('Grain 0',a['history'][0][0],a['radius'],specimen);particles=[first]
  for i,p in enumerate(a['history'][0][1:],1):
   o=first.copy();o.data=first.data;o.location=p;S.collection.objects.link(o);particles.append(o)
else:
 mesh=bpy.data.meshes.new('Deformable sample');mesh.from_pydata(a['history'][0].tolist(),[],a['faces']);mesh.update();o=bpy.data.objects.new('Constraint specimen',mesh);S.collection.objects.link(o);mesh.materials.append(specimen)
 for poly in mesh.polygons:poly.use_smooth=True
 if s['family']=='cloth' or s['recipe'] in ('drape','stretch','asymmetric stretch'):
  mod=o.modifiers.new('Membrane thickness','SOLIDIFY');mod.thickness=.025
 # Keep surface near simulated nodes, avoid uncontrolled smoothing penetration.
 mod=o.modifiers.new('Soft surface','SUBSURF');mod.levels=1;mod.render_levels=1
def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
def light(loc,w,size):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=w;o.data.shape='DISK';o.data.size=size;aim(o,(0,0,1))
S.world=bpy.data.worlds.new('Studio');S.world.use_nodes=True;S.world.node_tree.nodes['Background'].inputs[0].default_value=(.8,.8,.8,1);S.world.node_tree.nodes['Background'].inputs[1].default_value=.45
light((-3,-4,6),1200,4);light((4,-1,6),950,3);light((0,5,5),1300,3)
import numpy as np
xyz=np.concatenate(a['history'],axis=0);mi=xyz.min(axis=0);ma=xyz.max(axis=0)
for ff in a['fixtures']:
 for k,c,r in ff:
  ext=np.array([r]*3 if k=='sphere' else np.array(r)/2);mi=np.minimum(mi,np.array(c)-ext);ma=np.maximum(ma,np.array(c)+ext)
target=Vector(((mi[0]+ma[0])/2,(mi[1]+ma[1])/2,(mi[2]+ma[2])/2))
bpy.ops.object.camera_add(location=target+Vector((2,-10,5)));cam=bpy.context.object;aim(cam,target);S.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=max(3.4,(ma[0]-mi[0]+.6)*1.8,(ma[1]-mi[1]+.5)*1.35,(ma[2]-mi[2]+.9)*1.25);cam.data.shift_y=.04
if s['family'] in ('jelly','compression','cloth','elastic','granular','mixed'):
 target=Vector((0,0,1.35));cam.location=target+Vector((2,-10,5));aim(cam,target);cam.data.ortho_scale=7.1 if P['aspect']=='9:16' else 5.1
from signature_type import draw
from render_titles import shot_title
heading,_,main=s['label'].partition(' | ')
draw(S,cam,P['aspect'],P['background'],main or heading,shot_title(s),tuple(specimen.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value[:3]), 'Approximate model' if s['family'] in ('liquid','magnetic','mixed') else None)
S.render.engine='CYCLES';S.cycles.samples=P['samples'];S.cycles.max_bounces=7;S.cycles.transmission_bounces=5;S.cycles.use_denoising=(sys.platform=='win32');S.render.use_persistent_data=True
dev=P['device']
if dev=='EEVEE':
 try:S.render.engine='BLENDER_EEVEE_NEXT'
 except TypeError:S.render.engine='BLENDER_EEVEE'
elif dev in ('AUTO','OPTIX'):
 try:
  prefs=bpy.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX';prefs.get_devices();devices=[d for d in prefs.devices if d.type=='OPTIX']
  if not devices:raise RuntimeError('No OptiX device')
  for d in prefs.devices:d.use=d.type=='OPTIX'
  S.cycles.device='GPU'
 except Exception:
  if dev=='OPTIX':raise
  S.cycles.device='CPU'
if P.get('optimization') and S.render.engine=='CYCLES':
 S.cycles.use_adaptive_sampling=True;S.cycles.adaptive_threshold=.045 if P['optimization']=='Intelligent Quality' else .065
S.render.resolution_x=P['width'];S.render.resolution_y=P['height'];S.render.resolution_percentage=100;S.render.image_settings.file_format='PNG'
if sys.platform!='win32':S.render.threads_mode='FIXED';S.render.threads=4
for f in ([int(P['qa_sample_frame'])] if 'qa_sample_frame' in P else range(N)):
 S.frame_set(f+1);p=a['history'][f]
 for o,(_,c,_) in zip(obs,a['fixtures'][f]):o.location=c
 for grip,ids in grips:grip.location=p[ids].mean(axis=0)
 if meta:
  for e,v in zip(meta.elements,p):e.co=v
 elif particles:
  for o,v in zip(particles,p):o.location=v
 else:
  mesh.vertices.foreach_set('co',p.astype('float32').ravel());mesh.update()
 bpy.context.view_layer.update();S.render.filepath=str(out/f'frame-{f+1:05d}.png');bpy.ops.render.render(write_still=True);log(f'FRAME {f+1}/{N}')
log('WORKER COMPLETE')
