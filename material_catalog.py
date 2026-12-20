"""Material registry: authored visual/acoustic presets, not laboratory measurements.
Catalog entries advertise solver coverage rather than promising arbitrary coupling.
"""
import copy,itertools
GROUPS=[
 ('brittle','glass','glass', 'glass tempered_glass porcelain polished_stone concrete ice'),
 ('metal','metal','metal','steel aluminium copper brass cast_iron titanium'),
 ('polymer','plastic','plastic','acrylic polycarbonate abs nylon hdpe hardened_resin'),
 ('elastic','rubber','rubber','rubber silicone tpu neoprene latex foam_rubber'),
 ('gel','gelatin',None,'gelatin agar silicone_gel hydrogel putty modelling_clay'),
 ('fibrous','brush',None,'cotton silk denim felt nylon_bristles silicone_bristles'),
 ('granular','sand',None,'dry_sand wet_sand gravel glass_beads steel_pellets kinetic_sand'),
 ('porous','foam',None,'sponge memory_foam eva_foam expanded_polystyrene cardboard open_cell_foam'),
 ('wood','wood','wood','pine oak bamboo plywood cork fibreboard'),
 ('liquid','water',None,'water oil glycerin liquid_soap paint liquid_chocolate'),
 ('complex_fluid','syrup',None,'honey syrup slime oobleck ferrofluid toothpaste'),
]
BASE_FOR={'porcelain':'ceramic','polished_stone':'stone','concrete':'stone','ice':'ice'}
SOUND_FOR={'porcelain':'ceramic','polished_stone':'stone','concrete':'stone','ice':'ice','glass_beads':'glass','steel_pellets':'metal','honey':'syrup','slime':'slime','oobleck':'syrup','ferrofluid':'water','toothpaste':'syrup','oil':'water','glycerin':'syrup','liquid_soap':'slime','paint':'water','liquid_chocolate':'syrup','putty':'rubber','modelling_clay':'rubber','silicone_gel':'gelatin','hydrogel':'gelatin','cotton':'brush','silk':'brush','denim':'brush','felt':'brush'}
DENSITY={'steel':7850,'aluminium':2700,'copper':8960,'brass':8500,'cast_iron':7200,'titanium':4500,'acrylic':1180,'polycarbonate':1200,'abs':1050,'nylon':1140,'hdpe':950,'hardened_resin':1150,'pine':500,'oak':750,'bamboo':700,'plywood':600,'cork':240,'fibreboard':750,'silicone':1150,'tpu':1200,'neoprene':1250,'latex':950,'foam_rubber':120,'tempered_glass':2500,'concrete':2300}
COLORS={'copper':[.65,.21,.09],'brass':[.65,.42,.10],'aluminium':[.65,.68,.72],'titanium':[.33,.36,.4],'cast_iron':[.18,.19,.21],'pine':[.66,.40,.17],'oak':[.44,.22,.085],'bamboo':[.68,.57,.26],'porcelain':[.86,.84,.79],'acrylic':[.09,.50,.68]}
# relative acoustic texture centres; continuous synthesis uses recorded texture families.
TEXTURES={'glass':('glass',.7),'wood':('wood',.8),'metal':('metal',.8),'ceramic':('stone',.8),'stone':('stone',.75),'ice':('glass',.55),'plastic':('rubber',.65),'rubber':('rubber',.8),'gelatin':('gel',.85),'slime':('gel',.95),'brush':('brush',.9),'sand':('sand',.9),'foam':('rubber',.4),'water':('water',.85),'syrup':('syrup',.85)}
CATALOG={}
for group,sound,base,names in GROUPS:
 for name in names.split():
  # Foam rubber is deformable, not a rigid sphere profile. Other elastic entries
  # can be used as rigid restitution proxies only, not deformation simulations.
  rigid=BASE_FOR.get(name,base) if name!='foam_rubber' else None
  acoustic=SOUND_FOR.get(name,sound)
  CATALOG[name]={'family':group,'audio_parent':acoustic,'rigid_base':rigid,'coverage':'rigid approximation' if rigid else 'catalog only / existing specialist where applicable','density_kg_m3':DENSITY.get(name)}
# Authored tonal bias relative to acoustic family, not measured resonant frequencies.
TONE={'steel':1.02,'aluminium':1.08,'copper':.88,'brass':.96,'cast_iron':.78,'titanium':1.05,'pine':.95,'oak':.86,'bamboo':1.07,'plywood':.92,'cork':.77,'fibreboard':.82,'acrylic':1.07,'polycarbonate':.96,'abs':.9,'nylon':1.04,'hdpe':.83,'hardened_resin':1.02,'silicone':.83,'tpu':1.05,'neoprene':.88,'latex':1.06,'foam_rubber':.78,'gelatin':.92,'agar':.98,'silicone_gel':.82,'hydrogel':1.04,'putty':.79,'modelling_clay':.76,'cotton':.88,'silk':1.04,'denim':.92,'felt':.78,'nylon_bristles':1.04,'silicone_bristles':.87,'dry_sand':1.04,'wet_sand':.81,'gravel':.87,'glass_beads':1.03,'steel_pellets':.93,'kinetic_sand':.78,'sponge':.82,'memory_foam':.76,'eva_foam':.92,'expanded_polystyrene':1.08,'cardboard':.9,'open_cell_foam':.85,'oil':.88,'glycerin':.8,'liquid_soap':.95,'paint':.91,'liquid_chocolate':.78,'honey':.81,'syrup':.91,'slime':.86,'oobleck':.92,'ferrofluid':.96,'toothpaste':.76,'tempered_glass':1.06,'porcelain':.92,'polished_stone':.8,'concrete':.82,'ice':1.03}
for name,p in CATALOG.items():p['tone_scale']=TONE.get(name,1.)
def tone_pair(a,b):
 return 1. if {a,b}=={'glass','wood'} else (TONE.get(a,1.)+TONE.get(b,1.))/2
ALIASES={'metal':'steel','wood':'oak','ceramic':'porcelain','stone':'polished_stone','plastic':'abs','foam':'memory_foam','sand':'dry_sand','brush':'nylon_bristles'}
def acoustic_parent(name):
 return CATALOG.get(name,{}).get('audio_parent',name)
def extend_rigid(materials):
 for name,p in CATALOG.items():
  base=p['rigid_base']
  if not base or name in materials:continue
  d=copy.deepcopy(materials[base])
  if p['density_kg_m3']:d['density']=p['density_kg_m3']
  if name in COLORS:d['color']=COLORS[name]
  if name=='acrylic':d.update(trans=.82,rough=.14,ior=1.49)
  materials[name]=d
def describe_pair(a,b):
 pa,pb=CATALOG[a],CATALOG[b]
 return {'a':a,'b':b,'families':[pa['family'],pb['family']], 'audio_parents':[pa['audio_parent'],pb['audio_parent']], 'rigid_ready':bool(pa['rigid_base'] and pb['rigid_base']), 'status':'rigid approximation supported' if pa['rigid_base'] and pb['rigid_base'] else 'coupled physics not implemented; specialist or review required'}
