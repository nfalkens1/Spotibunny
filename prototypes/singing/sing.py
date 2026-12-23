"""Draws the singing loop with the bunny rig in art/.

    python3 prototypes/singing/sing.py [output file]     # default: sing.png next to this script
"""
import sys
from pathlib import Path

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent.parent/'art'))
import loops  # noqa: E402
globals().update({k:v for k,v in vars(loops).items() if not k.startswith('__')})   # the rig's drawing helpers

SONG=(20,21,[154,159,163,166,170],30,[6.2,7.,8,8.9,7.9])
# ---------- singing
MIC=["...#####...","..#LLmdm#..",".#LWdmdmd#.",".#LmWmdmd#.",".#mdmdmdD#.",".#dmdmdDD#.","..#dmdDD#..",".#SWWSSss#.",".#########.",".#tTTTttt#.",".#tTTTttt#.","..#hhkkk#..","..#hhkkk#..","..#hhkkk#..","..#hhkkk#..","..#hhkkk#..","...#hkk#...","...#hkk#...","...#hkk#...","...#hkk#...","...#hkk#...","...#hkk#...","...#hhk#...","...#SSs#...","...#SSs#...","....###...."]
MIC_PAL={'#':(30,24,24),'L':(214,218,224),'W':(250,250,252),'m':(158,163,172),'d':(98,102,112),'D':(70,73,82),'S':(196,200,208),'s':(128,132,140),'t':(84,160,156),'T':(142,214,204),'h':(92,94,100),'k':(52,52,58)}
MOUTHS={'big':(["#########","#rrrrrrr#","#rrrrrrr#",".#rtttr#.",".#ttttt#.","..#ttt#..","...###..."],51),
        'ah':(["..#####..",".#rrrrr#.","#rrrrrrr#","#rrtttrr#",".#ttttt#.","..#####.."],51),
        'oh':([".###.","#rrr#","#rrr#","#ttt#",".###."],53),
        'mid':([".#####.","#rrrrr#",".#ttt#.","..###.."],52),
        'ee':(["#########","#wwwwwww#","#rrrrrrr#",".#ttttt#.","..#####.."],51),
        'smile':(SMILE,52)}
# frame ranges in a four-beat phrase: mouth, left eye, right eye, eyebrow lift (None = no eyebrows)
PHRASE=[(0,4,'smile','round','round',0),(4,7,'mid','round','round',0),(7,15,'big','round','round',2),(15,18,'mid','round','round',0),
        (18,21,'oh','happy','happy',0),(21,32,'ah','happy','happy',1),(32,35,'mid','happy','happy',0),
        (35,38,'smile','round','round',0),(38,48,'oh','round','round',3),(48,52,'mid','round','round',0),(52,61,'ee','round','happy',1),(61,64,'smile','round','round',0)]
def sing_face(c,cx,cy,th,k):
    _,_,mouth,el,er,lift=next(q for q in PHRASE if q[0]<=k<q[1])
    xl,yl=headpt(cx,cy,th,46.5,77.5); xr,yr=headpt(cx,cy,th,65.5,77.5)
    dx=int(round(((xl-46.5)+(xr-65.5))/2)); yl,yr=int(round(yl-77.5)),int(round(yr-77.5))
    stamp(c,BLUSH,B_PAL,40+dx,81+yl); stamp(c,BLUSH,B_PAL,66+dx,81+yr)
    for e,x0,y,layer in((el,43,yl,EYEL),(er,62,yr,EYER)):
        if e=='round': over(c,layer,dx,y-3)
        else: stamp(c,HAPPY,{'#':OUT},x0+dx,75+y)
    stamp(c,["..###","##..."],{'#':(92,76,70)},43+dx,71+yl-lift); stamp(c,["###..","...##"],{'#':(92,76,70)},64+dx,71+yr-lift)
    rows,x0=MOUTHS[mouth]; mx,my=headpt(cx,cy,th,56,83); pal=dict(M_PAL,w=(250,250,252))
    stamp(c,rows,pal if mouth!='smile' else {'#':OUT},x0+int(round(mx-56)),82+int(round(my-83)))
def singl():
    from headbang import sleeve,side_sleeve,side_paw
    N=32; X,L,R=sway(N,3.52,.11,1.2,np.array(SONG[2],float),90,6); out=[]
    bob=lambda p:1.6*(.5+.5*math.cos(4*math.pi*(p-.25)))
    E=bob_lift(lambda p:bob(p/2),N//2,.6); E=(E-E.min())/(E.max()-E.min())
    for f in range(2*N):
        k=f%N; p=k/N; s=math.sin(2*math.pi*p); x=X(p); th=-.11*s; dy=-bob(p); cx,cy=56+x,90+dy; bx=int(round(x*.5))
        ears=folds(cx,cy,th,SONG,(L[k],R[k]),0,.5*(1-E[k%16])); c=np.zeros((H,W,4),np.uint8); draw_body(c,bx,0,BODY_OPEN); side_sleeve(c,-1,bx,0,0)
        for e in ears: e.draw_stem(c)
        draw_feet(c); side_paw(c,-1,0); draw_head(c,cx,cy,th); sing_face(c,cx,cy,th,f); draw_cups(c,bx,0)
        for e in ears: e.draw_flap(c)
        # the microphone and its arm move with the body, so they stay steady
        sleeve(c,[(38.5+bx,99),(33+bx,103),(36+bx,102)],4.6)
        for j,row in enumerate(MIC): stamp(c,[row],MIC_PAL,37+bx+(1 if j<8 else 0),84+j)
        m=nub(np.hypot((XX-(41.5+bx))/6.2,(YY-100.5)/4.4)<1); put(c,m,WHITE); i=edge4(m&~edge4(m)); put(c,i&(YY>101),G2); put(c,edge4(m),OUT)
        for g in(41,44): c[98:101,g+bx]=(*G4,255)
        put(c,edge4(c[...,3]>0)&(lum(c)>120),OUT); out.append(c)
    return out,4,8

if __name__=='__main__':
    frames,beats,beat_frame=singl()
    Image.fromarray(np.concatenate(frames,1)).save(sys.argv[1] if len(sys.argv)>1 else HERE/'sing.png',optimize=True)
    print(len(frames),'frames,',beats,'beats, beatFrame',beat_frame)
