"""Blender rigid scene worker. Only validated data; no generated code."""
import bpy,sys,json,math
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scene_schema import MATERIALS
from physics_audit import sphere_box_penetration
P=json.loads(Path(sys.argv[sys.argv.index('--')+1]).read_text());out=Path(P['output']);shot=P['shot'];fps=P['fps'];N=P['frames']
def log(s):print('NULL '+str(s),flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True);S=bpy.context.scene
S.frame_start=1;S.frame_end=N;S.render.fps=fps;S.gravity=(0,0,-shot['gravity'])
def mat(key,color=None):
 d=MATERIALS[key];m=bpy.data.materials.new(key);m.use_nodes=True;n=m.node_tree.nodes.get('Principled BSDF')
 n.inputs['Base Color'].default_value=(*(color or d['color']),1);n.inputs['Roughness'].default_value=d['rough'];n.inputs['Metallic'].default_value=d['metal'];n.inputs['Transmission Weight'].default_value=d['trans'];n.inputs['IOR'].default_value=d['ior']
 if key in ('wood','stone','foam'):
  nodes=m.node_tree.nodes;links=m.node_tree.links;noise=nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=85 if key!='wood' else 11;noise.inputs['Detail'].default_value=2
  bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.18;bump.inputs['Distance'].default_value=.025;links.new(noise.outputs['Fac'],bump.inputs['Height']);links.new(bump.outputs['Normal'],n.inputs['Normal'])
 return m
def activate(o):
 bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
def build(d):
 if d['shape']=='sphere':bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=32,radius=d['radius'],location=d['position'])
 else:
  bpy.ops.mesh.primitive_cube_add(size=1,location=d['position']);bpy.context.object.dimensions=d['size'];bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 o=bpy.context.object;o.name=d['id'];o.rotation_euler=[math.radians(x) for x in d['rotation']];o.data.materials.append(mat(d['material'],d.get('color')))
 if d['shape']=='sphere':
  for f in o.data.polygons:f.use_smooth=True
 else:
  b=o.modifiers.new('Rounded edges','BEVEL');b.width=min(.025,min(d['size'])*.15);b.segments=3;o.modifiers.new('Normals','WEIGHTED_NORMAL')
 activate(o);bpy.ops.rigidbody.object_add();r=o.rigid_body;r.type='PASSIVE' if d['motion']=='static' else 'ACTIVE';r.kinematic=d['motion']=='kinematic';r.collision_shape=d['shape'].upper();r.mass=d.get('mass',1);r.friction=d.get('friction',.4);r.restitution=d.get('restitution',.65);r.use_margin=True;r.collision_margin=.002;r.linear_damping=.025;r.angular_damping=.05
 if d['motion']=='kinematic':
  for k in d['keyframes']:
   o.location=k['position'];o.rotation_euler=[math.radians(x) for x in k['rotation']];f=1+k['time']*fps;o.keyframe_insert('location',frame=f);o.keyframe_insert('rotation_euler',frame=f)
  try:
   for fc in o.animation_data.action.fcurves:
    for kp in fc.keyframe_points:kp.interpolation='LINEAR'
  except (AttributeError,TypeError):pass
 return o
objects={};defs={}
base={'id':'__floor','shape':'box','motion':'static','material':shot['floor_material'],'position':[0,0,-.12],'rotation':[0,0,0],'size':[14,14,.24],'friction':MATERIALS[shot['floor_material']]['friction'],'restitution':1,'mass':1}
for d in [base]+shot['objects']:
 objects[d['id']]=build(d);defs[d['id']]=d
