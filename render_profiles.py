"""Conservative scene-aware sample budgets; never changes simulation or resolution."""
MODES=('Fast Production','Intelligent Quality','Uncompromised Quality')
def profile_samples(mode,shot):
    if mode not in MODES: raise ValueError('Unknown optimization mode')
    if mode==MODES[2]: return 64
    if shot['type']=='experiment':
        e=shot['experiment']; complex_scene=e['kind'] in ('jelly_course','ring_softness','stretch','stair_flow','softness','elasticity','viscosity','surface_tension','fluidity') or 'glass' in e.get('material','').lower()
        reflective='metal' in e.get('material','').lower()
    elif shot['type']=='lab':
        complex_scene=shot['family'] in ('liquid','jelly');reflective=shot['fixture'] in ('steel','glass','copper')
    else:
        mats={o['material'] for o in shot['objects']}|{shot['floor_material']}
        from scene_schema import MATERIALS
        complex_scene=any(MATERIALS[m]['trans']>.1 for m in mats); reflective=any(MATERIALS[m]['metal']>.5 for m in mats)
    return (48 if complex_scene else 32 if reflective else 24) if mode==MODES[0] else (64 if complex_scene else 48 if reflective else 32)
