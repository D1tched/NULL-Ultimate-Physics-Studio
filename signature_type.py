"""Camera-aligned Signature Studio. Font bundled under SIL OFL.
No new dependencies; no physics changes. Existing videos have baked-in captions."""
from pathlib import Path
def draw(scene,cam,aspect,background,main,heading='MATERIAL TEST',accent=(.42,.12,.68),note=None):
 import bpy
 width=cam.data.ortho_scale*(9/16 if aspect=='9:16' else 1)
 height=cam.data.ortho_scale*(1 if aspect=='9:16' else 9/16)
 origin_x=-width*.42
 top=height*.34+cam.data.shift_y*cam.data.ortho_scale
 ink=(.96,.96,.96) if background=='Charcoal' else (.018,.024,.035)
 muted=(.76,.80,.84) if background=='Charcoal' else (.09,.10,.12)
 font=bpy.data.fonts.load(str(Path(__file__).parent/'fonts'/'Manrope_700Bold.ttf'),check_existing=True)
 def material(name,color):
  ma=bpy.data.materials.new(name);ma.use_nodes=True;ns=ma.node_tree.nodes;ns.clear()
  e=ns.new('ShaderNodeEmission');e.inputs[0].default_value=(*color,1);out=ns.new('ShaderNodeOutputMaterial');ma.node_tree.links.new(e.outputs[0],out.inputs[0]);return ma
 def text(txt,x,y,sz,color):
  cu=bpy.data.curves.new('Signature label','FONT');cu.font=font;cu.body=txt;cu.size=sz*width;cu.align_x='LEFT';ob=bpy.data.objects.new('Signature label',cu);scene.collection.objects.link(ob);ob.parent=cam;ob.location=(x,y,-1.95);cu.materials.append(material('Signature ink',color))
  bpy.context.view_layer.update()
  if ob.dimensions.x>width*.78:cu.size*=width*.78/ob.dimensions.x
  return ob
 # Set margins and line spacing in image-width units so 9:16 and 16:9 both fit.
 x=origin_x+width*.025
 # The material pair is the main context line; keep the experiment name separate.
 if ' - ' in heading:
  pair,action=heading.split(' - ',1)
  text(pair,x,top,.078,ink)
  text(action,x,top-width*.065,.052,muted)
  text(main,x,top-width*.169,.139,ink)
  text('RENDER THEORY',x,top-width*.224,.041,muted)
  if note:text(note,x,top-width*.268,.034,muted)
  h=width*(.290 if note else .250)
 else:
  text(heading,x,top,.065,ink)
  text(main,x,top-width*.111,.139,ink)
  text('RENDER THEORY',x,top-width*.167,.041,muted)
  if note:text(note,x,top-width*.211,.034,muted)
  h=width*(.235 if note else .195)
 bw=width*.006
 mesh=bpy.data.meshes.new('Accent bar');mesh.from_pydata([(0,0,0),(bw,0,0),(bw,-h,0),(0,-h,0)],[],[(0,1,2,3)]);mesh.update()
 bar=bpy.data.objects.new('Signature accent',mesh);scene.collection.objects.link(bar);bar.parent=cam;bar.location=(origin_x,top+width*.018,-1.96)
 # Dark materials still need a visible accent on charcoal.
 color=tuple(max(.05,min(1,float(c))) for c in accent);mesh.materials.append(material('Signature color',color))
