# Mapas 3D de lluvia en paralelo (oct. 2025 | oct. 2026), luego un mapa con cambio por departamento y puntos de temperatura
import json, numpy as np, math, sys, subprocess
from PIL import Image, ImageDraw, ImageFilter
D=json.load(open('clima_grid.json')); CS=D['CS']
cells=np.array(D['cells']); G=[np.array(g) for g in D['G']]; celldep=D['celldep']
DEP=json.load(open('deptos.json'))
TL=json.load(open('tiempos2.json'))
FPS=30; W,H=1080,1920; SS=2; BG=(238,241,245)
cl=math.cos(math.radians(4)); TH=math.radians(-12); ct=math.cos(math.radians(48))
LAY={'dual':[dict(S=40,ox=292,oy=1030,pm=TL['px_mm_dual']),dict(S=40,ox=800,oy=1030,pm=TL['px_mm_dual'])],
     'single':dict(S=74,ox=500,oy=1060)}
def proj(L,lo,la,h=0.0):
    x=(lo+72.95)*cl*L['S']; y=-(la-4.1)*L['S']
    xr=x*math.cos(TH)-y*math.sin(TH); yr=x*math.sin(TH)+y*math.cos(TH)
    return L['ox']+xr, L['oy']+yr*ct-h, yr
corn=[(0,0),(CS,0),(CS,CS),(0,CS)]
def geom(L):
    b=[];d=[]
    for lo,la in cells:
        ps=[proj(L,lo+a,la+c) for a,c in corn]; b.append([(p[0],p[1]) for p in ps]); d.append(np.mean([p[2] for p in ps]))
    b=np.array(b); return b,np.argsort(d)
GEO={'d0':geom(LAY['dual'][0]),'d1':geom(LAY['dual'][1]),'s':geom(LAY['single'])}
FACES=[(0,1),(1,2)]
def facing(pts):
    cx,cy=pts.mean(0); return [(a,b) for a,b in [(0,1),(1,2),(2,3),(3,0)] if (pts[a][1]+pts[b][1])/2-cy>0.5]
FACES=facing(GEO['s'][0][0])
RAMP=[(0,(211,217,225)),(1.5,(198,212,234)),(5,(150,183,236)),(12,(95,145,226)),(22,(47,98,196)),(40,(24,58,140)),(70,(20,40,75))]
def color(v):
    for (a,ca),(b,cb) in zip(RAMP,RAMP[1:]):
        if v<=b: t=(v-a)/(b-a); return tuple(int(ca[i]+(cb[i]-ca[i])*t) for i in range(3))
    return RAMP[-1][1]
def hexc(h): return tuple(int(h[i:i+2],16) for i in (1,3,5))
def depcolor(n):
    v=DEP['lluvia'].get(n)
    if not v or v[2]<5: return hexc('#e6e9ee')
    p=100*(v[1]-v[0])/v[0]
    for lim,c in TL['bins']:
        if p<=lim: return hexc(c)
    return hexc(TL['bins'][-1][1])
outline=[(lo,la) for lo,la in D['outline'][0]]
def shadow(L):
    sh=Image.new('L',(W*SS,H*SS),0); ImageDraw.Draw(sh).polygon([((p[0]+L['S']/74*14)*SS,(p[1]+L['S']/74*22)*SS) for p in (proj(L,lo,la) for lo,la in outline)],fill=60)
    return sh.filter(ImageFilter.GaussianBlur(18*SS*L['S']/74))
SH={'d':Image.composite(Image.new('L',(W*SS,H*SS),0),Image.new('L',(W*SS,H*SS),0),Image.new('L',(W*SS,H*SS),0)),'s':shadow(LAY['single'])}
d0=shadow(LAY['dual'][0]); d1=shadow(LAY['dual'][1]); SH['d']=Image.fromarray(np.maximum(np.asarray(d0),np.asarray(d1)))
def draw3d(dr,key,g,k):
    base,order=GEO[key]; L=LAY['dual'][int(key[1])] if key[0]=='d' else LAY['single']; pm=L.get('pm',TL['px_mm_single'])
    for c in order:
        v=float(g[c]) if g is not None else 0.0; h=v*pm*k; col=color(v*k)
        pts=base[c]; top=[(x*SS,(y-h)*SS) for x,y in pts]
        if h>0.5:
            for a,b in FACES: dr.polygon([top[a],top[b],(pts[b][0]*SS,pts[b][1]*SS),(pts[a][0]*SS,pts[a][1]*SS)],fill=tuple(int(x*(0.8 if (a,b)==FACES[0] else 0.9)) for x in col))
        dr.polygon(top,fill=col)