dynamics=[k for k,d in defs.items() if d['motion']=='dynamic']
S.rigidbody_world.substeps_per_frame=max(12,min(40,math.ceil(480/fps)));S.rigidbody_world.solver_iterations=80;S.rigidbody_world.point_cache.frame_end=N
# Subtle plain-wall stage beyond the physical plate.
bg={'Warm beige':(.69,.65,.58),'Light grey':(.65,.66,.67),'Off-white':(.85,.83,.78),'Charcoal':(.10,.105,.115),'Muted blue':(.38,.48,.58)}[P['background']]
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.26));bpy.context.object.data.materials.append(mat('ceramic',bg))
S.world=bpy.data.worlds.new('Studio');S.world.use_nodes=True;S.world.node_tree.nodes.get('Background').inputs[0].default_value=(.75,.75,.75,1);S.world.node_tree.nodes.get('Background').inputs[1].default_value=.55
def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
def light(loc,power,size):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=power;o.data.shape='DISK';o.data.size=size;aim(o,(0,0,1.5))
light((-4,-4,7),1600,5);light((4,-1,6),1150,4);light((0,5,5),1700,3)
# Cache simulation and measure near-contact onset and moving contact. Sphere-to-OBB and sphere-to-sphere only.
old={};oldvel={};oldervel={};history=[];contacts={};last_roll={};last_impact={};old_gap={};events=[];pair_rows={};worst=0.;violations=[];initial=[]
def gap_normal(a,b,matrices):
 d=defs[a];other=defs[b];center=matrices[a].translation;mx=matrices[b];r=d['radius']
 if other['shape']=='sphere':
  diff=center-mx.translation;dist=diff.length
  return dist-r-other['radius'],diff.normalized() if dist>1e-8 else Vector((0,0,1))
 local=mx.inverted()@center;h=[x/2 for x in other['size']];nearest=Vector([max(-h[i],min(h[i],local[i])) for i in range(3)]);v=local-nearest
 gap=-sphere_box_penetration(local,h,r)
 if v.length<1e-8:
  i=min(range(3),key=lambda j:h[j]-abs(local[j]));v=Vector([0,0,0]);v[i]=1 if local[i]>=0 else -1
 return gap,(mx.to_3x3()@v).normalized()
def cue(t,a,b,typ,strength,pan):
 events.append(dict(time=round(t,6),a=defs[a]['material'],b=defs[b]['material'],objects=[a,b],kind=typ,strength=round(min(1.2,max(0.,strength)),5),pan=round(max(-.5,min(.5,pan)),4),source='sampled rigid closest-visible-contact v3'))
log('SOLVING '+shot['label'])
for f in range(1,N+1):
 S.frame_set(f);dg=bpy.context.evaluated_depsgraph_get()
 mats={k:o.evaluated_get(dg).matrix_world.copy() for k,o in objects.items()};history.append(mats)
 pos={k:m.translation.copy() for k,m in mats.items()};vel={k:(pos[k]-old[k])*fps if k in old else Vector((0,0,0)) for k in pos}
 frame_pairs={}
 for a in dynamics:
  if pos[a].length>40 or pos[a].z<-1 or not all(math.isfinite(q) for q in pos[a]):violations.append(f'{a} escaped simulation at frame {f}')
  for b in objects:
   if a==b or (b in dynamics and a>b):continue
   gap,n=gap_normal(a,b,mats);pair=(a,b);radius=defs[a]['radius'];worst=max(worst,-gap)
   if f==1 and gap<-.012:initial.append(f'{a} overlaps {b} at start')
   if gap< -max(.035,radius*.18):violations.append(f'{a}/{b} penetration {-gap:.3f} m at frame {f}')
   isnear=gap<max(.022,radius*.12);prev=contacts.get(pair,False)
   # Sample relative motion, not discrete repeated roll triggers. Aggregate contact per material pair.
   mp=tuple(sorted((defs[a]['material'],defs[b]['material'])));rv=vel[a]-vel[b]
   tangent=(rv-rv.dot(n)*n).length;strength=0.
   if f>1 and -.035<=gap<=max(.045,radius*.18) and abs(rv.dot(n))<.65 and tangent>.045:
    strength=min(1.,(tangent-.045)/.95)**.6
   pan=max(-.4,min(.4,pos[a].x*.15))
   prevrow=frame_pairs.get(mp,(0.,100.,0.))
   frame_pairs[mp]=(max(prevrow[0],strength),min(prevrow[1],abs(gap)),pan if strength>=prevrow[0] else prevrow[2])
   if f>1:
    before=oldvel.get(a,rv)-oldvel.get(b,Vector((0,0,0)))
    incoming=max(0.,-before.dot(n));outgoing=rv.dot(n)
    now=(f-1)/fps;prior=old_gap.get(pair,gap)
    # A bounce may reverse direction entirely between frames. Use the local
    # normal reversal plus a conservative reachable-distance test.
    reachable=max(.028,radius*.12,(incoming+max(0.,outgoing))/fps+.006)
    reversal=incoming>.16 and outgoing>-.045 and outgoing+incoming>.25 and min(gap,prior)<=reachable
    onset=isnear and not prev and max(incoming,-rv.dot(n))>.19
    if (reversal or onset) and now-last_impact.get(pair,-10)>=max(.045,1.5/fps):
     t=now
     if reversal:
      t=now if abs(gap)<=abs(prior) else max(0.,now-1/fps)
     elif prior>0 and gap<prior:
      t=now if abs(gap)<=abs(prior) else max(0.,now-1/fps)
     earlier=oldervel.get(a,before)-oldervel.get(b,Vector((0,0,0)))
     strength=max(incoming,-rv.dot(n),-earlier.dot(n),0.)/3.8
     cue(t,a,b,'impact',strength,pos[a].x*.15);last_impact[pair]=now
    elif tangent>.23 and isnear and now-last_roll.get(pair,-10)>.36:
     cue(now,a,b,'roll',tangent/3,pos[a].x*.15);last_roll[pair]=now
   old_gap[pair]=gap
   contacts[pair]=isnear
 for mp,row in frame_pairs.items():
  if mp not in pair_rows:pair_rows[mp]=[[0.,100.,0.]]*(f-1)
  pair_rows[mp].append([round(x,5) for x in row])
 for mp in pair_rows:
  if mp not in frame_pairs:pair_rows[mp].append([0.,100.,0.])
 old=pos;oldervel=oldvel;oldvel=vel
