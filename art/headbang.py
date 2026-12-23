"""Headbang: poses keyed to the eight original drawings, in-betweened to 16 frames."""
from rig import *

N=16
SLEEVE=(94,92,90); SLEEVE_DARK=(66,63,61); RED=(226,44,48)
_keys=arr(source('headbang-keys.png'))
def key(k): return _keys[:,k*112:k*112+112]

# One entry per original drawing. Slam on key 2.
NECK=[89,96,99.5,100,100,99,94,87.5]             # neck pivot height
EYES=[-15,-8,-6.5,-6,-6,-6.5,-11,-19]            # eye height relative to the neck
EARS=np.array([                                  # joint angles: 0 up, 90 outward, 180 down
    [4,8,10,12,12,10,8,6],
    [38,38,30,18,8,2,-3,-8],
    [88,104,110,106,94,78,62,48],
    [100,118,128,133,134,132,128,122],
    [102,124,138,146,150,150,148,144],
    [98,126,150,166,175,180,183,186],
    [62,92,128,155,172,180,183,184],
    [6,8,26,66,112,148,172,184]],float)
SEG=[6.4,6.0,4.9,5.5,5.9,6.1,6.2,6.9]
EAR_W=[5.4,7.6,8.6,8.4,5.8]

def tween(keys,f):
    """periodic Catmull-Rom through the eight keys"""
    keys=np.asarray(keys,float); t=(f/N*8)%8; i=int(t); u=t-i; a,b,c,d=(keys[(i+j)%8] for j in(-1,0,1,2))
    return .5*(2*b+(c-a)*u+(2*a-5*b+4*c-d)*u*u+(3*b-a-3*c+d)*u**3)

def cut(k,x0,x1,y0,y1):
    """face part from an original drawing, without the white around it"""
    p=key(k)[y0:y1,x0:x1].copy(); q=lum(p)>215
    # keep white only where it is enclosed (teeth, eye shine)
    out=np.zeros_like(q); st=[(y,x) for y in range(q.shape[0]) for x in range(q.shape[1]) if q[y,x] and (y in(0,q.shape[0]-1) or x in(0,q.shape[1]-1))]
    while st:
        y,x=st.pop()
        if 0<=y<q.shape[0] and 0<=x<q.shape[1] and q[y,x] and not out[y,x]: out[y,x]=True; st+=[(y+1,x),(y-1,x),(y,x+1),(y,x-1)]
    p[out]=0; return p
EYE_L=cut(0,41,51,69,80); EYE_R=EYE_L[:,::-1]
SHOUT=cut(0,50,61,78,89); ROAR=cut(7,49,62,71,86); GRIN=cut(6,49,62,86,92)
MOUTH={0:SHOUT,1:GRIN,12:GRIN,13:SHOUT,14:ROAR,15:ROAR}
HORNS=np.zeros((23,18,4),np.uint8); HORNS[:]=key(0)[54:77,15:33]; HORNS[:,16:]=0; HORNS=HORNS[:,::-1]
MARK=["...##...##...", "...##...##...", "...##...##...", "#####...#####", "####.....####", ".............", ".............", ".............", "####.....####", "#####...#####", "...##...##...", "...##...##...", "...##...##..."]
MARK_S=["..##...##..", "..##...##..", "####...####", "###.....###", "...........", "...........", "...........", "###.....###", "####...####", "..##...##..", "..##...##.."]

def paste(c,p,x,y,within=None):
    for j,i in zip(*np.nonzero(p[...,3])):
        if 0<=y+j<H and 0<=x+i<W and (within is None or within[y+j,x+i]): c[y+j,x+i]=p[j,i]
def dist(pts):
    d=np.full((H,W),1e9)
    for a,b in zip(pts[:-1],pts[1:]):
        for t in np.linspace(0,1,30): d=np.minimum(d,np.hypot(XX-(a[0]+(b[0]-a[0])*t),YY-(a[1]+(b[1]-a[1])*t)))
    return d
def sleeve(c,pts,r=4.9):
    under=c.copy(); m=nub(dist(pts)<r); below=np.zeros_like(m); below[:-2]=m[2:]
    put(c,m,SLEEVE); put(c,m&~below,SLEEVE_DARK)
    joined=(np.hypot(XX-pts[0][0],YY-pts[0][1])<6.5)&(under[...,3]>0)&(lum(under)<130)      # no line across the shoulder
    put(c,edge4(m)&~joined,OUT)
def side_sleeve(c,side,dx,shoulder,b):
    """short arm hanging at his side; side 1 is the viewer's left"""
    sleeve(c,[(56-side*16+dx,98+shoulder),(56-side*22.5+dx*.5,102+b),(56-side*25,105+b)],4.5)
