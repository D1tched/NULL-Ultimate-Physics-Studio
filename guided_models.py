"""Deterministic illustrative geometry models, not engineering-grade solvers.
All positions in Blender scene units. Pure Python for reproducible preflight."""
import math
GUIDED={"ring_softness","stretch","stair_flow"}
CONE_BOTTOM=.44; CONE_TOP=1.60; CONE_R_BOTTOM=.90; CONE_R_TOP=.20
STAIRS=[(-1.30,-.62,1.66),(-.62,.0,1.29),(0,.62,.92),(.62,1.30,.55)]
def smooth(t):
    t=max(0.,min(1.,t));return t*t*(3-2*t)
def cone_radius(z):
    return CONE_R_BOTTOM+(CONE_R_TOP-CONE_R_BOTTOM)*(z-CONE_BOTTOM)/(CONE_TOP-CONE_BOTTOM)
def stair_height(x):
    return max([.44]+[h for a,b,h in STAIRS if a-1e-9<=x<=b+1e-9])
def ring(t,value,nu=80,nv=24):
    s=value/100; impact=.44; settle=smooth((t-impact)/.42)
    major=.52+.27*s*settle
    radial=.145*(1+.22*s*settle);vertical=.145*(1-.42*s*settle)
    # Bottom of tube aligns with the cone's taper at the inner ring radius.
    slope=(CONE_R_BOTTOM-CONE_R_TOP)/(CONE_TOP-CONE_BOTTOM)
    stop=CONE_BOTTOM+(CONE_R_BOTTOM-major+.006)/slope+math.hypot(radial/slope,vertical)
    z=max(stop,2.48-4.905*min(t,impact)**2-(max(0,t-impact)*2.1))
    out=[]
    for i in range(nu):
        a=2*math.pi*i/nu
        for j in range(nv):
            b=2*math.pi*j/nv
            zz=z+vertical*math.sin(b)-.045*s*settle*(.5+.5*math.cos(3*a))
            radius=major+radial*math.cos(b)+.030*s*settle*math.cos(3*a)
            if CONE_BOTTOM<=zz<=CONE_TOP:radius=max(radius,cone_radius(zz)+.006)
            out.append((radius*math.cos(a),radius*math.sin(a),zz))
    return out
def stretch(t,value,nu=48,nv=24):
    # Periodic loading/unloading. Same phase, increasing compliance.
    phase=(1-math.cos(2*math.pi*t))*.5
    span=1.0+1.10*(value/100)*phase
    out=[]
    for i in range(nu):
        u=i/(nu-1);x=(u-.5)*span
        section=.205/math.sqrt(span)
        rad=section*(1+.25*math.cos(2*math.pi*u)*phase)
        for j in range(nv):
            a=2*math.pi*j/nv;out.append((x,rad*math.cos(a),1.46+rad*math.sin(a)))
    return out,span
def flow(t,value,nu=64,nv=20):
    s=value/100;front=min(1.24,-1.20+(.76+1.55*(1-s))*max(0,t))
    front=max(-1.18,front)
    out=[]
    for i in range(nu):
        u=i/(nu-1);x=-1.20+(front+1.20)*u
        # Transition down only after the leading edge, remaining above the tread.
        top=1.66
        for edge,drop in [(-.62,.37),(0,.37),(.62,.37)]:
            top-=drop*smooth((x-edge)/.18)
        top=max(top,stair_height(x))
        taper=max(.10,min(1.,math.sqrt(max(0,1-u)*12)))
        ry=(.23-.10*s)*taper*(1+.035*math.sin(12*x-5*t))
        rz=(.062+.055*s)*taper
        for j in range(nv):
            a=2*math.pi*j/nv;out.append((x,ry*math.cos(a),top+rz+.008+rz*math.sin(a)))
    return out,front
def surface_faces(nu,nv,closed=False):
    faces=[(i*nv+j,((i+1)%nu)*nv+j,((i+1)%nu)*nv+(j+1)%nv,i*nv+(j+1)%nv) for i in range(nu if closed else nu-1) for j in range(nv)]
    if not closed:faces.extend([tuple(reversed(range(nv))),tuple((nu-1)*nv+j for j in range(nv))])
    return faces
def model_vertices(kind,t,value,duration):
    if kind=="ring_softness":return ring(t,value),None
    if kind=="stretch":return stretch(t/max(duration,1e-8),value)
    if kind=="stair_flow":return flow(t,value)
    raise ValueError(kind)
def check_vertices(kind,vertices):
    if not all(math.isfinite(c) for v in vertices for c in v):raise ValueError("Nonfinite specimen")
    if kind=="ring_softness":
        return max([0.]+[cone_radius(z)-math.hypot(x,y) for x,y,z in vertices if CONE_BOTTOM<=z<=CONE_TOP]+[.44-z for x,y,z in vertices])
    if kind=="stair_flow":return max([0.]+[stair_height(x)-z for x,y,z in vertices])
    return max([0.]+[.44-z for x,y,z in vertices])