def drawflat(dr,fills=None):
    base,order=GEO['s']
    for c in order:
        col=fills[c] if fills is not None else RAMP[0][1]
        dr.polygon([(x*SS,y*SS) for x,y in base[c]],fill=col,outline=col)
def borders(dr,alpha_col):
    L=LAY['single']
    for line in D['deplines']:
        pts=[(proj(L,lo,la)[0]*SS,proj(L,lo,la)[1]*SS) for lo,la in line]; dr.line(pts,fill=alpha_col,width=int(1.6*SS))
def gday(y,d):
    i0=int(math.floor(d)); i1=min(29,i0+1); w=d-i0; return G[y][i0]*(1-w)+G[y][i1]*w
ease=lambda f:0.5-0.5*math.cos(math.pi*max(0,min(1,f)))
ORDER=sorted(set(celldep),key=lambda n:(100*(DEP['lluvia'][n][1]-DEP['lluvia'][n][0])/DEP['lluvia'][n][0]) if n in DEP['lluvia'] and DEP['lluvia'][n][2]>=5 else 999)
temp=sorted(D['temp'],key=lambda r:r[1])
def frame(t):
    P=TL['p']
    if t<P['cross'][0]:
        im=Image.new('RGB',(W*SS,H*SS),BG); im.paste(Image.new('RGB',im.size,(205,211,220)),(0,0),SH['d']); dr=ImageDraw.Draw(im)
        if t<P['anim'][0]: d=0; k=ease((t-P['grow'][0])/(P['grow'][1]-P['grow'][0]))
        elif t<P['anim'][1]: d=29*(t-P['anim'][0])/(P['anim'][1]-P['anim'][0]); k=1
        elif t<P['flat'][0]: d=29; k=1
        else: d=29; k=1-ease((t-P['flat'][0])/(P['flat'][1]-P['flat'][0]))
        draw3d(dr,'d0',gday(0,d),k); draw3d(dr,'d1',gday(1,d),k)
        im=im.resize((W,H),Image.LANCZOS)
        fi=max(0,min(1,(t-0.3)/1.0)); 
        return im if fi>=1 else Image.blend(Image.new('RGB',(W,H),BG),im,fi)
    # mapa único
    im=Image.new('RGB',(W*SS,H*SS),BG); im.paste(Image.new('RGB',im.size,(205,211,220)),(0,0),SH['s']); dr=ImageDraw.Draw(im)
    a,b=P['choro']; fills=None; bord=0
    if t>=a:
        fills=[]; 
        f_out=1-ease((t-P['chorofade'][0])/(P['chorofade'][1]-P['chorofade'][0])) if t>=P['chorofade'][0] else 1
        for c in range(len(cells)):
            n=celldep[c]; i=ORDER.index(n); ti=a+0.4+i/len(ORDER)*1.8; f=ease((t-ti)/0.4)*f_out
            base=RAMP[0][1]; tgt=depcolor(n); fills.append(tuple(int(base[j]+(tgt[j]-base[j])*f) for j in range(3)))
        bord=f_out
    drawflat(dr,fills)
    if bord>0: borders(dr,tuple(int(BG[j]+(255-BG[j])*bord) for j in range(3)))
    if t>=TL['temp'][0]:
        n=len(temp); L=LAY['single']
        for i,(la,lo,a0,b0) in enumerate(temp):
            ti=TL['temp'][0]+i/n*TL['temp'][1]
            if t<ti: continue
            s=min(1,(t-ti)/0.25); r=7.5*s*SS; x,y,_=proj(L,lo,la); cc=(224,102,79) if b0>a0 else (31,111,224)
            dr.ellipse([x*SS-r,y*SS-r,x*SS+r,y*SS+r],fill=cc,outline=(255,255,255),width=int(1.5*SS))
    im=im.resize((W,H),Image.LANCZOS)
    c0,c1=P['cross']
    if t<c1:
        f=ease((t-c0)/(c1-c0)); old=frame(c0-0.001); return Image.blend(old,im,f)
    return im
if __name__=='__main__':
    if sys.argv[1]=='test':
        for t in map(float,sys.argv[2:]): frame(t).save(f'/home/claude/c2_{t}.png')
        sys.exit()
    a,b=float(sys.argv[1]),float(sys.argv[2]); out=sys.argv[3]
    p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-c:v','libx264','-preset','veryfast','-crf','16','-pix_fmt','yuv420p',out],stdin=subprocess.PIPE)
    for n in range(int(round(a*FPS)),int(round(b*FPS))): p.stdin.write(frame(n/FPS).tobytes())
    p.stdin.close(); p.wait()
