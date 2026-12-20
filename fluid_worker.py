"""Native Blender Mantaflow liquid mesh; no particle-proxy fallback."""
import bpy,sys,json,math
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scene_schema import MATERIALS
from signature_type import draw
from render_titles import shot_title
P=json.loads(Path(sys.argv[sys.argv.index('--')+1]).read_text());out=Path(P['output']);s=P['shot'];fps=P['fps'];N=P['frames']
def log(x):print('NULL '+str(x),flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True);S=bpy.context.scene;S.frame_start=1;S.frame_end=N;S.render.fps=fps
def mat(name,col,rough=.25,trans=0,ior=1.45):
 m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes['Principled BSDF'];n.inputs['Base Color'].default_value=(*col,1);n.inputs['Roughness'].default_value=rough;n.inputs['Transmission Weight'].default_value=trans;n.inputs['IOR'].default_value=ior;return m
def activate(o):
 bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
def cube(name,xyz,size,ma=None):
 bpy.ops.mesh.primitive_cube_add(size=1,location=xyz);o=bpy.context.object;o.name=name;o.dimensions=size;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 if ma:o.data.materials.append(ma)
 return o
def sphere(name,xyz,r,ma):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=40,ring_count=24,radius=r,location=xyz);o=bpy.context.object;o.name=name;o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
def eff(o):
 activate(o);mo=o.modifiers.new('Liquid collision','FLUID');mo.fluid_type='EFFECTOR';mo.effector_settings.surface_distance=.001;return o
m=s['material'];base=MATERIALS[s['fixture']]
fixture=mat(s['fixture'],base['color'],base['rough'],base['trans'],base['ior'])
glass=mat('Transparent glass catcher',(.96,.98,1),.06,1,1.45)
color={'water':(.60,.85,.97),'honey':(.83,.30,.025),'oil':(.9,.68,.11),'glycerin':(.67,.85,.88),'liquid_chocolate':(.28,.085,.025),'paint':(.065,.28,.83),'syrup':(.76,.19,.045),'slime':(.11,.77,.18),'liquid_soap':(.16,.75,.65),'oobleck':(.8,.66,.38),'ferrofluid':(.045,.05,.06),'toothpaste':(.13,.65,.7)}[m]
trans=0.12 if m in ('paint','liquid_chocolate','oobleck','ferrofluid','toothpaste') else .93 if m=='water' else .65
liquid=mat(m,color,.08 if m=='water' else .16,trans,1.333 if m=='water' else 1.44)
# Glass catch basin and solid test piece. The solver collides with all actual basin walls.
eff(cube('Catch basin bottom',(0,0,.04),(3.2,2.35,.12),glass))
for x in (-1.56,1.56):eff(cube('Glass side',(x,0,.36),(.10,2.35,.72),glass))
for y in (-1.13,1.13):eff(cube('Glass wall',(0,y,.36),(3.2,.10,.72),glass))
r=s['recipe']
if r in ('pour','splitter'):eff(sphere('Solid target',(0,0,.67),.54,fixture))
elif r=='obstacle':
 eff(cube('Solid block',(0,0,.55),(1.15,.90,.78),fixture))
else:
 o=cube('Flow incline',(0,0,.65),(1.75,.95,.22),fixture);o.rotation_euler.y=.27;eff(o)
