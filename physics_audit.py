"""Pure Python signed sphere/OBB penetration checks (metres)."""
import math
def sphere_box_penetration(center, half, radius):
    """center is expressed in box-local coordinates. Positive means overlap."""
    q=[abs(float(c))-float(h) for c,h in zip(center,half)]
    signed=math.sqrt(sum(max(0,v)**2 for v in q))+min(max(q),0)
    return radius-signed

def swept_depth(a,b,half,radius):
    """Sample along the interval; only center-depth used for tunnelling detection
    so an ordinary rebound arc between frames does not count as a collision."""
    delta=[y-x for x,y in zip(a,b)]
    length=math.sqrt(sum(v*v for v in delta))
    steps=max(1, min(256,math.ceil(length/max(radius*.25,.005))))
    return max(sphere_box_penetration([x+d*i/steps for x,d in zip(a,delta)],half,0)
               for i in range(steps+1))

def vertical_drop(t,height,coefficient,g=9.81):
    """Exact event-driven vertical ballistic drop on horizontal rigid plane.
    Returns (height above rest, speed, [(impact time, incoming speed)])."""
    if not 0 <= coefficient <= 1 or not height >= 0 or not g > 0:
        raise ValueError("Invalid drop model")
    first=math.sqrt(2*height/g)
    if t<first:return max(0,height-.5*g*t*t),-g*t,[]
    impacts=[(first,g*first)]
    start=first;v=g*first*coefficient
    while v>.025:
        flight=2*v/g
        if t<start+flight:
            dt=t-start
            return max(0,v*dt-.5*g*dt*dt), v-g*dt,impacts
        start+=flight
        impacts.append((start,v));v*=coefficient
    return 0.,0.,impacts
