"""Drawing parts for the bunny: body, head, face stamps and flexible ears."""
import math
from pathlib import Path

import numpy as np
from PIL import Image

SOURCE=Path(__file__).resolve().parent/'source'
def source(name): return Image.open(SOURCE/name).convert('RGBA')
W,H=112,128
OUT=(40,24,18); WHITE=(253,253,254); G1=(228,229,232); G2=(202,203,207); G3=(172,173,178); G4=(150,151,156)
YY,XX=np.mgrid[0:H,0:W].astype(float); XX+=.5; YY+=.5
AX=56.0   # symmetry axis in pixel-centre space
arr=lambda i:np.array(i.convert('RGBA'))
base=arr(source('base.png')); groove=arr(source('groove-key.png'))
lum=lambda a:a[...,:3].astype(int).mean(-1)

def edge4(m):
    p=np.pad(m,1); return m & ~(p[:-2,1:-1]&p[2:,1:-1]&p[1:-1,:-2]&p[1:-1,2:])
def nub(m):
    for _ in range(2):
        p=np.pad(m,1).astype(int); n=p[:-2,1:-1]+p[2:,1:-1]+p[1:-1,:-2]+p[1:-1,2:]; m=m&(n>1)
        q=np.pad(m,1); up,dn,lf,rt=q[:-2,1:-1],q[2:,1:-1],q[1:-1,:-2],q[1:-1,2:]
        m=m&~((~up&~q[:-2,2:]&~q[:-2,:-2]&~lf&~rt)|(~dn&~lf&~rt))
    return m
def put(c,m,col): c[m]=(*col,255)
def over(c,l,dx=0,dy=0):
    for y,x in zip(*np.nonzero(l[...,3])):
        if 0<=y+dy<H and 0<=x+dx<W: c[y+dy,x+dx]=l[y,x]

# ---------- body: hoodie + headphones from the mirrored clean half, paws from base
def make_body():
    b2=groove.copy(); b2[:89]=0; b2[89:,56:]=b2[89:,:56][:,::-1]
    b=b2
    l=lum(b); 
    # remove head/chin white above the collar
    for y in range(89,96):
        for x in range(W):
            if b[y,x,3] and l[y,x]>135 and not (int(b[y,x,1])>int(b[y,x,0])+25): b[y,x]=(58,57,57,255) if 49<=x<=62 else (0,0,0,0)
    n=b[89:98,49:63]; n[(lum(n)>75)&(n[...,3]>0)&~(n[...,1].astype(int)>n[...,0].astype(int)+15)]=(46,43,43,255)
    b[104:,79:]=0; b[104:,:33]=0
    return b
