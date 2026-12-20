"""Bounded versioned recipes; no arbitrary code and no claimed multiphysics coupling."""
from material_catalog import CATALOG
FAMILIES={
 'rigid':80,'jelly':60,'brush':60,'elastic':50,'liquid':60,'granular':40,
 'magnetic':30,'cloth':30,'compression':40,'mixed':50}
RECIPES={
 'jelly':('drop','sphere press','double press','ridge'),
 'elastic':('stretch','asymmetric stretch','sphere press','double press'),
 'liquid':('pour','splitter','channel','obstacle'),
 'granular':('pour','splitter','channel','obstacle'),
 'magnetic':('attract','sweep','dual attract'),
 'cloth':('drape','stretch','sphere press'),
 'compression':('platen','sphere press','double press','ridge'),
 'mixed':('drape','sphere press','splitter','channel','obstacle')}
MATS={
 'jelly':('gelatin','agar','silicone_gel','hydrogel','putty'),
 'elastic':('rubber','silicone','tpu','neoprene','latex'),
 'liquid':('water','oil','glycerin','liquid_soap','paint','liquid_chocolate','honey','syrup','slime','oobleck','ferrofluid','toothpaste'),
 'granular':('dry_sand','wet_sand','gravel','glass_beads','steel_pellets','kinetic_sand'),
 'magnetic':('steel_pellets','steel','cast_iron'),
 'cloth':('cotton','silk','denim','felt'),
 'compression':('sponge','memory_foam','eva_foam','expanded_polystyrene','cardboard','open_cell_foam'),
 'mixed':('cotton','rubber','gelatin','dry_sand','glass_beads','honey','water')}
FIXTURES=('steel','oak','porcelain','glass','concrete','acrylic','rubber','copper')
SCOPE={
 'jelly':'3D spring-lattice gel, approximate volume; no calibrated constitutive law',
 'elastic':'constraint lattice or membrane; relative compliance, no tearing',
 'liquid':'Native Mantaflow mesh for liquid shots; normalized viscosity, no multiphase',
 'granular':'coarse spherical grains with contact and friction, not calibrated DEM',
 'magnetic':'relative attraction field on particles, not electromagnetic solver',
 'cloth':'spring membrane with bending links, no self collision or tearing',
 'compression':'3D lattice with compliance-dependent load-proxy stroke; not calibrated force, plastic yield or fracture',
 'mixed':'one-way material/probe contact; not arbitrary two-way coupled solvers'}
def validate_lab(s):
 from scene_schema import finite
 f=s.get('family');r=s.get('recipe');m=s.get('material');b=s.get('fixture')
 if f not in RECIPES or r not in RECIPES[f] or m not in MATS[f] or b not in FIXTURES:raise ValueError('Unsupported lab family, recipe or material')
 if f=='mixed':
  if (r in ('drape','sphere press'))!=(m in ('cotton','rubber','gelatin')):raise ValueError('Mixed material/recipe mismatch: choose membrane or particles')
 return dict(family=f,recipe=r,material=m,fixture=b,level=finite(s.get('level',50),0,100,'relative setting'),
             size=finite(s.get('size',1),.65,1.25,'sample size'),drive=finite(s.get('drive',1),.7,1.3,'actuator travel'),
             geometry=s.get('geometry','cube') if s.get('geometry','cube') in ('cube','sheet','brick') else 'cube')
