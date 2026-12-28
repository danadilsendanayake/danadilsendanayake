"""Draw the manga skies in tools/art. Optional: only needed to change them.

    pip install numpy scipy opencv-python-headless pillow
    python tools/draw_sky.py

The clouds are built as a 3D volume and lit by marching moonlight down through it. The result is
then inked: flat tones, screentone dots where tones meet, and black lines where one puff of cloud
stands in front of another. No image model and no source images.
"""
from pathlib import Path
import numpy as np, cv2
from PIL import Image
from scipy.ndimage import shift, map_coordinates

ART = Path(__file__).resolve().parent / "art"

def noise(shape,sig,rng):
    k=[max(2,int(np.ceil(s/sig))+3) for s in shape]; a=rng.standard_normal(k).astype(np.float32)
    g=np.meshgrid(*[np.arange(s,dtype=np.float32)/sig for s in shape],indexing='ij'); return map_coordinates(a,g,order=1)
def cloud(W,H,D,towers,seed):
    """towers: (x, base y, height, width). Returns density volume [y,x,z]"""
    rng=np.random.default_rng(seed); vol=np.full((H,W,D),-9,np.float32)
    y,x,z=np.ogrid[:H,:W,:D]
    def ball(cx,cy,cz,r):
        a,b=max(0,int(cy-r*1.6)),min(H,int(cy+r*1.6)); c,d=max(0,int(cx-r*1.6)),min(W,int(cx+r*1.6))
        if a>=b or c>=d: return
        s=1-np.sqrt((x[:,c:d]-cx)**2+(y[a:b]-cy)**2+(z-cz)**2)/r
        np.maximum(vol[a:b,c:d],s*r/12,out=vol[a:b,c:d])
    for tx,by,ht,wd in towers:
        for _ in range(int(26+wd*.35)):
            t=rng.random()**1.15; prof=(1-t**2.2)**.6*(.75+.35*np.sin(t*9+tx))
            cx=tx+rng.normal()*wd*.36*prof+ht*.1*t; cy=by-t*ht; r=wd*(.20*(1-t*.45))*rng.uniform(.6,1.15); cz=D*.5+rng.normal()*D*.13
            ball(cx,cy,cz,r)
            for _ in range(9):
                v=rng.normal(size=3); v/=np.linalg.norm(v); v[1]=-abs(v[1])*.9 if rng.random()<.75 else v[1]
                q=r*rng.uniform(.28,.55); ball(cx+v[0]*r*.86,cy+v[1]*r*.86,cz+v[2]*r*.8,q)
    n=noise(vol.shape,14,rng)*.5+noise(vol.shape,6,rng)*.32
    return np.clip((vol+n*.55)*1.5,0,1)
def light(d,dx,dz,k):
    """march light down through the volume from above"""
    S=np.zeros_like(d); cur=np.zeros(d.shape[1:],np.float32)
    for j in range(1,d.shape[0]):
        cur=shift(cur+d[j-1],(dx,dz),order=1,mode='constant')*.985; S[j]=cur
    return np.exp(-S*k)
def layers(W,H,horizon,moon,towers,seed,far):
    """light, coverage and depth for the far and near clouds"""
    w,h=W//2,H//2; keep={}
    for tag,tw,o in(('far',far,5),('near',towers,0)):
        d=cloud(w,h,110,[(a*w,horizon*h+b*h,c*h,e*w) for a,b,c,e in tw],seed+o); sd=np.sign(moon[0]-np.mean([t[0] for t in tw]))
        L=.78*light(d,-sd*.75,-.25,.10)+.22*light(d,0,0,.025)
        T=np.ones((h,w),np.float32); C=np.zeros_like(T); Z=np.zeros_like(T)
        for z in range(d.shape[2]):
            a=1-np.exp(-d[:,:,z]*.35); C+=T*a*L[:,:,z]; Z+=T*a*z; T*=1-a
        A=1-T; keep[tag+'L']=C/np.maximum(A,.02); keep[tag+'A']=A; keep[tag+'Z']=Z/np.maximum(A,.02)
    return keep