report=dict(status='FAIL' if initial or violations else 'PASS',scope='sampled sphere-to-oriented-box and sphere-to-sphere positions; no continuous collision or force guarantee',frames=N,max_penetration_m=round(worst,5),violations=(initial+violations)[:35],events=len(events))
(out/'preflight.json').write_text(json.dumps(report,indent=2));(out/'audio_events.json').write_text(json.dumps(events,indent=2));(out/'solver.json').write_text(json.dumps(dict(solver='Bullet rigid spheres, static/kinematic sphere or box fixtures',value=None)))
(out/'continuous_contacts.json').write_text(json.dumps({'version':2,'fps':fps,'scope':'sampled relative tangential velocity and sphere-to-surface separation, material-pair aggregate','pairs':[{'materials':list(k),'rows':v} for k,v in pair_rows.items()]}))
log(f"PREFLIGHT {report['status']} | {len(events)} sound contacts")
if report['status']=='FAIL':raise RuntimeError((initial+violations)[0])
if P.get('audio_only'):sys.exit(0)
# Frame bounding extents including actual trajectories, excluding studio stage.
xs=[];ys=[];zs=[]
for h in history:
 for k,d in defs.items():
  if k=='__floor':continue
  center=h[k].translation;r=d['radius'] if d['shape']=='sphere' else math.sqrt(sum(x*x for x in d['size']))/2
  xs.extend([center.x-r,center.x+r]);ys.extend([center.y-r,center.y+r]);zs.extend([max(0,center.z-r),center.z+r])
target=Vector(((min(xs)+max(xs))/2,(min(ys)+max(ys))/2,(min(zs)+max(zs))/2))
bpy.ops.object.camera_add(location=target+Vector((2,-10,4.5)));cam=bpy.context.object;aim(cam,target);S.camera=cam;cam.data.type='ORTHO'
span=max(max(zs)-min(zs)+.7,(max(xs)-min(xs)+.38)*1.55,(max(ys)-min(ys)+.4)*.75,3.0);cam.data.ortho_scale=span*(1.28 if P['aspect']=='9:16' else 1.05);cam.data.shift_y=.035
from signature_type import draw
from render_titles import shot_title
sample=next(d for d in shot['objects'] if d['motion']=='dynamic')
heading,_,main=shot['label'].partition(' | ')
draw(S,cam,P['aspect'],P['background'],main or heading,shot_title(shot),sample['color'])
dev=P['device'];S.render.engine='CYCLES';S.cycles.samples=P['samples'];S.cycles.max_bounces=7;S.cycles.transmission_bounces=5;S.cycles.use_denoising=(sys.platform=='win32');S.render.use_persistent_data=True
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
 if sys.platform=='win32':
  S.cycles.use_denoising=True
  if S.cycles.device=='GPU':
   try:S.cycles.denoiser='OPTIX'
   except (TypeError,AttributeError):pass
   if hasattr(S.cycles,'denoising_use_gpu'):S.cycles.denoising_use_gpu=True
log('DEVICE '+(S.cycles.device if S.render.engine=='CYCLES' else S.render.engine))
S.render.resolution_x=P['width'];S.render.resolution_y=P['height'];S.render.resolution_percentage=100;S.render.image_settings.file_format='PNG'
S.frame_set(1)
for k in dynamics:
 activate(objects[k]);bpy.ops.rigidbody.object_remove()
for f in range(1,N+1):
 S.frame_set(f)
 for k in dynamics:objects[k].matrix_world=history[f-1][k]
 bpy.context.view_layer.update();S.render.filepath=str(out/f'frame-{f:05d}.png');bpy.ops.render.render(write_still=True);log(f'FRAME {f}/{N}')
(out/'events.json').write_text(json.dumps([[x['time'],x['strength']] for x in events if x['kind']=='impact']))
log('WORKER COMPLETE')