def paw_layer():
    lay=np.zeros_like(base); seen=set()
    B=base; L=lum(base)
    st=[(38,116),(72,116),(56,115)]; seen=set(st)
    while st:
        x,y=st.pop()
        for q in((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if q not in seen and q[1]<H and B[q[1],q[0],3] and L[q[1],q[0]]>105: seen.add(q); st.append(q)
    for x,y in seen:
        for i in(-1,0,1):
            for j in(-1,0,1):
                if B[y+j,x+i,3]: lay[y+j,x+i]=B[y+j,x+i]
    lay[113:]=base[113:]; lay[106:114,79:]=0; lay[:,:32]=0
    return lay
BODY=make_body(); PAWS=paw_layer()
def open_front():
    """Torso and feet for loops where both arms are busy: the clasped front paws and the
    sleeves leading to them are replaced by a plain hoodie front with a ribbed hem."""
    cloth=(94,92,90); soft=(80,78,76); dark=(62,59,57)
    feet=np.zeros((H,W),bool); fur=feet.copy()
    for seed in((116,38),(116,72)):
        st=[seed]; m=np.zeros((H,W),bool); m[seed]=True
        while st:
            y,x=st.pop()
            for q in((y+1,x),(y-1,x),(y,x+1),(y,x-1)):
                if q[0]<H and not m[q] and base[q][3] and lum(base[q])>105: m[q]=True; st.append(q)
        p=np.pad(m,1); fur|=m
        for a in(-1,0,1):
            for b in(-1,0,1): feet|=p[1+a:H+1+a,1+b:W+1+b]
    paws=np.zeros_like(base); paws[feet]=base[feet]; paws[106:114,79:]=0
    put(paws,feet&~fur&(lum(base)>75)&(XX>46)&(XX<66),OUT)               # bits of the removed paws
    same=(base[...,3]>0)&(((YY>113)&((XX<47)|(XX>65)))|(YY>121)); paws[same]=base[same]; feet|=same
    body=BODY.copy(); inside=(body[...,3]>0)&~edge4(body[...,3]>0)
    front=inside&(YY>102)&(YY<113)&(XX>38)&(XX<74); front[102,40:52]=False; front[102,60:72]=False
    put(body,front,cloth)
    for x in(53,58): body[102:106,x]=(*dark,255); body[106,x]=(196,198,202,255)        # drawstrings
    for y,x in((104,43),(105,44),(105,45)): body[y,x]=(*soft,255); body[y,111-x]=(*soft,255)
    gap=(YY>107)&(YY<120)&(XX>45)&(XX<67)&~feet
    put(paws,gap,cloth); put(paws,gap&(YY>113)&(YY<114),soft)
    hem=gap&(YY>114); put(paws,hem,dark); put(paws,hem&(XX.astype(int)%2==0)&(YY>115),soft)
    put(paws,(YY>120)&(YY<121)&(XX>47)&(XX<65)&~feet,OUT)
    return body,paws
BODY_OPEN,FEET=open_front()
def draw_body(c,dx,h,body=None):
    """upper hoodie moves by dx and up by h; rows 101..108 stretch; feet fixed"""
    hi=int(round(h))
    for y in range(80,113):
        if y<101-hi: s=y+hi; f=1
        elif y<108:
            t=(y-(101-hi))/(7+hi); s=101+t*7; f=1-t
        else: s=y; f=0
        s=int(s)
        if not(0<=s<H): continue
        r=(BODY if body is None else body)[s]; o=int(round(dx*f))
        xs=np.nonzero(r[:,3])[0]
        for x in xs:
            if 0<=x+o<W: c[y,x+o]=r[x]
CUPS=np.zeros_like(BODY); CUPS[89:102,40:52]=BODY[89:102,40:52]; CUPS[89:102,60:72]=BODY[89:102,60:72]
CUPS[89:97,50:52]=0; CUPS[89:97,60:62]=0
def draw_cups(c,dx,h): over(c,CUPS,int(round(dx)),-int(round(h)))
def draw_paws(c): over(c,PAWS)
def draw_feet(c): over(c,FEET)

# ---------- head
def head_mask(cx,cy,th,sx=1.,sy=1.):
    """cx,cy: position of the neck pivot (rest 56,91)."""
    c,s=math.cos(th),math.sin(th); X=XX-cx; Y=YY-cy
    x=(c*X+s*Y)/sx; y=(-s*X+c*Y)/sy; y=y+91-79.
    up=np.abs(x/20.)**2.1+np.abs(np.minimum(y,0)/20.6)**2.25
    dn=np.abs(x/20.)**2.2+np.abs(np.maximum(y,0)/13.6)**2.2
    return np.where(y<0,up,dn)<1
def draw_head(c,cx,cy,th,sx=1.,sy=1.):
    m=nub(head_mask(cx,cy,th,sx,sy)); e=edge4(m); put(c,m,WHITE)
    i1=edge4(m&~e)
    low=YY>cy-26
    put(c,i1&low,G1); put(c,i1&(YY>cy-10),G2); put(c,e,OUT)
def headpt(cx,cy,th,x,y):
    X,Y=x-56,y-91; return cx+math.cos(th)*X-math.sin(th)*Y, cy+math.sin(th)*X+math.cos(th)*Y

# ---------- stamps
def stamp(c,rows,pal,x,y):
    for j,r in enumerate(rows):
        for i,ch in enumerate(r):
            if ch in pal: c[y+j,x+i]=(*pal[ch],255)
E_ROWS=["..###..",".##oo#.","###oo##","#######","#######",".bbbbb.","..bbb.."]
# eye shape; the colours come from the base picture
def _eye(x0):
    l=np.zeros_like(base)
    for j,row in enumerate(E_ROWS):
        for i,ch in enumerate(row):
            if ch!='.': l[77+j,x0+i]=base[77+j,x0+i]
    return l
EYEL,EYER=_eye(43),_eye(62)
HAPPY=["..###..",".##.##.","##...##","#.....#"]
SMILE=["#..#..#",".##.##."]
M_MID=[".#####.","#rrrrr#",".#ttt#.","..###.."]
M_BIG=["#########","#rrrrrrr#","#rrrrrrr#",".#rtttr#.",".#ttttt#.","..#ttt#..","...###..."]
M_O=["..###..",".#rrr#.","#rrrrr#","#rtttr#",".#ttt#.","..###.."]
M_PAL={'#':(48,20,20),'r':(110,34,38),'t':(178,62,66)}
BLUSH=[".PPPP.","pPPPPp"]
B_PAL={'p':(250,222,222),'P':(246,200,200)}
def face(c,cx,cy,th,eyes='round',mouth='smile',blush=True,ey=80.5,my=85.):
    xl,yl=headpt(cx,cy,th,46.5,ey); xr,yr=headpt(cx,cy,th,65.5,ey)
    dx=int(round(((xl-46.5)+(xr-65.5))/2)); yl=int(round(yl-ey)); yr=int(round(yr-ey)); y0=int(ey)
    if blush:
        stamp(c,BLUSH,B_PAL,40+dx,y0+4+yl); stamp(c,BLUSH,B_PAL,66+dx,y0+4+yr)
    if eyes=='round':
        over(c,EYEL,dx,y0-80+yl); over(c,EYER,dx,y0-80+yr)
    elif eyes=='happy':
        stamp(c,HAPPY,{'#':OUT},43+dx,y0-2+yl); stamp(c,HAPPY,{'#':OUT},62+dx,y0-2+yr)
    mx,m_y=headpt(cx,cy,th,56,my); mx=int(round(mx-56)); m_y=int(round(m_y-my)); my=int(my)
    R,ox={'smile':(SMILE,52),'mid':(M_MID,52),'big':(M_BIG,51),'o':(M_O,52)}[mouth]
    stamp(c,R,M_PAL if mouth!='smile' else {'#':OUT},ox+mx,my-1+m_y)

# ---------- ears
def curve(root,angs,seglen):
    """angs: absolute angles in degrees, 0=up, positive = outward (towards viewer-left for left ear). returns pts"""
    p=[np.array(root,float)]
    for a in angs: p.append(p[-1]+seglen*np.array([-math.sin(math.radians(a)),-math.cos(math.radians(a))]))
    return np.array(p)
def smooth(p,n=90):
    # Catmull-Rom
    q=np.vstack([2*p[0]-p[1],p,2*p[-1]-p[-2]]); out=[]; m=len(p)-1
    for t in np.linspace(0,m-1e-6,n):
        i=int(t);u=t-i;a,b,c,d=q[i:i+4]
        out.append(.5*((2*b)+(-a+c)*u+(2*a-5*b+4*c-d)*u*u+(-a+3*b-3*c+d)*u**3))
    return np.array(out)
def draw_ear(c,pts,width,side,inner=0.,shade=-1):
    """side=+1 left ear, -1 right ear (pts already in screen space). inner: fraction of length showing the inside."""
    q=smooth(pts); n=len(q); s=np.linspace(0,1,n); w=np.interp(s,[0,.15,.45,.8,1],width)
    d=np.full((H,W),1e9); idx=np.zeros((H,W),int)
    for k in range(n):
        r=np.hypot(XX-q[k,0],YY-q[k,1])-w[k]; b=r<d; d[b]=r[b]; idx[b]=k
    m=nub(d<0)
    T=np.gradient(q,axis=0); T/=np.linalg.norm(T,axis=1)[:,None]+1e-9
    lat=((XX-q[idx,0])*(-T[idx,1])+(YY-q[idx,1])*T[idx,0])/w[idx]   # + = right of travel in screen coords
    S_=s[idx]
    # crease: later parts lie over earlier ones where the ear is folded
    put(c,m,WHITE)
    # shading on the side facing down/inwards
    lt=lat*side*shade
    put(c,m&(lt>.45),G1); put(c,m&(lt>.68),G2); 
    up3=np.zeros_like(m); up3[:-4]=m[4:]; put(c,m&~up3&(S_>.86),G2)
    if inner>0:
        z=m&(S_<inner)&(np.abs(lat)<.42*np.clip((inner-S_)/.22,0,1)**.6); put(c,z,G3); 
        put(c,edge4(z),G4)
    put(c,m&(S_<.12)&(lt>-.2),G3 if inner==0 else G2)
    put(c,edge4(m),OUT)
def mirror(p): p=p.copy(); p[:,0]=112-p[:,0]; return p