C={k:np.array([int(v[i:i+2],16) for i in(5,3,1)],np.uint8) for k,v in dict(ink='#140f1a',deep='#2f1d3d',plum='#4c2f5c',mauve='#8a5f86',rose='#d9a8a4',paper='#f7ecdf').items()}
def draw(z,name,W,H,horizon,moon,mr,seed,S=1.3,pitch=8,quiet=()):
    w,h=int(W*S),int(H*S); rng=np.random.default_rng(seed)
    up=lambda a:cv2.resize(a.astype(np.float32),(w,h),interpolation=cv2.INTER_CUBIC)
    y,x=np.mgrid[0:h,0:w].astype(np.float32); hy=horizon*h; mx,my,r=moon[0]*w,moon[1]*h,mr*S
    u,v=(x+y)*2**-.5,(x-y)*2**-.5; scr=(np.cos(2*np.pi*u/pitch)+np.cos(2*np.pi*v/pitch))/4   # -.5 .. .5
    def bands(val,stops,amp):
        q=val+scr*amp; out=np.zeros((h,w,3),np.uint8); out[:]=C[stops[0]]
        for t,c in stops[1:]: out[q>t]=C[c]
        return out
    img=bands(np.clip(y/hy,0,1),['ink',(.30,'deep'),(.62,'plum'),(.92,'mauve')],.42)
    dm=np.hypot(x-mx,y-my); halo=(dm<r*1.75)&(y<hy); img[halo&(scr*.9+(1.75-dm/r)/.75>.62)]=C['plum']
    for _ in range(int(W*H/11000)):
        a,b=int(rng.integers(w)),int(rng.random()**1.3*hy*.62); q=rng.choice([1.6,2.4,4.5],p=[.6,.3,.1])
        if any(x0*w<a<x1*w and y0*h<b<y1*h for x0,y0,x1,y1 in quiet): continue   # no stars behind words
        if np.hypot(a-mx,b-my)>r*1.3: cv2.circle(img,(a,b),int(round(q)),C['paper'].tolist(),-1,cv2.LINE_AA)
    n=cv2.GaussianBlur(rng.standard_normal((h,w)).astype(np.float32),(0,0),r*.17); n/=n.std()
    m=dm<r; img[m]=C['paper']; img[m&(n+scr*1.1>1.05)]=C['rose']; img[np.abs(dm-r)<1.8*S]=C['ink']
    for tag,st in(('far',['plum',(.34,'mauve'),(.80,'rose')]),('near',['deep',(.17,'plum'),(.36,'mauve'),(.56,'rose'),(.72,'paper')])):
        A=up(z[tag+'A']); L=up(cv2.GaussianBlur(z[tag+'L'],(0,0),1.6)); Z=up(cv2.GaussianBlur(z[tag+'Z'],(0,0),.9))
        lo,hi=np.percentile(L[A>.8],[3,98]); t=np.clip((L-lo)/(hi-lo),0,1)**.8; mask=A>.5
        t=t*(1-.55*np.clip((y/hy-.70)/.30,0,1))
        col=bands(t,st,.15); img[mask]=col[mask]
        # ink: where one puff stands in front of another, and round the silhouette
        g=np.hypot(cv2.Sobel(Z,cv2.CV_32F,1,0,ksize=5),cv2.Sobel(Z,cv2.CV_32F,0,1,ksize=5))/48; inn=cv2.erode(mask.astype(np.uint8),np.ones((9,9)))>0
        loc=g>cv2.GaussianBlur(g,(0,0),7)*1.35; k=(g>(1.9 if tag=='near' else 2.8))&loc&inn&(y<hy*.96)
        k=cv2.morphologyEx(k.astype(np.uint8),cv2.MORPH_OPEN,np.ones((2,2))); num,lab,stt,_=cv2.connectedComponentsWithStats(k,connectivity=8); big=(np.hypot(stt[:,2],stt[:,3])>62*S/1.5); big[0]=False
        img[big[lab]]=C['ink']
        cs,_=cv2.findContours(mask.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(img,[c for c in cs if len(c)>120],-1,C['ink'].tolist(),int((3 if tag=='near' else 2)*S),cv2.LINE_AA)
    s=y>=hy; dep=np.clip((y-hy)/max(h-hy,1),0,1); sea=bands(1-dep,['ink',(.45,'deep'),(.86,'plum')],.5); img[s]=sea[s]
    for _ in range(int(W*.42)):   # swell and moonlight, cut as flat ink-brush strokes
        d=rng.random()**.8; yy=hy+4+d*(h-hy); moonlit=rng.random()<.42; xx=mx+rng.normal()*r*(.3+.8*d) if moonlit else rng.integers(w); l=(10+60*d)*rng.uniform(.5,1.6)*S; th=(1+3.4*d)*rng.uniform(.6,1.2)*S
        cv2.fillPoly(img,[np.array([(xx-l,yy),(xx,yy-th/2),(xx+l,yy),(xx,yy+th/2)],np.float32).round().astype(np.int32)],C['paper' if moonlit else rng.choice(['mauve','plum','ink'])].tolist(),cv2.LINE_AA)
    img[(np.abs(y-hy)<1.3*S)&(horizon<1)]=C['ink']; Image.fromarray(img[...,::-1]).quantize(40,dither=0).save(ART/(name+'.png'),optimize=True)
if __name__ == "__main__":
    draw(layers(1240,820,.80,(.30,.27),[(.70,.03,.70,.40),(.98,.03,.42,.30),(.36,.03,.22,.26)],3,[(.12,.02,.22,.3),(.5,.02,.3,.3)]),"moonrise",1240,820,.80,(.30,.27),88,2)
    draw(layers(1900,430,.86,(.80,.26),[(.95,.03,.78,.12),(.845,.03,.27,.08),(.74,.03,.22,.08),(.63,.03,.15,.07),(.54,.03,.09,.06)],31,[(.90,.02,.44,.12),(.79,.02,.29,.10),(.68,.02,.22,.10),(.58,.02,.14,.08)]),"moonset",1900,430,.86,(.80,.26),52,7,pitch=6.5,quiet=[(0,.1,.40,.48),(0,.44,.83,.62),(0,.6,.44,.84)])
    wide=Image.open(ART/"moonset.png"); w,h=wide.size
    wide.crop((w-round(h*480/202),0,w,h)).save(ART/"moonset-close.png",optimize=True)   # phones
