"""Approved badge move since IMG_7732/7796/7802/7803/7778: rises from behind a tracked edge, then stands still, fixed to the car.
It must not look AI-made: no shine sweep, no halo, no shadow, no sway, no exit. Use:
  X, Y = rigid(Q, k0, "x,y x,y ...")            # edge of the car (roof, hood, tailgate) read in frame k0, 4K pixels; Q = car_track or plate corners
  lg = Lg('logos/lexus.png', X, Y, follow(Q, k0, 1080), 860, 1.5, 2.35, soft=1.5, light=(.95, .94, .94)); lg.draw(frame, k)
light = B, G, R of the place (compare with white or silver paint beside it), soft = blur of the things at that depth (far background 4, near 1.3),
drop/at = start lower / read the edge height beside the centre when the edge slopes. Rise .8 s."""
import sys, os, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import garage_plate as g, logo3d as L3
from scipy.ndimage import gaussian_filter1d as gf
W, H = 2160, 3840
OPEN=dict(side=(.95,.95,.97),bevel=.2)
class Lg:
    """logo that rises from behind a tracked edge and then stands still, fixed to the car. Looks filmed, not pasted: takes the
    light and colour of the place, the lens softness of its depth (soft), real shutter blur while it moves; no shine sweep, no halo, no sway"""
    def __init__(s,png,EX,EY,CX,D,T0,T1,gap=90,prep=OPEN,turn=.27,soft=1.1,yaw=.10,light=(1.,1.,1.),drop=40,at=None):
        t=cv2.imread(png,-1).astype(np.float32)/255; k=1100/t.shape[1]; s.T=L3.prep(cv2.resize(t,None,fx=k,fy=k,interpolation=cv2.INTER_AREA if k<1 else cv2.INTER_CUBIC).clip(0,1),**prep); s.asp=t.shape[0]/t.shape[1]
        s.EX,s.EY,s.D,s.T0,s.T1,s.gap,s.yaw,s.turn,s.soft,s.light=EX,EY,D,T0,T1,gap,yaw,turn,soft,np.float32(light); n=len(CX); s.CX=gf(CX,1.2); m=lambda k:np.interp(np.linspace(s.CX[k]-D*.35,s.CX[k]+D*.35,9),EX[k] if EX.ndim==2 else EX,EY[k]).mean(); s.AY=gf(np.array([m(k) for k in range(n)]),1.2); s.drop=drop
        if at is not None: s.AY=gf(np.array([np.interp(s.CX[k]+at,EX[k],EY[k]) for k in range(n)]),1.2)
    def pose(s,tt):
        q=min(max((tt-s.T0)/(s.T1-s.T0),0),1); e=q**3*(q*(6*q-15)+10); return e,s.yaw-2*np.pi*s.turn*(1-e)
    def draw(s,f,k,fps=30):
        tt=k/fps; D=s.D; h0=D*s.asp
        if tt<s.T0: return
        mov=tt<s.T1+.5/fps; w,h=int(D*1.35),int(h0+s.gap+320+(s.drop-40)*2); cx=s.CX[k]; x0,y0=max(0,int(cx)-w//2),max(0,int(s.AY[k]-h0-s.gap-160)); w,h=min(w,W-x0),min(h,H-y0); L3.F=3800.; I=np.zeros((h,w,3),np.float32); A=np.zeros((h,w),np.float32); n=7 if mov else 1
        for j in range(n):                                             # half-open shutter
            e,yaw=s.pose(tt+(0 if n==1 else (j/(n-1)-.5)*.5/fps)); cy=s.AY[k]+h0/2+s.drop-(h0+s.drop+s.gap)*e; i,a=L3.render(s.T,w,h,cx-x0,cy-y0,D,yaw,.05,depth=.035,gloss=9.); I+=i*a[...,None]; A+=a
        I/=np.maximum(A,1e-4)[...,None]; A/=n
        ex=s.EX[k] if s.EX.ndim==2 else s.EX; occ=np.clip((np.interp(np.arange(x0,x0+w),ex,s.EY[k])[None]-np.arange(y0,y0+h,dtype=np.float32)[:,None])/2.5+.5,0,1)
        P=cv2.GaussianBlur(np.dstack([I*A[...,None],A]),(0,0),s.soft); A=P[...,3]; I=P[...,:3]/np.maximum(A,1e-3)[...,None]
        yy=np.linspace(1.05,.93,h,dtype=np.float32)[:,None,None]; I=I*s.light*yy                 # lit from above like everything around it
        N=np.resize(g.NOISE,(h,g.NOISE.shape[1]))[:,(k*37)%400:]; N=np.resize(N,(h,w)) if N.shape[1]<w else N[:,:w]; I=I+N[...,None]*.9; a=np.clip(A*occ,0,1)[...,None]
        R=f[y0:y0+h,x0:x0+w].astype(np.float32); f[y0:y0+h,x0:x0+w]=np.clip(R*(1-a)+I*a+.5,0,255).astype(np.uint8)
def rigid(Q,k0,pts):
    """carry points with the car's similarity motion"""
    P=np.float64([[float(v) for v in p.split(',')] for p in pts.split()]); X,Y=[],[]
    for q in Q:
        A,_=cv2.estimateAffinePartial2D(np.float64(Q[k0]),np.float64(q),method=cv2.LMEDS); r=cv2.transform(P[None],A)[0]; X.append(r[:,0]); Y.append(r[:,1])
    return gf(np.array(X),1.,0),gf(np.array(Y),1.,0)
def follow(Q,k0,x): c=Q[:,:,0].mean(1); return x+c-c[k0]
