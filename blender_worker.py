"""Headless Blender scene construction. Native rigid/soft/fluid solvers and explicit approximations."""
import bpy, math, json, sys, os, random
from pathlib import Path
from mathutils import Vector,Matrix
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
from guided_models import GUIDED, CONE_BOTTOM, CONE_TOP, CONE_R_BOTTOM, CONE_R_TOP, STAIRS, model_vertices, check_vertices, surface_faces
from physics_audit import sphere_box_penetration, swept_depth, vertical_drop
P=json.loads(Path(sys.argv[sys.argv.index("--")+1]).read_text());OUT=Path(P["output"]);N=P["frames"];FPS=P["fps"];V=P["value"];K=P["kind"]
bpy.ops.wm.read_factory_settings(use_empty=True);S=bpy.context.scene
S.frame_start=1;S.frame_end=N;S.render.fps=FPS
rng=random.Random(P["seed"]);events=[];static=[];motion={};radii={};audit={};frame_metric=None;specimens={};visual_checks=[]
def log(x):print("NULL "+str(x),flush=True)
def mat(name,c,r=.3,m=0,t=0):
 a=bpy.data.materials.new(name);a.use_nodes=True;n=a.node_tree.nodes.get("Principled BSDF");n.inputs["Base Color"].default_value=(*c,1);n.inputs["Roughness"].default_value=r;n.inputs["Metallic"].default_value=m;n.inputs["Transmission Weight"].default_value=t;n.inputs["IOR"].default_value=1.46;return a
def concrete():
 a=mat("Fine concrete",(.47,.48,.46),.68);n=a.node_tree.nodes;l=a.node_tree.links;p=n.get("Principled BSDF")
 noise=n.new("ShaderNodeTexNoise");noise.inputs["Scale"].default_value=145;noise.inputs["Detail"].default_value=2
 ramp=n.new("ShaderNodeValToRGB");ramp.color_ramp.elements[0].position=.2;ramp.color_ramp.elements[0].color=(.23,.24,.23,1);ramp.color_ramp.elements[1].position=.8;ramp.color_ramp.elements[1].color=(.58,.59,.56,1);l.new(noise.outputs["Fac"],ramp.inputs[0]);l.new(ramp.outputs[0],p.inputs["Base Color"])
 b=n.new("ShaderNodeBump");b.inputs["Strength"].default_value=.15;b.inputs["Distance"].default_value=.004;l.new(noise.outputs["Fac"],b.inputs["Height"]);l.new(b.outputs["Normal"],p.inputs["Normal"]);return a
STONE=concrete();COLOR={"Teal glass":(.008,.51,.48),"Violet glass":(.32,.008,.82),"Amber glass":(.95,.19,.008),"Brushed metal":(.47,.49,.51),"Matte silicone":(.73,.14,.095)}[P["material"]]
PALETTE=[(.20,.027,.62),(.015,.26,.82),(.012,.53,.22),(.94,.24,.014),(.92,.025,.15)]
def hero_material(index):
 color=PALETTE[index%len(PALETTE)] if P.get("color_mode")=="Progression" else COLOR
 glass="glass" in P["material"]
 a=mat("Specimen "+str(index),color,.085 if glass else .24 if P["material"]=="Brushed metal" else .43,.92 if P["material"]=="Brushed metal" else 0,.97 if glass else 0)
 if glass:
  n=a.node_tree.nodes;v=n.new("ShaderNodeVolumeAbsorption");v.inputs["Color"].default_value=(*color,1);v.inputs["Density"].default_value=.55;a.node_tree.links.new(v.outputs[0],n.get("Material Output").inputs["Volume"])
 return a
HERO=mat(P["material"],COLOR,.115 if P["material"]!="Matte silicone" else .47, .92 if P["material"]=="Brushed metal" else 0,.74 if "glass" in P["material"] else 0)
HERO=hero_material(P.get("palette_index",0))
if K=="jelly_course":
 HERO=mat("Translucent violet gelatin",(.43,.018,.63),.19,0,.62)
 bs=HERO.node_tree.nodes.get("Principled BSDF");bs.inputs["IOR"].default_value=1.36
 if "Subsurface Weight" in bs.inputs:bs.inputs["Subsurface Weight"].default_value=.09
CERAMIC=mat("Ivory porcelain",(.74,.71,.65),.34);STEEL=mat("Satin metal",(.32,.38,.40),.24,.92);BRUSH=mat("Dyed flexible fibres",COLOR,.32)
def active(o):
 bpy.ops.object.select_all(action="DESELECT");o.select_set(True);bpy.context.view_layer.objects.active=o
def cube(name,loc,dim,m,bevel=.04,rot=(0,0,0)):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.rotation_euler=rot
 if m:o.data.materials.append(m)
 if bevel:
  b=o.modifiers.new("Edge radius","BEVEL");b.width=bevel;b.segments=4;o.modifiers.new("Normals","WEIGHTED_NORMAL")
 return o
def seamless_rim(name,outer_x,outer_y,width,z0,z1,material):
 # Four nested rounded-rectangle loops form one watertight mesh.
 def loop(hx,hy,r,z):
  pts=[]
  for cx,cy,start in [(hx-r,hy-r,0),(-hx+r,hy-r,90),(-hx+r,-hy+r,180),(hx-r,-hy+r,270)]:
   for i in range(9):
    a=math.radians(start+i*90/8);pts.append((cx+r*math.cos(a),cy+r*math.sin(a),z))
  return pts
 outer_r=.105;inner_r=max(.018,outer_r-width)
 vertices=loop(outer_x,outer_y,outer_r,z0)+loop(outer_x,outer_y,outer_r,z1)+loop(outer_x-width,outer_y-width,inner_r,z1)+loop(outer_x-width,outer_y-width,inner_r,z0)
 n=len(vertices)//4;faces=[]
 for j in range(4):
  for i in range(n):faces.append((j*n+i,j*n+(i+1)%n,((j+1)%4)*n+(i+1)%n,((j+1)%4)*n+i))
 mesh=bpy.data.meshes.new(name);mesh.from_pydata(vertices,[],faces);mesh.update()
 o=bpy.data.objects.new(name,mesh);S.collection.objects.link(o);mesh.materials.append(material)
 b=o.modifiers.new("Precision fillet","BEVEL");b.width=.012;b.segments=3;b.limit_method="ANGLE"
 o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
 import bmesh
 bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh)
 assert all(e.is_manifold for e in bm.edges) and all(f.calc_area()>1e-8 for f in bm.faces),"Invalid seamless rim geometry"
 bm.free();visual_checks.append("Seamless rim: manifold mesh, nonzero faces, no overlapping rail render surfaces")
 return o
