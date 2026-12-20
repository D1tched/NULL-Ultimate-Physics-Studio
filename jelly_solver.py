"""Particle/constraint torus with gravity, inertia and moving analytic fixtures.
Illustrative soft-body model, not FEM; collision checks are sampled particles."""
import math
import numpy as np
NU,NV=36,12
R,TUBE=.64,.23
FLOOR=.465
PAD=.012

def smooth(x):
    x=max(0.,min(1.,x));return x*x*(3-2*x)
def fixtures(mode,t,duration):
    u=t/max(duration,1e-6)
    if mode=='press':
        z=2.55-1.48*(smooth((u-.19)/.21)-smooth((u-.45)/.17))-1.45*(smooth((u-.62)/.13)-smooth((u-.82)/.13))
        return [('sphere',(.58,0,z),.48)]
    if mode=='ridge':
        x=.32*(smooth((u-.29)/.26)-smooth((u-.61)/.26))
        return [('capsule',(x,0,.69),.26)]
    spread=.19+.56*(smooth((u-.24)/.29)-smooth((u-.63)/.25))
    return [('sphere',(-spread,0,.72),.29),('sphere',(spread,0,.72),.29)]

def topology():
    a=np.arange(NU)*2*np.pi/NU;b=np.arange(NV)*2*np.pi/NV
    aa,bb=np.meshgrid(a,b,indexing='ij')
    p=np.stack(((R+TUBE*np.cos(bb))*np.cos(aa),(R+TUBE*np.cos(bb))*np.sin(aa),TUBE*np.sin(bb)),axis=-1).reshape(-1,3)
    centers=np.stack((R*np.cos(a),R*np.sin(a),np.zeros(NU)),axis=1)
    p=np.concatenate((p,centers))
    n=NU*NV
    edges={}
    def add(i,j,k):
        if i==j:return
        e=tuple(sorted((i,j)));edges[e]=max(k,edges.get(e,0.))
    for i in range(NU):
        c=n+i
        add(c,n+(i+1)%NU,.85);add(c,n+(i+2)%NU,.35)
        for j in range(NV):
            v=i*NV+j
            for di,dj,k in [(0,1,1.),(1,0,1.),(1,1,.62),(1,-1,.62),(0,2,.5),(2,0,.5),(0,NV//2,.60)]:
                add(v,((i+di)%NU)*NV+(j+dj)%NV,k)
            add(c,v,1.25)
            add(n+(i+1)%NU,v,.55)
    ij=np.array(list(edges),dtype=np.int32)
    rest=np.linalg.norm(p[ij[:,0]]-p[ij[:,1]],axis=1)
    return p,ij,rest,np.array(list(edges.values()))
def normals(p,kind,center):
    c=np.array(center)
    q=p-c
    if kind=='capsule':q[:,1]-=np.clip(q[:,1],-.51,.51)
    d=np.linalg.norm(q,axis=1)
    n=q/np.maximum(d[:,None],1e-9)
    n[d<1e-9]=[0,0,1]
    return d,n

def solve(mode,softness,fps,frames):
    restp,edges,lengths,weights=topology()
    p=restp.copy()
    # A slight asymmetric orientation makes the impact excite real oscillation modes.
    tilt=.14 if mode=='ridge' else .085
    x=p[:,0].copy();p[:,0]=x*np.cos(tilt)+p[:,2]*np.sin(tilt);p[:,2]=-x*np.sin(tilt)+p[:,2]*np.cos(tilt)
    p[:,2]+=1.85
    if mode=='ridge':p[:,0]+=.10
    vel=np.zeros_like(p);a,b=edges.T;count=len(p);s=softness/100
    degree=np.bincount(np.r_[a,b],minlength=count).astype(float)
    step_n=max(4,math.ceil(240/fps));dt=1/fps/step_n
    # Softness controls constraint relaxation and damping. These are relative, not SI moduli.
    relax=(.94-.81*s)*weights
    trend=[];history=[];events=[];last_sound=-10
    max_pen=0.;max_strain=0.;duration=frames/fps
    for f in range(frames):
        if f:
            for j in range(step_n):
                t=((f-1)*step_n+j+1)*dt
                old=p.copy();vel[:,2]-=9.81*dt;vel*=math.exp(-(.22+.12*s)*dt);p+=vel*dt
                contact=np.zeros(count,dtype=bool);impact=0.
                obs=fixtures(mode,t,duration)
                for _ in range(8):
                    delta=p[b]-p[a];dist=np.linalg.norm(delta,axis=1)
                    c=delta*((dist-lengths)/np.maximum(dist,1e-9)*relax*.5)[:,None]
                    for axis in range(3):
                        p[:,axis]+=(np.bincount(a,c[:,axis],minlength=count)-np.bincount(b,c[:,axis],minlength=count))/degree
                    mask=p[:,2]<FLOOR+PAD
                    if np.any(mask):
                        impact=max(impact,float(np.max(np.maximum(0,-vel[mask,2]))))
                        p[mask,2]=FLOOR+PAD;contact|=mask
                    for kind,center,r in obs:
                        d,n=normals(p,kind,center);mask=d<r+PAD
                        if np.any(mask):
                            impact=max(impact,float(np.max(np.maximum(0,-np.sum(vel[mask]*n[mask],axis=1)))))
                            p[mask]+=(r+PAD-d[mask])[:,None]*n[mask];contact|=mask
                # A small final collision projection resolves overlapping constraints.
                for _ in range(3):
                    p[:,2]=np.maximum(p[:,2],FLOOR+PAD)
                    for kind,center,r in obs:
                        d,n=normals(p,kind,center);mask=d<r+PAD
                        p[mask]+=(r+PAD-d[mask])[:,None]*n[mask]
                vel=(p-old)/dt
                vel[contact]*=.985
                grounded=p[:,2]<=FLOOR+PAD+.0001
                vel[grounded,:2]*=.87
                if impact>.65 and t-last_sound>.18:
                    events.append([t,min(1.2,impact/3)]);last_sound=t
        surface=p[:NU*NV].copy()
        if not np.isfinite(surface).all():raise RuntimeError('Nonfinite jelly mesh')
        if np.max(np.abs(surface))>7:raise RuntimeError('Jelly escaped bounds')
        max_pen=max(max_pen,float(np.max(np.maximum(0,FLOOR-surface[:,2]))))
        for kind,center,r in fixtures(mode,f/fps,duration):
            d,_=normals(surface,kind,center);max_pen=max(max_pen,float(np.max(np.maximum(0,r-d))))
        max_strain=max(max_strain,float(np.max(np.abs(np.linalg.norm(p[b]-p[a],axis=1)/lengths-1))))
        history.append(surface)
        trend.append(float(np.std(surface[:,2])))
    return history,events,dict(status='PASS' if max_pen<.012 else 'FAIL',scope='Sampled soft-body surface particle/fixture clearance; no continuous triangle or self-collision certification',frames=frames,max_sampled_penetration_m=round(max_pen,6),max_edge_strain=round(max_strain,4),vertical_shape_range=round(max(trend)-min(trend),5),contact_events=len(events))
