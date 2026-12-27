"""Car mask for the whole take: SAM logits per frame -> flow-aligned temporal average (+-2 frames) -> largest part, holes filled.
Saved at 540x960; the render snaps it to the real edges at full size (guided filter) for an exact, even border."""
import sys; sys.path.insert(0,sys.argv[1]); import samlib as L, cv2, numpy as np
from samvid_util import clean
z=np.load('bg/sam_seq.npz'); low=z['low'].astype(np.float32); n=len(low)
cap=cv2.VideoCapture('src11.mp4'); G=[]; F0=None
for i in range(n):
    ok,f=cap.read(); G.append(cv2.cvtColor(cv2.resize(f,(540,960),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY))
    if i==0: F0=f
# frame 0 again, carried back from frame 1 (the first guess missed the top of the wrap)
m1=clean(L.lowres_to_full(low[1])>0)
K=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(81,81)); K2=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(121,121))
from samvid_util import fps, FIXNEG
e=L.embed(cv2.cvtColor(F0,cv2.COLOR_BGR2RGB))
_,_,lw=L.decode(e,fps(cv2.erode(m1,K),10),fps(cv2.erode(1-m1,K2),10)+FIXNEG,mask_in=np.clip(low[1][None,None],-10,10))
low[0]=lw[0,0]
Lh=np.stack([np.clip(cv2.resize(L.lowres_to_full(l),(540,960),interpolation=cv2.INTER_AREA),-10,10) for l in low])
dis=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
gx,gy=np.meshgrid(np.arange(540,dtype=np.float32),np.arange(960,dtype=np.float32))
W={-2:1,-1:2,0:3,1:2,2:1}; B=[]; A=[]
for t in range(n):
    acc=np.zeros((960,540),np.float32); ws=0
    for d,w in W.items():
        u=t+d
        if not 0<=u<n: continue
        if d==0: acc+=w*Lh[t]
        else:
            fl=dis.calc(G[t],G[u],None)
            acc+=w*cv2.remap(Lh[u],gx+fl[...,0],gy+fl[...,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
        ws+=w
    b=clean(acc/ws>0); B.append(b); A.append(b.mean())
A=np.array(A); j=np.abs(np.diff(A))/A[:-1]
print('area min/max',A.min(),A.max(),'max jump',j.max(),'at',int(j.argmax()),'jumps>1%',np.flatnonzero(j>0.01).tolist())
np.savez_compressed('bg/carmask.npz',m=np.packbits(np.array(B,np.uint8),axis=-1))