# A rounded, visible nozzle supplies a stream, not a falling cube.
src=sphere('Hidden liquid inflow',(-.15,0,2.25),.23,liquid);activate(src)
mo=src.modifiers.new('Liquid inflow','FLUID');mo.fluid_type='FLOW';fs=mo.flow_settings;fs.flow_type='LIQUID';fs.flow_behavior='INFLOW';fs.use_initial_velocity=True;fs.velocity_coord=(0,0,-.8);src.hide_render=True
fs.use_inflow=True;fs.keyframe_insert(data_path='use_inflow',frame=1);fs.keyframe_insert(data_path='use_inflow',frame=max(2,round(N*.56)));fs.use_inflow=False;fs.keyframe_insert(data_path='use_inflow',frame=max(3,round(N*.56)+1))
bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.27,depth=.28,location=(-.15,0,2.62));nozzle=bpy.context.object;nozzle.name='Glass spout';nozzle.data.materials.append(glass)
domain=cube('Native liquid mesh',(0,0,1.47),(3.6,2.65,3.0),liquid);activate(domain);mo=domain.modifiers.new('Mantaflow domain','FLUID');mo.fluid_type='DOMAIN';d=mo.domain_settings;d.domain_type='LIQUID';d.resolution_max=40 if P['width']<=540 else 64;d.cache_type='ALL';d.cache_frame_start=1;d.cache_frame_end=N;d.cache_directory=str((out/'fluid-cache').resolve());d.use_mesh=True;d.mesh_scale=2
# Relative viscosity scale, not measured rheology. At 0 use a low but nonzero liquid viscosity.
minimum={'water':1e-6,'oil':3e-5,'honey':.001,'glycerin':.0003,'syrup':.0005,'slime':.0005,'toothpaste':.001,'liquid_chocolate':.0005}.get(m,.00003)
v=10**(math.log10(minimum)+(math.log10(1.5)-math.log10(minimum))*s['level']/100)
exp=max(0,math.ceil(-math.log10(v)));d.viscosity_base=v*10**exp;d.viscosity_exponent=exp;d.use_diffusion=True;d.surface_tension=.4 if m=='water' else .8
d.timesteps_min=2;d.timesteps_max=6
# Save a real cache and fail explicitly if it cannot be baked.
log(f'MANTAFLOW viscosity {v:g} resolution {d.resolution_max}')
bpy.ops.wm.save_as_mainfile(filepath=str((out/'fluid-scene.blend').resolve()))
bpy.ops.fluid.bake_all()
cache=out/'fluid-cache'/'mesh'
if not cache.exists() or not any(cache.iterdir()):raise RuntimeError('Native liquid mesh bake unavailable; no proxy substitution.')
# Floor and lighting
bg=mat('Stage',(.66,.63,.57),.62);cube('Neutral backdrop',(0,0,-.11),(200,200,.1),bg)
def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
for loc,w,size in [((-3,-4,6),1500,4),((4,-1,6),1100,3),((0,5,5),1600,3)]:
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=w;o.data.shape='DISK';o.data.size=size;aim(o,(0,0,1))
S.world=bpy.data.worlds.new('Studio');S.world.use_nodes=True;S.world.node_tree.nodes['Background'].inputs[0].default_value=(.85,.85,.85,1);S.world.node_tree.nodes['Background'].inputs[1].default_value=.55
bpy.ops.object.camera_add(location=(4,-8,5));cam=bpy.context.object;aim(cam,(0,0,1.2));S.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=6.7 if P['aspect']=='9:16' else 4.3
draw(S,cam,P['aspect'],P['background'],f'Viscosity {s["level"]:g}%',shot_title(s),color,'Relative viscosity')
S.render.engine='CYCLES';S.cycles.samples=P['samples'];S.cycles.use_denoising=True;S.cycles.max_bounces=9;S.cycles.transmission_bounces=8
if P['device']=='EEVEE':
 try:S.render.engine='BLENDER_EEVEE_NEXT'
 except TypeError:S.render.engine='BLENDER_EEVEE'
elif P['device'] in ('AUTO','OPTIX'):
 try:
  prefs=bpy.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX';prefs.get_devices();devices=[x for x in prefs.devices if x.type=='OPTIX']
  if not devices:raise RuntimeError('OptiX unavailable')
  for x in prefs.devices:x.use=x.type=='OPTIX'
  S.cycles.device='GPU'
 except Exception:
  if P['device']=='OPTIX':raise
S.render.resolution_x=P['width'];S.render.resolution_y=P['height'];S.render.resolution_percentage=100;S.render.image_settings.file_format='PNG'
# Approximate sound telemetry: baked mesh contact and changing surface extent.
rows=[];events=[];prior=None;last=-10;nonempty=0
for f in range(1,N+1):
 S.frame_set(f);dg=bpy.context.evaluated_depsgraph_get();ob=domain.evaluated_get(dg);mesh=ob.to_mesh()
 if mesh and len(mesh.vertices)>8:
  coords=[ob.matrix_world@p.co for p in mesh.vertices];nonempty+=1
  low=min(p.z for p in coords);mean=sum((p for p in coords),Vector())/len(coords)
  contact=low<1.30;speed=(mean-prior).length*fps if prior is not None else 0.;prior=mean
  rows.append([min(1,speed*.65) if contact else 0,0 if contact else 1,0])
  if contact and speed>.18 and f/fps-last>.22 and (len(rows)<2 or rows[-2][1]>0):
   events.append(dict(time=(f-1)/fps,a=m,b=s['fixture'],kind='land',strength=min(.8,speed*.25),pan=0,source='native mesh contact estimate'));last=f/fps
 else:rows.append([0,1,0])
 ob.to_mesh_clear()
 if not P.get('audio_only') and (P.get('qa_sample_frame',f-1)==f-1):
  S.render.filepath=str(out/f'frame-{f:05d}.png');bpy.ops.render.render(write_still=True);log(f'FRAME {f}/{N}')
if not nonempty:raise RuntimeError('No evaluated liquid surface after bake')
report={'status':'LIMITED','scope':'Native Mantaflow baked mesh; mesh existence verified; contact/audio approximate, visual review required','frames':N,'nonempty_frames':nonempty,'viscosity':v,'violations':[]}
for name,data in [('preflight',report),('audio_events',events),('continuous_contacts',{'fps':fps,'scope':'baked liquid mesh extent/contact proxy','pairs':[{'materials':[m,s['fixture']],'rows':rows}]}),('solver',{'solver':'Mantaflow native liquid mesh','viscosity':v})]:(out/(name+'.json')).write_text(json.dumps(data,indent=2))
log('WORKER COMPLETE')
