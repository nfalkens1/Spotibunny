"""The animation loops. Each function returns (frames, beats per loop, frame on the beat)."""
from fold import Fold
from rig import *

def sim(N,K,rest,drive_ax,drive_ay,period,stiff,damp,gx=1.,gv=1.,cycles=12,sub=20):
    """Ear joints as damped springs hanging in an accelerating head frame.
    rest: rest angles deg (0 up, + outward). drive_*: functions of phase 0..1 giving head acceleration (px/s^2, y up, x towards the ear's outside).
    returns [N][K] deviation in degrees."""
    n=N*sub; dt=period/n; d=np.zeros(K); v=np.zeros(K); out=[]
    flex=np.linspace(.12,1,K)**1.1
    for cyc in range(cycles):
        for i in range(n):
            ph=i/n; ax,ay=drive_ax(ph),drive_ay(ph)
            a=np.radians(rest+d)
            # inertial force opposes acceleration; component that increases the angle (rotating up->outward->down)
            f=(-ax)*np.cos(a)*gx+(ay)*np.sin(a)*gv
            acc=flex*np.degrees(f)*.02-stiff*(d-np.concatenate([[0],d[:-1]])*.55)-damp*v
            v=v+acc*dt; d=d+v*dt
            if cyc==cycles-1 and i%sub==0: out.append(d.copy())
    return np.array(out)
def d2(f,period,e=.004): return lambda p:(f(p+e)-2*f(p)+f(p-e))/(e*period)**2
def folds(cx,cy,th,shape,dev,stem_dev=0,lift=0.):
    """both ears; lift 0..1 swings the flap up toward the viewer, which shortens and widens it"""
    stem,length,flap,flap_len,width=shape; q=math.cos(math.radians(62*max(0.,lift))); w=np.array(width)*(1+.09*max(0.,lift))
    return [Fold(side,cx,cy,th,stem+stem_dev,length,np.array(flap)+dev[k],max(flap_len*q,10),w) for k,side in enumerate((1,-1))]
# stem angle, stem length, flap angles from crease to tip, flap length, flap half-widths
HANG=(22,13,[158,161,164,167,170],45,[6.2,6.9,7.7,8.8,8.])
HALF=(17,22,[155,160,163,166,169],28,[6.2,7.,8,8.9,7.9])
UP=(12,29,[158,163,167,170,173],26,[6.2,7.2,8,8.7,7.7])
def sway(N,amp_x,amp_th,period,A,stiff=60,damp=5):
    # x to the viewer's left first
    X=lambda p:-amp_x*math.sin(2*math.pi*p)
    tipx=lambda p:-(amp_x+28*math.sin(amp_th))*math.sin(2*math.pi*p)
    acc=d2(tipx,period)
    L=sim(N,len(A),A,lambda p:-acc(p),lambda p:0,period,stiff,damp)
    R=sim(N,len(A),A,lambda p:acc(p),lambda p:0,period,stiff,damp)
    return X,L,R
def pose(x,dy,th,ears,bx,bh,**look):
    c=np.zeros((H,W,4),np.uint8); draw_body(c,bx,bh); scale=look.pop('scale',(1,1))
    for e in ears: e.draw_stem(c)
    draw_paws(c); draw_head(c,56+x,91+dy,th,*scale); face(c,56+x,91+dy,th,**look); draw_cups(c,bx,bh)
    for e in ears: e.draw_flap(c)
    return c
def chill():
    N=32; X,L,R=sway(N,4.64,.13,1.6,np.array(HANG[2],float)); out=[]
    for k in range(N):
        p=k/N; s=math.sin(2*math.pi*p); x=X(p); th=-.13*s; dy=1.6*s*s
        out.append(pose(x,dy,th,folds(56+x,91+dy,th,HANG,(L[k],R[k])),x*.45,0,eyes='happy'))
    return out,2,8
def bob_lift(bob,N,period):
    """how far the flaps swing up while the head drops away under them, 0..1"""
    A=np.array([90.]*5); E=sim(N,5,A,lambda p:0,d2(bob,period,.012),period,330,11,gv=9.)[:,-1]
    return E
def groove():
    N=32; X,L,R=sway(N,4.43,.15,1.2,np.array(HALF[2],float),90,6)
    bob=lambda p:2.2*(.5+.5*math.cos(4*math.pi*(p-.25)))**1.5   # dips on both beats
    E=bob_lift(lambda p:-bob(p/2),N//2,.6); E=(E-E.min())/(E.max()-E.min()); out=[]
    for k in range(N):
        p=k/N; s=math.sin(2*math.pi*p); x=X(p); th=-.15*s; dy=bob(p)
        out.append(pose(x,dy,th,folds(56+x,91+dy,th,HALF,(L[k],R[k]),0,.55*(1-E[k%16])),x*.5,-dy*.5))
    return out,2,8

def bouncy():
    N=16; T=.6; Hh=8.
    def h(p):
        p%=1
        if p<.1: return -2.2*math.sin(math.pi*p/.1)          # squash on the beat
        q=(p-.1)/.9; return Hh*4*q*(1-q)
    # smoothed for the dynamics
    ps=np.arange(256)/256; hv=np.array([h(p) for p in ps]); g=np.exp(-.5*(np.arange(-20,21)/7.)**2); g/=g.sum()
    hs=np.convolve(np.r_[hv[-20:],hv,hv[:20]],g,'valid'); f=lambda p:float(np.interp((p%1)*256,np.arange(257),np.r_[hs,hs[0]]))
    E=bob_lift(f,N,T); E=(E-E.min())/(E.max()-E.min()); out=[]                  # 1 = pressed down, 0 = floating
    for k in range(N):
        y=h(k/N) if k else h(.03); sx=1+.03*max(0,-y)/2.2; z=np.zeros(5)
        ears=folds(56,91-y,0,UP,(z-7*(1-E[k]),)*2,4*E[k]-2,1-E[k])
        out.append(pose(0,-y,0,ears,0,y,scale=(sx,1/sx),mouth='big' if y>3 else 'mid',my=84))
    return out,1,0

from headbang import headbang  # noqa: E402
