"""Read-only contact telemetry from the actual rendered particle trajectory.
Requires NumPy only in the Blender worker; no solver changes."""
import numpy as np
from jelly_solver import fixtures,normals,FLOOR,PAD

def telemetry(history,mode,softness,fps,events):
    rows=[];duration=len(history)/fps;old=None;old_centers=None
    for i,p in enumerate(history):
        t=i/fps; p=np.asarray(p); v=np.zeros_like(p) if old is None else (p-old)*fps
        obs=fixtures(mode,t,duration); centers=[np.array(o[1]) for o in obs]
        sources=[]
        floor_gap=p[:,2]-(FLOOR+PAD)
        # Smooth contact weights cover surface particles that are very close to a fixture.
        for j,(gap,n,rel) in enumerate([(floor_gap,np.broadcast_to([0,0,1],p.shape),v)]+[
            (normals(p,kind,c)[0]-(r+PAD),normals(p,kind,c)[1],
             v-(centers[k]-old_centers[k])*fps if old_centers is not None else v)
            for k,(kind,c,r) in enumerate(obs)]):
            w=np.clip(1-gap/.035,0,1);a=float(w.mean());den=max(float(w.sum()),1e-8)
            vn=np.sum(rel*n,axis=1);tangent=np.linalg.norm(rel-vn[:,None]*n,axis=1)
            speed=float(np.sum(w*tangent)/den)
            approach=float(np.sum(w*np.maximum(0,-vn))/den)
            release=float(np.sum(w*np.maximum(0,vn))/den)
            pan=float(np.clip(np.sum(w*p[:,0])/den*.4,-.65,.65))
            sources.append([round(x,5) for x in (a,speed,approach,release,pan)])
        # Deformation rate, excluding overall translation.
        shape=v-v.mean(axis=0);strain=float(np.sqrt(np.mean(np.sum(shape*shape,axis=1))))
        rows.append([round(strain,5),sources])
        old=p;old_centers=centers
    return dict(schema=1,mode=mode,softness=float(softness),fps=fps,frames=rows,impacts=events)