def seamless_catch():
 # Union silhouette of the three visible catch-tray walls; no coplanar rail ends.
 outline=[(-1.45,-.97),(1.45,-.97),(1.45,.97),(-1.45,.97),(-1.45,.89),(1.33,.89),(1.33,-.89),(-1.45,-.89)]
 n=len(outline);verts=[(x,y,z) for z in (.44,.74) for x,y in outline]
 faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
 mesh=bpy.data.meshes.new("Continuous catch rim");mesh.from_pydata(verts,[],faces);mesh.update()
 o=bpy.data.objects.new(mesh.name,mesh);S.collection.objects.link(o);mesh.materials.append(CERAMIC)
 b=o.modifiers.new("Fillet","BEVEL");b.width=.015;b.segments=3;o.modifiers.new("Normals","WEIGHTED_NORMAL")
 import bmesh
 bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh)
 assert all(e.is_manifold for e in bm.edges) and all(f.calc_area()>1e-8 for f in bm.faces)
 bm.free();visual_checks.append("Continuous U-shaped catch rim: manifold, no overlapping render surfaces")
def sphere(name,loc,r,m,low=False):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=16 if low else 64,ring_count=8 if low else 40,radius=r,location=loc);o=bpy.context.object;o.name=name;o.data.materials.append(m)
 for f in o.data.polygons:f.use_smooth=True
 return o
def rb(o,passive=True,bounce=.3,friction=.4,mass=.1,shape=None):
 active(o);bpy.ops.rigidbody.object_add();r=o.rigid_body;r.type="PASSIVE" if passive else "ACTIVE";r.collision_shape=shape or ("BOX" if passive else "SPHERE");r.restitution=bounce;r.friction=friction;r.mass=mass;r.use_margin=True;r.collision_margin=.004
 if passive and r.collision_shape=="BOX":static.append(o)
 else:
  if not passive:radii[o.name]=max(o.dimensions)/2
 return r
def collision(o):
 active(o);bpy.ops.object.modifier_add(type="COLLISION");o.collision.thickness_outer=.018;o.collision.damping=.35
def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat("-Z","Y").to_euler()
def area(name,loc,e,size,p,ratio=.6):
 bpy.ops.object.light_add(type="AREA",location=loc);o=bpy.context.object;o.name=name;o.data.energy=e;o.data.shape="RECTANGLE";o.data.size=size;o.data.size_y=size*ratio;aim(o,p)
bg={"Warm beige":(.66,.63,.57),"Light grey":(.60,.60,.60),"Off-white":(.77,.76,.72),"Charcoal":(.10,.105,.11),"Muted blue":(.35,.43,.50)}[P["background"]]
floor=cube("Studio floor",(0,0,-.16),(60,60,.32),mat("Seamless matte",bg,.92),0)
base=cube("Ceramic instrument chassis",(0,0,.22),((3.0,2.25,.44) if K=="jelly_course" else (2.95,1.95,.44)),(CERAMIC if K=="jelly_course" else STONE),.075)
if K=="jelly_course":
 cube("Contact plate",(0,0,.4525),(3.0,2.25,.025),STEEL,.006)
