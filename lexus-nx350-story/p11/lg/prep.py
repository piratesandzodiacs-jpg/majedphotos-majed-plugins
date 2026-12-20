# track the car through the clip (KLT similarity on the body) and cut its silhouette at the start frame (rembg)
import cv2,numpy as np,sys,pickle
from cfg import CL
from rembg import remove,new_session
n=sys.argv[1]; car=CL[n]; v=f'../c{n}c.mp4'; S=new_session('isnet-general-use')
c=cv2.VideoCapture(v); G=[]; f0i=int(round(car['d']*30)); key=None
while True:
    ok,f=c.read()
    if not ok: break
    if len(G)==f0i: key=f.copy()
    G.append(cv2.cvtColor(f,cv2.COLOR_BGR2GRAY))
N=len(G); Ex,Ey=car['E']; H,W=G[0].shape
x0,y0,x1,y1=max(0,Ex-480),max(0,Ey-520),min(W,Ex+480),min(H,Ey+420)
roi=np.float32([[x0,y0],[x1,y0],[x1,y1],[x0,y1]])
def run(rng):
    M=np.eye(3); Ms={rng[0]:M.copy()}; pts=None; prev=rng[0]
    for i in rng[1:]:
        if pts is None or len(pts)<60 or abs(i-rng[0])%8==0:
            cur=cv2.perspectiveTransform(roi[None],M)[0].astype(np.int32); mk=np.zeros_like(G[prev]); cv2.fillPoly(mk,[cur],255)
            pts=cv2.goodFeaturesToTrack(G[prev],600,0.01,8,mask=mk)
        p1,st,_=cv2.calcOpticalFlowPyrLK(G[prev],G[i],pts,None,winSize=(25,25),maxLevel=4)
        pb,st2,_=cv2.calcOpticalFlowPyrLK(G[i],G[prev],p1,None,winSize=(25,25),maxLevel=4)
        ok_=(st[:,0]==1)&(st2[:,0]==1)&(np.linalg.norm(pb-pts,axis=2)[:,0]<1.0)
        A,inl=cv2.estimateAffinePartial2D(pts[ok_],p1[ok_],method=cv2.RANSAC,ransacReprojThreshold=2.0)
        M=np.vstack([A,[0,0,1]])@M; Ms[i]=M.copy(); pts=p1[ok_][inl[:,0]==1].reshape(-1,1,2); prev=i
    return Ms
Ms=run(list(range(f0i,N))); Ms.update(run(list(range(f0i,-1,-1))))
sm=cv2.resize(key,(W//2,H//2)); m=remove(cv2.cvtColor(sm,cv2.COLOR_BGR2RGB),session=S,only_mask=True)
m=cv2.resize(np.asarray(m),(W,H)); mb=(m>110).astype(np.uint8)
nl,lab,st,cs=cv2.connectedComponentsWithStats(mb); k=lab[Ey,Ex]
if k==0: k=1+int(np.argmin([np.hypot(cx-Ex,cy-Ey) for cx,cy in cs[1:]]))
car_m=(lab==k).astype(np.uint8)*255
pickle.dump(dict(f0=f0i,N=N,M=Ms,mask=cv2.GaussianBlur(car_m,(0,0),1.5)),open(f'prep{n}.pkl','wb'))
vis=key.copy(); vis[car_m>0]=(vis[car_m>0]*0.5+np.array([0,0,255])*0.5).astype(np.uint8)
for p,col in ((car['E'],(0,255,0)),(car['H'],(255,0,0))): cv2.circle(vis,p,18,col,-1)
cv2.imwrite(f'mask{n}.jpg',cv2.resize(vis,(360,640)))
print(n,'frames',N,'maskfrac',round(car_m.mean()/255,3),flush=True)
