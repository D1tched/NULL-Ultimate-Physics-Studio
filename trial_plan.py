"""Deterministic trial timing. No changes to legacy project schema."""
import math
def build_plan(p):
    fps=p["fps"]; values=p["values"]; plan=[]
    for i,v in enumerate(values):
        seconds=p["seconds"]
        if p["kind"]=="bounce" and p.get("pacing")=="Adaptive":
            first=math.sqrt(2*1.56/9.81)
            # Stop shortly after two rebounds, but never above the user's cap.
            target=first+.13+2*first*(v+v*v)+.28
            seconds=min(seconds,max(1.0,target))
        plan.append(dict(jelly_obstacle=(("press","ridge","spread")[i if len(values)==3 else i//4] if p["kind"]=="jelly_course" else None),value=v,frames=max(1,round(seconds*fps)),palette_index=i,comparison=False,play_speed=1.0))
    if p["kind"]=="bounce" and p.get("final_comparison") and len(values)>1:
        indices=sorted(set([0,len(values)//2,len(values)-1] if len(values)>2 else [0,1]))
        speed=p.get("comparison_speed",1.0)
        plan.append(dict(value=values[-1],frames=max(1,round((p.get("comparison_seconds") or p["seconds"])*fps)),palette_index=len(values)-1,comparison=True,play_speed=speed,compare_values=[values[i] for i in indices],compare_indices=indices))
    return plan