S.world=bpy.data.worlds.new("Neutral studio");S.world.use_nodes=True;S.world.node_tree.nodes.get("Background").inputs[0].default_value=(.72,.72,.72,1);S.world.node_tree.nodes.get("Background").inputs[1].default_value=.60
area("Broad softbox",(-3.8,-2.8,6.5),1400,5.8,(0,0,1.2),.43)
area("Tall reflection",(3.8,1.6,4.3),350,3.8,(0,0,1.5),.22)
area("Rim strip",(-1.2,4.8,5.8),500,5.0,(0,0,1.3),.32)
portrait=P["aspect"]=="9:16"
bpy.ops.object.camera_add(location=(3.8,-9,3.7));CAM=bpy.context.object;aim(CAM,(0,0,1.25));CAM.data.type="ORTHO";CAM.data.ortho_scale=5.7 if portrait else 5.8;S.camera=CAM
# Screen overlay, actual 3D text with unlit material, parented to camera.
W,H=(P["height"],round(P["height"]*16/9/2)*2) if portrait else (round(P["height"]*16/9/2)*2,P["height"])
S.render.resolution_x=W;S.render.resolution_y=H;S.render.resolution_percentage=100
label={"jelly_course":("RELATIVE SOFTNESS","%"),"ring_softness":("SOFTNESS","%"),"stretch":("COMPLIANCE","%"),"stair_flow":("FLOW RESISTANCE","%"),"bounce":("RESTITUTION",""),"damping":("DAMPING",""),"surface_tension":("SURFACE TENSION"," solver"),"friction":("FRICTION",""),"gravity":("GRAVITY"," m/s2"),"density":("MASS"," kg"),"softness":("SOFTNESS","%"),"elasticity":("ELASTICITY","%"),"brushes":("BRISTLE STIFFNESS","%"),"magnetic":("ATTRACTION"," relative"),"viscosity":("VISCOSITY"," m2/s"),"fluidity":("FLUIDITY","%")}[K]
dark=P["background"]=="Charcoal"
# Text is sized by camera width, then fitted against the safe area.
font=None
for font_path in (Path(os.getenv("WINDIR","C:/Windows"))/"Fonts"/"arialbd.ttf",Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")):
 if font_path.exists():
  try:font=bpy.data.fonts.load(str(font_path));break
  except Exception:pass
def title(text,y,size,color):
 width=CAM.data.ortho_scale*(W/H if portrait else 1);height=CAM.data.ortho_scale*(1 if portrait else H/W)
 data=bpy.data.curves.new("Label","FONT");data.body=text;data.size=width*size
 if font:data.font=font
 ob=bpy.data.objects.new("Caption",data);S.collection.objects.link(ob);ob.parent=CAM
 ob.location=(-width*.45,height*(.465-y)+CAM.data.shift_y*CAM.data.ortho_scale,-2);ob.rotation_euler=(0,0,0)
 m=bpy.data.materials.new("Ink");m.use_nodes=True;n=m.node_tree.nodes;n.clear();e=n.new("ShaderNodeEmission");e.inputs[0].default_value=(*color,1);o=n.new("ShaderNodeOutputMaterial");m.node_tree.links.new(e.outputs[0],o.inputs[0]);data.materials.append(m)
 bpy.context.view_layer.update()
 if ob.dimensions.x>width*.90:data.size*=width*.90/ob.dimensions.x
 return ob
particle=K in ("viscosity","fluidity","surface_tension") and P.get("fluid_solver")=="PARTICLE"
ink=(.95,.95,.95) if dark else (.016,.025,.035)
muted=(.81,.84,.85) if dark else (.075,.11,.13)
if particle and K=="viscosity":label=("VISCOSITY PROXY","")
if particle and K=="surface_tension":label=("COHESION PROXY","")
def overlays():
 global hook,frame_metric
 hook=None
 from signature_type import draw
 from render_titles import specialist_title
 value_text=f"{V*100:g}%" if K in ("bounce","damping","friction") else f"{V:g}"+("%" if K=="magnetic" else label[1])
 main=label[0].title()+" "+value_text
 if P.get("comparison"):main=" / ".join(f"{v*100:g}%" for v in P["compare_values"])
 note="Illustrative model" if particle or K in GUIDED or K in ("magnetic","brushes","softness","elasticity","fluidity") else None
 if K=="jelly_course":note={"press":"Press test","ridge":"Rolling ridge","spread":"Spreading spheres"}[P["jelly_obstacle"]]+" | Soft-body model"
 if K=="brushes":note="Centre press | rectangular brush bed"
 if K=="bounce":note="Same drop height | 1.56 m"+(" | 0.5x speed" if P.get("play_speed")==.5 else "")
 draw(S,CAM,P.get("aspect","16:9"),P["background"],main,specialist_title(P),COLOR,note)
def renderer():
 dev=P["device"];S.render.engine="CYCLES";S.cycles.samples=P["samples"];S.cycles.max_bounces=9;S.cycles.transmission_bounces=7;S.cycles.use_adaptive_sampling=True;S.cycles.adaptive_threshold=.045;S.render.use_persistent_data=True
 S.cycles.use_denoising=False
 if dev=="EEVEE":
  try:S.render.engine="BLENDER_EEVEE_NEXT"
  except TypeError:S.render.engine="BLENDER_EEVEE"
  log("DEVICE EEVEE");return
 if dev in ("AUTO","OPTIX"):
  try:
   prefs=bpy.context.preferences.addons["cycles"].preferences;prefs.compute_device_type="OPTIX";prefs.get_devices()
   available=[d for d in prefs.devices if d.type=="OPTIX"]
   if not available:raise RuntimeError("No OptiX device")
   for d in prefs.devices:d.use=d.type=="OPTIX"
   S.cycles.device="GPU";S.cycles.use_denoising=True
   try:S.cycles.denoiser="OPTIX"
   except (TypeError,AttributeError):pass
   if hasattr(S.cycles,"denoising_use_gpu"):S.cycles.denoising_use_gpu=True
   log("DEVICE OptiX "+available[0].name)
  except Exception as e:
   if dev=="OPTIX":raise RuntimeError("OptiX unavailable: "+str(e))
   log("DEVICE CPU fallback: "+str(e));S.cycles.device="CPU"
 else:S.cycles.device="CPU"
 if P.get("optimization"):
  S.cycles.adaptive_threshold=.045 if P["optimization"]=="Intelligent Quality" else .065
  if sys.platform=="win32":S.cycles.use_denoising=True
 S.view_settings.view_transform="AgX"
 try:S.view_settings.look="AgX - Medium High Contrast"
 except Exception:pass
renderer();S.render.image_settings.file_format="PNG";S.render.film_transparent=False
rigids=[];soft=None
def native_rigid():
 # All physical surfaces, including floor and supports, are registered.
 rb(floor,True,1,.5);rb(base,True,1,.45)
 if K=="gravity":S.gravity=(0,0,-V)
 def body(name,loc,r,bounce,friction=.2,mass=.1,material=HERO):
  o=sphere(name,loc,r,material);rr=rb(o,False,bounce,friction,mass)
  rr.linear_damping=V if K=="damping" else .005
  rr.angular_damping=V if K=="damping" else .008
  rigids.append(o);return o
 if K in ("bounce","gravity","damping"):
  # Two independent impact pads; flat, full-width slab avoids hidden clipping.
  # Keep e=1 on impact surface so the variable on specimen is not multiplied twice.
  plate=cube("Satin impact plate",(0,0,.53),(2.75,1.65,.18),STEEL,.045);rb(plate,True,1,.25)
  seamless_rim("Single-piece porcelain rim",1.375,.825,.07,.60,.72,CERAMIC)
  for y in (-.79,.79):
   rail=cube("Side retaining lip",(0,y,.66),(2.75,.07,.12),CERAMIC,.02);rb(rail,True,1,.3);rail.hide_render=True
  for x in (-1.34,1.34):
   rail=cube("End retaining lip",(x,0,.66),(.07,1.65,.12),CERAMIC,.02);rb(rail,True,1,.3);rail.hide_render=True
  # The polished marker column is behind the two balls, safely out of their paths.
  if not (K=="bounce" and P.get("comparison")):
   col=cube("Reference scale",(0,.72,1.63),(.12,.09,2.06),STEEL,.025);rb(col,True,1,.3)
   for i in range(4):
    z=.62+i*.5
    cube("Height marker",(0,.654,z),(.28,.022,.022),CERAMIC,.006)
    if K=="bounce" and not P.get("comparison"):
     data=bpy.data.curves.new("Height reading","FONT");data.body=f"{i*.5:g}";data.size=.072;data.align_x="CENTER";data.align_y="CENTER"
     ob=bpy.data.objects.new("Height reading",data);S.collection.objects.link(ob);ob.location=(0,.638,z+.06);ob.rotation_euler=(math.pi/2,0,0);data.materials.append(CERAMIC)
  if K=="bounce" and P.get("comparison"):
   vs=P["compare_values"];xs=[-.86,.0,.86] if len(vs)==3 else [-.59,.59]
   for j,(x,v) in enumerate(zip(xs,vs)):
    o=body("Comparison specimen "+str(j+1),(x,-.08,2.48),.30,v,material=hero_material(P["compare_indices"][j]));specimens[o.name]=(x,.92,v,0.)
  else:
   for j,x in enumerate((-.59,.59)):
    o=body("Glass specimen "+str(j+1),(x,-.08,2.56 if K=="bounce" else 2.48),.38 if K=="bounce" else .30,V if K=="bounce" else .78)
    if K=="bounce":specimens[o.name]=(x,1.,V,j*.13)
 else:
  # Open incline with fully colliding supports; friction slide or mass target.
  ramp=cube("Glazed runway",(-.46,0,1.25),(1.86,1.04,.16),CERAMIC,.025,(0,.40,0));rb(ramp,True,.40,V if K=="friction" else .35)
  support=cube("Incline support",(-.89,0,.73),(.62,.88,.58),STONE,.035);rb(support,True,.3,.4)
  for y in (-.55,.55):
   rail=cube("Guide rail",(-.46,y,1.405),(1.86,.07,.18),STEEL,.02,(0,.40,0));rb(rail,True,.4,.3)
  seamless_catch()
  for loc,dim in [((1.39,0,.59),(.12,1.86,.30)),((0,-.93,.59),(2.9,.08,.30)),((0,.93,.59),(2.9,.08,.30))]:
   proxy=cube("Catch tray collision",loc,dim,None,0);rb(proxy,True,.45,.4);proxy.hide_render=True
  if K=="friction":
   for j,y in enumerate((-.29,.29)):
    # Sphere motion remains rolling, not claimed as a sliding friction measurement.
    body("Rolling specimen "+str(j),( -1.03,y,1.25-(-1.03+.46)*math.tan(.40)+.08+.23),.20,.25,V)
  else:
   body("Variable mass striker",(-1.03,0,1.85),.24,.55,.23,V)
   body("Fixed reference target",(.89,0,.69),.24,.55,.23,.4,STEEL)
 S.rigidbody_world.substeps_per_frame=min(40,max(12,math.ceil(720/FPS)))
 S.rigidbody_world.solver_iterations=80;S.rigidbody_world.point_cache.frame_end=N
def frame_camera():
 # Fixed composition across all values; no per-trial zoom that distorts comparisons.
 if K=="jelly_course":
  CAM.location=(1.9,-9,4.4);aim(CAM,(0,0,1.25));CAM.data.ortho_scale=6.0 if portrait else 5.6
 elif K in ("bounce","gravity","damping"):
  CAM.location=(1.1,-10,3.35);aim(CAM,(0,0,1.30))
  CAM.data.ortho_scale=6.12 if portrait else 5.7
 elif K=="brushes":
  CAM.location=(3.0,-8,4.4);aim(CAM,(0,0,1.15));CAM.data.ortho_scale=4.9 if portrait else 3.6
 elif K in GUIDED:
  CAM.location=(2.1,-10,4.0) if K!="stretch" else (.4,-10,3.0);aim(CAM,(0,0,1.37));CAM.data.ortho_scale=6.0 if portrait else 5.6
 else:
  CAM.location=(3.8,-9,3.7);aim(CAM,(0,0,1.22));CAM.data.ortho_scale=5.65 if portrait else 5.8
 # Shift framing up so typography has safe space and the apparatus fills width.
 CAM.data.shift_y=.035 if portrait else .075
 bpy.context.view_layer.update()
def audit_rigid():
 global audit
 S.frame_set(1);bpy.context.view_layer.update()
 boxes=[(o.name,o.matrix_world.inverted().copy(),tuple(max(abs(v.co[i]) for v in o.data.vertices) for i in range(3))) for o in static]
 prev={};last_vel={};last_separation={};peak=0.;worst={};fail=[];contacts={};post_peak={};first_z={};max_pair=0.
 for f in range(1,N+1):
  S.frame_set(f);dg=bpy.context.evaluated_depsgraph_get()
  samples={}
  for o in rigids:
   m=o.evaluated_get(dg).matrix_world.copy()
   if K=="bounce":
    x,rest,v,delay=specimens[o.name];m=o.matrix_world.copy();m.translation=Vector((x,-.08,rest+vertical_drop(max(0,(f-1)/FPS*P.get("play_speed",1.)-delay),1.56,v)[0]))
   pos=m.translation.copy();r=radii[o.name];samples[o.name]=pos
   motion.setdefault(o.name,[]).append(m)
   if not all(math.isfinite(x) for row in m for x in row) or pos.z<-.08-r or pos.length>40:fail.append(f"{o.name}: lost/nonfinite at frame {f}");continue
   if f==1:first_z[o.name]=pos.z
   for name,inv,half in boxes:
    if name=="Studio floor" and pos.z>r+.4:continue
    local=inv@pos;depth=sphere_box_penetration(local,half,r)
    if depth>peak:peak=depth;worst={"frame":f,"body":o.name,"collider":name,"depth_m":depth}
    tol=max(.017,r*.095)
    if depth>tol:fail.append(f"Frame {f} {o.name} -> {name}: {depth:.4f} m")
    # Only detect deep center crossings, not legitimate outer-surface contacts.
    if o.name in prev and name!="Studio floor":
     old=inv@prev[o.name];deep=swept_depth(old,local,half,r)
     if deep>max(.035,r*.24):fail.append(f"Frame {f} {o.name} swept through {name}: {deep:.4f} m")
   if o.name in prev:
    vel=(pos-prev[o.name])*FPS;oldv=last_vel.get(o.name,Vector((0,0,0)))
    # Contact onset from separation and actual velocity change, sampled to output frame.
    closest=min(sphere_box_penetration(inv@pos,half,r)*-1 for name,inv,half in boxes)
    if (oldv.z<-.35 or vel.z<-.7) and closest<max(.035,r*.22) and last_separation.get(o.name,1)>.025:
     events.append(((f-1)/FPS,min(1.2,max(.2,abs(oldv.z)/4))))
     contacts.setdefault(o.name,f)
    elif oldv.z<-.5 and vel.z>=-.03:
     events.append(((f-1)/FPS,min(1.2,abs(oldv.z)/4)));contacts.setdefault(o.name,f)
    last_separation[o.name]=closest;last_vel[o.name]=vel
   if o.name in contacts and f>=contacts[o.name]:post_peak[o.name]=max(post_peak.get(o.name,0),pos.z)
  names=list(samples)
  for i,a in enumerate(names):
   for b in names[:i]:
    penetration=radii[a]+radii[b]-(samples[a]-samples[b]).length;max_pair=max(max_pair,penetration)
    if penetration>max(.028,.15*min(radii[a],radii[b])):fail.append(f"Frame {f}: moving bodies overlap {a} / {b}: {penetration:.4f} m")
  prev=samples
 audit={"scope":"sampled Bullet sphere/box contacts, sampled swept center and sphere pairs","status":"FAIL" if fail else "PASS","frames":N,"fps":FPS,"substeps_per_frame":S.rigidbody_world.substeps_per_frame,"solver_iterations":S.rigidbody_world.solver_iterations,"bodies":len(rigids),"colliders":[x[0] for x in boxes],"max_static_penetration_m":round(max(0,peak),6),"max_pair_penetration_m":round(max(0,max_pair),6),"worst":worst,"violations":fail[:40],"violation_count":len(fail),"first_impact_frame":contacts,"post_impact_peak_center_m":post_peak}
 if K=="bounce":
  speed=P.get("play_speed",1.);events.clear();audit["scope"]="exact vertical restitution model, sphere/box and sampled swept-center checks"
  audit["theoretical_first_rebound_m"]={name:round(1.56*v*v,4) for name,(x,rest,v,delay) in specimens.items()}
  audit["first_impact_frame"]={};peaks=[]
  for o in rigids:
   x,rest,v,delay=specimens[o.name];hits=vertical_drop(max(0,(N-1)/FPS*speed-delay),1.56,v)[2]
   events.extend(((t+delay)/speed,min(1.2,impact/4)) for t,impact in hits if impact>.12)
   if hits:
    idx=math.ceil((hits[0][0]+delay)/speed*FPS);audit["first_impact_frame"][o.name]=idx+1
    if idx<N:peaks.append(max(m.translation.z-rest for m in motion[o.name][idx:]))
  if peaks:audit["observed_post_contact_peak_above_rest_m"]=round(max(peaks),3)
 elif K in ("gravity","damping"):
  vals=[max(0,z-.92) for z in post_peak.values()]
  if vals:audit["observed_post_contact_peak_above_rest_m"]=round(max(vals),3)
 audit["geometry_checks"]=visual_checks
 (OUT/"preflight.json").write_text(json.dumps(audit,indent=2))
 log(f"PREFLIGHT {audit['status']} | {N} sampled frames | max penetration {peak:.4f} m")
 if fail:raise RuntimeError("Collision preflight failed; see preflight.json: "+fail[0])
 # Render exactly the transforms audited. Removing active RBs prevents re-solving.
 S.frame_set(1)
 for o in rigids:
  active(o);bpy.ops.rigidbody.object_remove()
def native_soft():
 global soft
 collision(base);collision(floor)
 o=cube("Rounded obstacle",(0,0,.72),(.48,.92,.52),CERAMIC,.12);active(o)
 # apply bevel to collision surface
 bpy.ops.object.modifier_apply(modifier=o.modifiers[0].name);collision(o)
 soft=sphere("Deformable specimen",(0,0,2.05),.52,HERO,True)
 active(soft);bpy.ops.object.modifier_add(type="SOFT_BODY");mod=soft.modifiers[-1];st=mod.settings
 st.use_goal=False;st.use_edges=True;st.pull=max(.08,min(.99,(1-V/100) if K=="softness" else V/100));st.push=st.pull;st.damping=.35;st.bend=2.0;st.mass=.6
 st.use_self_collision=True;st.ball_size=.10;mod.point_cache.frame_end=N
 sm=soft.modifiers.new("Surface smooth","SUBSURF");sm.levels=2;sm.render_levels=2
def box_constraint(p,v,o,r,bounce=.08,drag=.9):
 # Analytic sphere against an oriented solid box. Projection also repairs
 # overlap introduced by neighbour separation in illustrative particle fields.
 inv=o.matrix_world.inverted();loc=inv@p
 half=Vector(tuple(max(abs(a.co[i]) for a in o.data.vertices) for i in range(3)))
 closest=Vector(tuple(max(-half[i],min(half[i],loc[i])) for i in range(3)))
 d=loc-closest;length=d.length
 if length>=r:return
 if length<1e-8:
  axis=min(range(3),key=lambda i:half[i]-abs(loc[i]))
  normal=Vector((0,0,0));normal[axis]=1 if loc[axis]>=0 else -1
  closest=loc.copy();closest[axis]=normal[axis]*half[axis]
 else:normal=d/length
 worldnormal=(o.matrix_world.to_3x3()@normal).normalized()
 p[:]=o.matrix_world@(closest+normal*r)
 vn=v.dot(worldnormal)
 if vn<0:v[:]=(v-worldnormal*vn)*drag-worldnormal*vn*bounce
continuous_rows=[]

brush_audit={'points':0,'max_sampled_penetration_m':0.,'nonfinite':0,'contact_frames':0,'max_contact_nodes':0,'min_ball_bottom_m':100.,'base_top_m':.60}
def brushes():
 # Rectangular stationary bed, centre-line ball compression. Prescribed stiffness-dependent
 # travel is a load proxy; the ball is kinematic, not a solved free rigid body.
 shape=P.get('brush_shape','pad');count=P.get('bristle_count',192);length=P.get('bristle_length',.42)
 width,depth=(1.9,1.12) if shape=='cylinder' else (1.55,1.25)
 z0=.60;r=.39;clearance=r+.022
 cube('Rectangular brush base',(0,0,.52),(width+.18,depth+.18,.16),STEEL,.035)
 cube('Inset mounting plate',(0,0,.605),(width+.07,depth+.07,.012),CERAMIC,.005)
 z0=.612;brush_audit['base_top_m']=z0
 nx=max(3,round(math.sqrt(count*width/depth)));ny=max(3,math.ceil(count/nx))
 stems=[];nodes=17
 for i in range(nx):
  for j in range(ny):
   x=(i/(nx-1)-.5)*width;y=(j/(ny-1)-.5)*depth
   cu=bpy.data.curves.new('Clamped fibre','CURVE');cu.dimensions='3D';cu.bevel_depth=.012;cu.bevel_resolution=2
   sp=cu.splines.new('POLY');sp.points.add(nodes-1);ob=bpy.data.objects.new('Bristle',cu);S.collection.objects.link(ob);cu.materials.append(BRUSH)
   root=Vector((x,y,z0));stems.append((root,sp,Vector((0,0,0))))
 ball=sphere('Steel compression ball',(0,0,z0+length+r+.35),r,STEEL)
 def ease(x):
  x=max(0,min(1,x));return x*x*(3-2*x)
 prev_contact=0
 def step(f):
  nonlocal prev_contact
  t=(f-1)/max(1,N-1);cycle=ease(t/.34)-ease((t-.63)/.32)
  compliance=1-V/100
  bottom=z0+length+.35-cycle*(.35+min(length-.035,.075+compliance*(length-.11)))
  ball.location=(0,0,bottom+r);brush_audit['min_ball_bottom_m']=min(brush_audit['min_ball_bottom_m'],bottom)
  contact=0
  for root,sp,disp in stems:
   radial=Vector((root.x,root.y,0));d=radial.length;direction=radial.normalized() if d>1e-7 else Vector((1,0,0))
   overlap=max(0,clearance-math.hypot(d,z0+length-ball.location.z))
   target=direction*(overlap*(.20+.95*compliance))
   disp+=(target-disp)*min(1,14/FPS)
   for j,pt in enumerate(sp.points):
    u=j/(nodes-1);q=root+Vector((0,0,length*u))+disp*u*u
    delta=q-ball.location
    if j and delta.length<clearance:
     # Smooth outward displacement of the cross-section at this height.
     needed=math.sqrt(max(0,clearance**2-delta.z**2))
     rad=max(needed,math.hypot(q.x,q.y));q.x=direction.x*rad;q.y=direction.y*rad
     # Correct exact radius after the outward projection; pin roots never move.
     delta=q-ball.location
     if delta.length<clearance:q=ball.location+delta.normalized()*clearance
     contact+=1
    if j:
     brush_audit['points']+=1;brush_audit['max_sampled_penetration_m']=max(brush_audit['max_sampled_penetration_m'],max(0,clearance-(q-ball.location).length))
     if not all(math.isfinite(x) for x in q):brush_audit['nonfinite']+=1
    pt.co=(*q,1)
  if contact:brush_audit['contact_frames']+=1
  brush_audit['max_contact_nodes']=max(brush_audit['max_contact_nodes'],contact)
  movement=min(1,abs(contact-prev_contact)/max(8,round(len(stems)/15)))
  continuous_rows.append([min(1,(contact/120)*.25+movement*.6) if contact else 0,0 if contact else 100,0])
  if contact and not prev_contact:events.append(((f-1)/FPS,min(.5,.15+contact*.004)))
  prev_contact=contact
 return step
def magnetic():
 # Explicit relative attraction field, contact spheres with floor; approximate pairwise overlap
 r=.10;beads=[];ps=[];vs=[]
 mesh=None
 for i in range(8):
  for j in range(6):
   p=Vector(((i-3.5)*.205,(j-2.5)*.205,.46+r))
   if mesh is None:o=sphere("Steel bead",p,r,STEEL,True);mesh=o.data
   else:o=bpy.data.objects.new("Steel bead",mesh);S.collection.objects.link(o);o.location=p
   beads.append(o);ps.append(p);vs.append(Vector((0,0,0)))
 magnet=cube("Field probe",(0,0,2.3),(.58,.68,.48),mat("Burnished copper-orange",(.81,.17,.025),.22,.68),.07)
 def step(f):
  t=(f-1)/max(1,N-1);magnet.location=(.9*math.sin(2*math.pi*t),0,1.02+1.2*abs(2*t-1));dt=1/FPS/6
  impacts=0.
  for _ in range(6):
   for i,p in enumerate(ps):
    d=magnet.location-p;force=min(35,(V*.15)/(d.length_squared+.18));vs[i]+=(d.normalized()*force+Vector((0,0,-9.81)))*dt;vs[i]*=.988;p+=vs[i]*dt
    if p.z<.54:impacts=max(impacts,abs(vs[i].z));p.z=.54;vs[i].z=abs(vs[i].z)*.22;vs[i].x*=.9;vs[i].y*=.9
    if abs(p.x)>1.43:p.x=math.copysign(1.43,p.x);vs[i].x*=-.3
    if abs(p.y)>.9:p.y=math.copysign(.9,p.y);vs[i].y*=-.3
    # box projection below after pair correction
   for i in range(len(ps)):
    for j in range(i):
     d=ps[i]-ps[j];length=d.length
     if .00001<length<2*r:
      correction=d.normalized()*(2*r-length)*.5;ps[i]+=correction;ps[j]-=correction
   bpy.context.view_layer.update()
   for p,v in zip(ps,vs):
    old=v.copy();box_constraint(p,v,magnet,r,.15);impacts=max(impacts,(old-v).length)
    if p.z<.54:p.z=.54;v.z=max(0,v.z)
  for o,p in zip(beads,ps):o.location=p
  if impacts>.65:events.append(((f-1)/FPS,min(.85,impacts/4)))
 return step
def particle_liquid():
 # A deliberately illustrative incompressibility approximation, not Navier-Stokes.
 # Spatial-neighbour velocity mixing and collision constraints; implicit metaball surface.
 # Different viscosity proxy values change velocity mixing and contact damping.
 ramp=cube("Porcelain incline",(-.24,0,.83),(2.05,1.05,.12),CERAMIC,.03,(0,.22,0))
 support=cube("Support",(-.8,0,.59),(.55,.9,.35),STONE,.035)
 meta=bpy.data.metaballs.new("Particle liquid surface");meta.resolution=.065;meta.render_resolution=.045;meta.threshold=.62
 ob=bpy.data.objects.new("Implicit liquid",meta);S.collection.objects.link(ob);meta.materials.append(HERO)
 alpha=(max(0,min(1,(math.log10(V)+6)/6)) if K=="viscosity" else .35 if K=="surface_tension" else 1-V/100)
 points=[];vel=[];elements=[];R=.095;separation=.105
 def add():
  if len(points)>=175:return
  for _ in range(4):
   if len(points)>=175:break
   points.append(Vector((-.9+rng.uniform(-.16,.16),rng.uniform(-.18,.18),2.02+rng.uniform(-.08,.08))));vel.append(Vector((rng.uniform(-.12,.14),rng.uniform(-.06,.06),-.25)))
   e=meta.elements.new();e.radius=.145;e.stiffness=2.0;elements.append(e)
 def step(f):
  if f==1:
   for _ in range(3):add()
  if f<max(3,int(N*.7)):add()
  dt=1/FPS/4;impacts=0.
  for _ in range(4):
   for i,p in enumerate(points):
    vel[i].z-=9.81*dt;vel[i]*=.999;p+=vel[i]*dt
    if -1.28<p.x<.75 and abs(p.y)<.57:
     z=.83-(p.x+.24)*math.tan(.22)+.065+R
     if p.z<z and p.z>z-.32:
      impacts=max(impacts,abs(vel[i].z));p.z=z;vel[i].z=max(0,vel[i].z)*.05;vel[i].x+=1.7*dt;vel[i].x*=1-alpha*.038;vel[i].y*=1-alpha*.05
    floor=.46+R if abs(p.x)<1.63 and abs(p.y)<1.01 else .02+R
    if p.z<floor:impacts=max(impacts,abs(vel[i].z));p.z=floor;vel[i].z=max(0,vel[i].z)*.03;vel[i].x*=1-alpha*.045-.014;vel[i].y*=1-alpha*.045-.014
   grid={}
   for i,p in enumerate(points):
    key=tuple(math.floor(v/.22) for v in p);grid.setdefault(key,[]).append(i)
   for key,ids in grid.items():
    neighbors=[]
    for x in (-1,0,1):
     for y in (-1,0,1):
      for z in (-1,0,1):neighbors.extend(grid.get((key[0]+x,key[1]+y,key[2]+z),[]))
    for i in ids:
     for j in neighbors:
      if j>=i:continue
      d=points[i]-points[j];dist=d.length
      if not .00001<dist<.22:continue
      w=(1-dist/.22);dv=(vel[j]-vel[i])*(.008+.075*alpha)*w;vel[i]+=dv;vel[j]-=dv
      if dist<separation:
       corr=d.normalized()*(separation-dist)*.37;points[i]+=corr;points[j]-=corr
      elif alpha>.25 or K=="surface_tension":
       corr=d.normalized()*(dist-separation)*(.006*alpha if K!="surface_tension" else .012*V/10);points[i]-=corr;points[j]+=corr
   # Pair relaxation can push centers into solids: project again each substep.
   for p,v in zip(points,vel):
    box_constraint(p,v,base,R,.03,1-alpha*.14)
    box_constraint(p,v,ramp,R,.03,1-alpha*.14)
    box_constraint(p,v,support,R,.03,1-alpha*.14)
    if p.z<R:p.z=R;v.z=max(0,v.z)
  moving=[v.length for p,v in zip(points,vel) if p.z<1.23 and v.length>.06]
  strength=min(1,sum(moving)/max(1,len(points))*.95)
  continuous_rows.append([strength,0 if moving else 100,0])
  for p,e in zip(points,elements):e.co=p
  if impacts>.7:events.append(((f-1)/FPS,min(.60,impacts/6)))
 return step
def liquid():
 # Isolated Mantaflow domain with hidden flow emitter and collision meshes.
 active(base);bpy.ops.object.modifier_add(type="FLUID");m=base.modifiers[-1];m.fluid_type="EFFECTOR"
 tray=cube("Ceramic ramp",(-.24,0,.83),(2.05,1.05,.12),CERAMIC,.03,(0,.22,0))
 active(tray);bpy.ops.object.modifier_add(type="FLUID");tray.modifiers[-1].fluid_type="EFFECTOR"
 support=cube("Ramp support",(-.82,0,.59),(.56,.88,.3),STONE,.025);active(support);bpy.ops.object.modifier_add(type="FLUID");support.modifiers[-1].fluid_type="EFFECTOR"
 # modest rectangular inflow above ramp
 flow=cube("Liquid source",(-.85,0,2.05),(.48,.56,.30),None,0);active(flow);bpy.ops.object.modifier_add(type="FLUID");m=flow.modifiers[-1];m.fluid_type="FLOW";fs=m.flow_settings;fs.flow_type="LIQUID";fs.flow_behavior="INFLOW";flow.hide_render=True
 domain=cube("Liquid simulation",(0,0,1.35),(3.55,2.35,2.65),HERO,0);active(domain);bpy.ops.object.modifier_add(type="FLUID");m=domain.modifiers[-1];m.fluid_type="DOMAIN";d=m.domain_settings;d.domain_type="LIQUID";d.resolution_max=P["fluid_resolution"];d.cache_type="ALL";d.cache_frame_start=1;d.cache_frame_end=N;d.cache_directory=str(OUT/"fluid-cache");d.use_mesh=True;d.mesh_scale=2
 visc=V if K=="viscosity" else .0001 if K=="surface_tension" else 10**(-2-4*V/100)
 exp=max(0,math.ceil(-math.log10(visc)));d.viscosity_base=visc*10**exp;d.viscosity_exponent=exp
 # diffusion viscosity flag varies by Blender version
 if hasattr(d,"use_diffusion"):d.use_diffusion=True
 if hasattr(d,"surface_tension"):d.surface_tension=V if K=="surface_tension" else 0.0
 log(f"FLUID viscosity {visc:g} m2/s; baking resolution {d.resolution_max}")
 bpy.ops.fluid.bake_all()
 log("FLUID bake completed")
 for poly in domain.data.polygons:poly.use_smooth=True
 return domain
def guided_scene():
 # The animated surface has fixed topology, updated directly, then audited.
 dims={"ring_softness":(80,24,True),"stretch":(48,24,False),"stair_flow":(64,20,False)}
 nu,nv,closed=dims[K]
 duration=N/FPS
 verts,aux=model_vertices(K,0,V,duration)
 mesh=bpy.data.meshes.new("Guided specimen");mesh.from_pydata(verts,[],surface_faces(nu,nv,closed));mesh.update()
 # Normalize normals once, including closed torus and tube end caps.
 import bmesh
 bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh)
 assert all(e.is_manifold for e in bm.edges),"Nonmanifold guided surface"
 bm.free()
 obj=bpy.data.objects.new("Animated specimen",mesh);S.collection.objects.link(obj);mesh.materials.append(HERO)
 for face in mesh.polygons:face.use_smooth=True
 clamps=[]
 if K=="ring_softness":
  bpy.ops.mesh.primitive_cone_add(vertices=96,radius1=CONE_R_BOTTOM,radius2=CONE_R_TOP,depth=CONE_TOP-CONE_BOTTOM,location=(0,0,(CONE_BOTTOM+CONE_TOP)/2))
  cone=bpy.context.object;cone.name="Tapered porcelain probe";cone.data.materials.append(mat("Satin graphite ceramic",(.31,.34,.36),.42))
  for f in cone.data.polygons:f.use_smooth=len(f.vertices)==4
  b=cone.modifiers.new("Rounded rim","BEVEL");b.width=.012;b.segments=3
  cone.modifiers.new("Surface normals","WEIGHTED_NORMAL")
 elif K=="stretch":
  for side in (-1,1):
   cube("Fixture foundation",(side*1.08,0,.58),(.40,.78,.28),STEEL,.04)
   clamp=cube("Moving clamp",(side*.6,0,1.46),(.21,.66,.66),STEEL,.045)
   post=cube("Moving carriage",(side*.6,0,1.12),(.17,.40,.42),STEEL,.035)
   clamps.append((side,clamp,post))
   cube("Guide rail",(0,0,.87),(2.7,.52,.14),CERAMIC,.035) if side==-1 else None
 else:
  # One closed staircase mesh (no coincident internal box faces).
  profile=[(-1.30,.44),(-1.30,1.66),(-.62,1.66),(-.62,1.29),(0,1.29),(0,.92),(.62,.92),(.62,.55),(1.30,.55),(1.30,.44)]
  n=len(profile);vs=[(x,y,z) for y in (-.58,.58) for x,z in profile]
  fs=[tuple(range(n)),tuple(reversed(range(n,2*n)))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
  me=bpy.data.meshes.new("Single-piece stair");me.from_pydata(vs,[],fs);me.update()
  bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
  stair=bpy.data.objects.new("Porcelain stair",me);S.collection.objects.link(stair);me.materials.append(CERAMIC)
  b=stair.modifiers.new("Soft edges","BEVEL");b.width=.018;b.segments=3;stair.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
 def step(f):
  t=(f-1)/FPS;verts,aux=model_vertices(K,t,V,duration)
  for v,co in zip(mesh.vertices,verts):v.co=co
  mesh.update()
  if K=="stretch":
   for side,clamp,post in clamps:clamp.location.x=post.location.x=side*(aux/2+.085)
   if f in (max(1,N//2),N):events.append((t,.28+.25*V/100))
  elif K=="ring_softness":
   if f==max(1,round(.48*FPS)+1):events.append((t,.64-.3*V/100))
  elif f%max(1,round(.21*FPS))==0:events.append((t,.12+.12*V/100))
 return step
def audit_guided():
 global audit
 peak=0.;minz=float("inf")
 for f in range(1,N+1):
  verts,_=model_vertices(K,(f-1)/FPS,V,N/FPS)
  peak=max(peak,check_vertices(K,verts));minz=min(minz,min(v[2] for v in verts))
 audit={"status":"PASS" if peak<.00001 else "FAIL","scope":"Guided illustrative surface; sampled vertex clearance from analytic cone/treads/floor, no FEM/CFD or self-intersection certification","frames":N,"max_sampled_penetration_m":round(peak,7),"minimum_height":round(minz,5),"geometry_checks":["manifold specimen topology at initialization"]}
 (OUT/"preflight.json").write_text(json.dumps(audit,indent=2))
 log(f"PREFLIGHT {audit['status']} | {N} guided frames | max vertex penetration {peak:.6f} m")
 if audit["status"]=="FAIL":raise RuntimeError("Guided surface penetrates fixture")
def jelly_scene():
 import numpy as np
 from jelly_solver import solve,fixtures,NU,NV
 global audit
 mode=P["jelly_obstacle"];duration=N/FPS
 log("SOLVING jelly "+mode+" (inertia, elastic constraints and contact)")
 history,contact,audit=solve(mode,V,FPS,N)
 (OUT/"preflight.json").write_text(json.dumps(audit,indent=2))
 log("PREFLIGHT "+audit["status"]+" | "+str(audit["max_sampled_penetration_m"])+" m sampled penetration")
 if audit["status"]=="FAIL":raise RuntimeError("Jelly particle clearance failed")
 events.extend(contact)
 from jelly_audio_telemetry import telemetry
 if P.get("sound",True) and not P.get("preflight_only"):
  (OUT/"foley.json").write_text(json.dumps(telemetry(history,mode,V,FPS,contact)))
 mesh=bpy.data.meshes.new("Deformable torus")
 mesh.from_pydata(history[0].tolist(),[],surface_faces(NU,NV,True));mesh.update()
 obj=bpy.data.objects.new("Simulated jelly",mesh);S.collection.objects.link(obj);mesh.materials.append(HERO)
 for poly in mesh.polygons:poly.use_smooth=True
 # A single non-shrinking subdivision level improves silhouette; raw collision audit remains scoped to solver vertices.
 mod=obj.modifiers.new("Smooth jelly surface","SUBSURF");mod.levels=1;mod.render_levels=1
 objects=[]
 for kind,center,r in fixtures(mode,0,duration):
  if kind=="sphere":o=sphere("Rounded steel probe",center,r,STEEL)
  else:
   # capsule made from one lathed mesh, straight section length 1.02
   verts=[];faces=[];rings=[]
   for j in range(9):
    th=-math.pi/2+j*math.pi/16;rings.append((-.51+r*math.sin(th),r*math.cos(th)))
   for j in range(9):
    th=j*math.pi/16;rings.append((.51+r*math.sin(th),r*math.cos(th)))
   for y,rr in rings:
    for i in range(48):
     a=2*math.pi*i/48;verts.append((rr*math.cos(a),y,rr*math.sin(a)))
   for j in range(len(rings)-1):
    for i in range(48):faces.append((j*48+i,j*48+(i+1)%48,(j+1)*48+(i+1)%48,(j+1)*48+i))
   faces.extend([tuple(reversed(range(48))),tuple((len(rings)-1)*48+i for i in range(48))])
   me=bpy.data.meshes.new("Round ridge");me.from_pydata(verts,[],faces);me.update()
   o=bpy.data.objects.new("Rounded translating ridge",me);S.collection.objects.link(o);me.materials.append(STEEL)
   for poly in me.polygons:poly.use_smooth=True
   o.location=center
  objects.append(o)
 def step(f):
  mesh.vertices.foreach_set("co",np.asarray(history[f-1],dtype=np.float32).reshape(-1));mesh.update()
  for o,(_,center,_) in zip(objects,fixtures(mode,(f-1)/FPS,duration)):o.location=center
 return step
step=None
if K=="jelly_course":step=jelly_scene()
elif K in ("bounce","friction","gravity","density","damping"):native_rigid()
elif K in GUIDED:step=guided_scene()
elif K in ("softness","elasticity"):native_soft()
elif K=="brushes":step=brushes()
elif K=="magnetic":step=magnetic()
elif particle:step=particle_liquid()
else:domain=liquid()
solver=("Particle constraint jelly model" if K=="jelly_course" else "guided "+K+" illustration" if K in GUIDED else "particle-fluid approximation" if particle else "Mantaflow" if K in ("viscosity","fluidity","surface_tension") else "Exact vertical restitution model" if K=="bounce" else "Bullet rigid body" if rigids else "Blender soft body" if soft else "spring contact approximation" if K=="brushes" else "relative attraction approximation")
(OUT/"solver.json").write_text(json.dumps({"solver":solver,"value":V}))
log("SOLVER "+solver)
frame_camera();overlays()
if K=="jelly_course":pass
elif rigids:audit_rigid()
elif K in GUIDED:audit_guided()
else:
 # Soft/fluid proxy geometry is not a sphere/box system; explicit scoped preflight.
 audit={"status":"LIMITED","scope":"native sphere/box audit not applicable; visual review required","solver":solver}
 (OUT/"preflight.json").write_text(json.dumps(audit,indent=2))
 log("PREFLIGHT LIMITED | deformable/field/fluids require visual review")
if P.get("preflight_only"):
 if soft:
  lowest=float("inf")
  for f in range(1,N+1):
   S.frame_set(f);eo=soft.evaluated_get(bpy.context.evaluated_depsgraph_get())
   for v in eo.data.vertices:
    xyz=eo.matrix_world@v.co
    if not all(math.isfinite(c) for c in xyz):raise RuntimeError("Non-finite soft body mesh")
    lowest=min(lowest,xyz.z)
  audit["lowest_sampled_vertex_m"]=lowest;audit["scope"]="Soft mesh finite-coordinate and floor bound check; no complete mesh penetration guarantee"
  if lowest<-.06:audit["status"]="FAIL"
  (OUT/"preflight.json").write_text(json.dumps(audit,indent=2))
  if lowest<-.06:raise RuntimeError("Soft mesh fell through floor; inspect audit")
 log("PREFLIGHT COMPLETE");sys.exit(0)
last_soft_z=None;last_soft_event=-10000;last_fluid_count=None;last_fluid_cue=-10000
for f in range(1,N+1):
 S.frame_set(f)
 # Opening question remains visible throughout the first trial.
 if step:step(f)
 if rigids:
  for o in rigids:o.matrix_world=motion[o.name][f-1]
  bpy.context.view_layer.update()
 if frame_metric and audit.get("first_impact_frame") and f>=min(audit["first_impact_frame"].values()):
  if not P.get("comparison"):
   # Never reveal a peak before its actual first apex.
   apex=(math.sqrt(2*1.56/9.81)*(1+V))/P.get("play_speed",1.)
   if (f-1)/FPS>=apex:frame_metric.data.body=f"First rebound: {1.56*V*V:.3f} m"
 if soft:
  dg=bpy.context.evaluated_depsgraph_get();eo=soft.evaluated_get(dg)
  if any(not math.isfinite(c) for v in eo.data.vertices for c in v.co):raise RuntimeError("Non-finite soft mesh")
  z=min((eo.matrix_world@v.co).z for v in eo.data.vertices)
  if last_soft_z is not None:
   speed=(z-last_soft_z)*FPS
   if speed<-.30 and (last_soft_z>1.02>=z or last_soft_z>.49>=z) and f-last_soft_event>FPS*.15:
    events.append(((f-1)/FPS,min(1.0,abs(speed)/3)));last_soft_event=f
  if z<-.08:raise RuntimeError("Soft mesh fell through floor")
  last_soft_z=z
 # Native liquid: approximate motion cue from sampled baked surface near actual ramp/base.
 if K in ("viscosity","fluidity","surface_tension") and not particle:
  dg=bpy.context.evaluated_depsgraph_get();eo=domain.evaluated_get(dg);mesh=eo.to_mesh()
  try:
   count=0
   for vv in mesh.vertices[::max(1,len(mesh.vertices)//1200)]:
    q=eo.matrix_world@vv.co
    if (abs(q.x)<1.5 and abs(q.y)<.9 and abs(q.z-.44)<.12) or (-1.3<q.x<.8 and abs(q.y)<.6 and abs(q.z-(.83-(q.x+.24)*math.tan(.22)))<.15):count+=1
   if count and (last_fluid_count is None or abs(count-last_fluid_count)>max(4,count*.08)) and f-last_fluid_cue>=max(1,round(FPS*.3)):
    events.append(((f-1)/FPS,min(.65,.13+abs(count-(last_fluid_count or 0))*.012)));last_fluid_cue=f
   strength=min(1,abs(count-(last_fluid_count if last_fluid_count is not None else 0))/40)
   continuous_rows.append([strength,0 if count else 100,0])
   last_fluid_count=count
  finally:eo.to_mesh_clear()
 if not P.get("audio_only") and ("qa_sample_frame" not in P or f==int(P["qa_sample_frame"])):
  S.render.filepath=str(OUT/f"frame-{f:05d}.png")
  bpy.ops.render.render(write_still=True);log(f"FRAME {f}/{N}")
(OUT/"events.json").write_text(json.dumps(events))
if K=='brushes':
 audit={'status':'FAIL' if brush_audit['nonfinite'] or brush_audit['max_sampled_penetration_m']>.003 or brush_audit['contact_frames']==0 or brush_audit['min_ball_bottom_m']<brush_audit['base_top_m'] else 'PASS','scope':'sampled bristle points and actual contact frames; kinematic compliance-dependent press; no self collision or calibrated force',**brush_audit}
 (OUT/'preflight.json').write_text(json.dumps(audit,indent=2))
 if audit['status']=='FAIL':raise RuntimeError('Bristle sample audit failed')
if len(continuous_rows)==N:
 material=P.get("bristle_material","brush") if K=="brushes" else "syrup" if K=="viscosity" and V>=.0005 else "water"
 pair=[material,"metal" if K=="brushes" else "ceramic"]
 (OUT/"continuous_contacts.json").write_text(json.dumps({"fps":FPS,"scope":"bristle probe contact counts" if K=="brushes" else "particle near-surface speed proxy" if particle else "sampled native fluid contact population change; approximate flow activity","pairs":[{"materials":pair,"rows":continuous_rows}]}))
log("WORKER COMPLETE")
