"""Folded ears: a stem behind the head and a wide flap that falls toward the viewer."""
from rig import *

def _dist(q,w):
    d=np.full((H,W),1e9); idx=np.zeros((H,W),int)
    for k in range(len(q)):
        r=np.hypot(XX-q[k,0],YY-q[k,1])-w[k]; b=r<d; d[b]=r[b]; idx[b]=k
    return d,idx
def _lateral(q,w,idx):
    T=np.gradient(q,axis=0); T/=np.linalg.norm(T,axis=1)[:,None]+1e-9
    return ((XX-q[idx,0])*(-T[idx,1])+(YY-q[idx,1])*T[idx,0])/w[idx]

class Fold:
    """One ear. Angles in degrees: 0 up, 90 outward, 180 down."""
    def __init__(s,side,cx,cy,th,stem,length,flap,flap_len,width,rootx=10.5):
        s.side=side; rx,ry=headpt(cx,cy,th,56-side*rootx,65); tilt=-side*math.degrees(th)
        p=curve((rx,ry),np.array([stem*.7,stem,stem*1.1])+tilt,length/3)
        a=np.asarray(flap,float)+tilt*.4; q=curve(p[-1]-np.array([rx*0,0]),a,flap_len/len(a))
        if True:   # curve() works for the left ear; mirror about the root for the right one
            if side<0: q[:,0]=2*rx-q[:,0]; p[:,0]=2*rx-p[:,0]
        s.stem=smooth(p,40); s.flap=smooth(q,70)
        s.sw=np.interp(np.linspace(0,1,40),[0,.5,1],[5.4,6.2,6]); s.fw=np.interp(np.linspace(0,1,70),[0,.12,.45,.82,1],width)
        s.fmask=nub(_dist(s.flap,s.fw)[0]<0)
    def draw_stem(s,c):
        d,i=_dist(s.stem,s.sw); m=nub(d<0); lat=_lateral(s.stem,s.sw,i)
        put(c,m,WHITE); put(c,m&(np.abs(lat+s.side*.1)<.62),G3)
        f=s.fmask; near=f.copy()                       # shadow cast by the flap
        for _ in range(3): p=np.pad(near,1); near=p[:-2,1:-1]|p[2:,1:-1]|p[1:-1,:-2]|p[1:-1,2:]|near
        put(c,m&near&~f&(np.abs(lat+s.side*.1)<.75),G4); put(c,edge4(m),OUT)
    def draw_flap(s,c):
        m=s.fmask; d,i=_dist(s.flap,s.fw); lat=_lateral(s.flap,s.fw,i)*s.side*-1
        sh=np.zeros_like(m)                            # thin contact shadow on the head
        sh[1:]|=m[:-1]; k=2; 
        if s.side>0: sh[:,1:]|=m[:,:-1]
        else: sh[:,:-1]|=m[:,1:]
        white=(lum(c)>245)&(c[...,3]>0); put(c,sh&~m&white,G2)
        put(c,m,WHITE); put(c,m&(lat>.58),G1); put(c,m&(lat>.76),G2)
        up=np.zeros_like(m); up[:-3]=m[3:]; put(c,m&~up&(i>45),G2)
        put(c,edge4(m),OUT)