def side_paw(c,side,b):
    q=nub(np.hypot((XX-(56-side*27))/5.2,(YY-(109+b))/4.7)<1); put(c,q,WHITE); put(c,edge4(q&~edge4(q))&(YY>109+b),G2); put(c,edge4(q),OUT)
def ear(c,cy,angs,seg,side,front,head):
    rx,ry=(56-side*8.5,cy-24.5) if front else (56-side*10,cy-26.5); p=curve((rx,ry),angs,seg)
    if side<0: p[:,0]=2*rx-p[:,0]
    if not front: draw_ear(c,p,EAR_W,side,.86 if angs[-1]<90 else .5); return
    l=np.zeros_like(c); draw_ear(l,p,EAR_W,side,.0001)
    # the root melts into the top of the head
    near=np.hypot(XX-rx,YY-ry); v=lum(l); on=l[...,3]>0
    l[head&on&(((near<7.5)&(v<240))|((near<15)&(v>120)))]=(*WHITE,255)
    over(c,l)
def mark(c,rows,x,y):
    m=np.zeros((H,W),bool); o=len(rows)//2
    for j,row in enumerate(rows):
        for i,ch in enumerate(row):
            if ch=='#': m[y-o+j,x-o+i]=True
    p=np.pad(m,1); g=m.copy()
    for a in(-1,0,1):
        for b in(-1,0,1): g|=p[1+a:H+1+a,1+b:W+1+b]
    put(c,g,OUT); put(c,m,RED)

def slivers(c,full,before,ears):
    """remove crumbs of ear that show between or beside the arm"""
    left=ears&(c==full).all(-1)&(XX>56); seen=np.zeros_like(left)
    for y,x in zip(*np.nonzero(left)):
        if seen[y,x]: continue
        st=[(y,x)]; seen[y,x]=True; part=[]
        while st:
            a,b=st.pop(); part.append((a,b))
            for q in((a+1,b),(a-1,b),(a,b+1),(a,b-1)):
                if 0<=q[0]<H and 0<=q[1]<W and left[q] and not seen[q]: seen[q]=True; st.append(q)
        if len(part)<45:
            for q in part: c[q]=before[q]

def headbang():
    out=[]
    for f in range(N):
        cy=float(tween(NECK,f)); angs=tween(EARS,f); seg=float(tween(SEG,f)); eye=cy+float(tween(EYES,f))
        drop=max(-1.,(cy-91)*.6)                             # hoodie and headphones follow the head
        c=np.zeros((H,W,4),np.uint8); draw_body(c,0,-drop,BODY_OPEN); d=int(round(drop))
        # raised arm: elbow stays, forearm pumps one original frame behind the head
        low=.5+.5*math.cos(2*math.pi*(f-7)/N); hy=int(round(63+7*low)); hx=int(round(88+1.2*low))
        arm=[(75,99+d*.5),(82.5,100+low),(86.5,98.5+low),(hx+.5,95+low),(hx+.5,hy+20)]
        # other arm: short, paw beside the thigh
        b=d*.35; side_sleeve(c,1,0,d*.5,b); draw_feet(c); side_paw(c,1,b)
        draw_cups(c,0,-drop)
        head=head_mask(56,cy,0); front=angs[0]>55
        before=c.copy()
        if not front:
            for s in(1,-1): ear(c,cy,angs,seg,s,False,head)
        draw_head(c,56,cy,0)
        ey=int(round(eye)); cutrow=9 if eye-cy>-9 else 11    # the eyes narrow when he looks down
        paste(c,EYE_L[:cutrow],41,ey-5); paste(c,EYE_R[:cutrow],61,ey-5)
        if f in MOUTH: m=MOUTH[f]; paste(c,m,50 if m.shape[1]==11 else 49,ey+(5 if m is not GRIN else 4),head&~edge4(head))
        if front: before=c.copy()
        if front:
            for s in(1,-1): ear(c,cy,angs,seg,s,True,head)
        ears=(c!=before).any(-1)&~((head|(YY>104)&(XX>33)&(XX<79)) if not front else np.zeros((H,W),bool))
        put(c,edge4(c[...,3]>0)&(lum(c)>120),OUT)             # close outline gaps
        with_ears=c.copy(); limb=np.zeros_like(c); sleeve(limb,arm); sleeve(c,arm)                                        # the whole arm passes in front of the ear
        for y,x in zip(*np.nonzero(HORNS[...,3])): c[hy+y,hx-8+x]=HORNS[y,x]
        slivers(c,with_ears,before,ears&(limb[...,3]==0))
        mark(c,MARK if f in(3,4,5,6,7) else MARK_S,31,int(round(cy-20)))
        out.append(c)
    return out,1,4
