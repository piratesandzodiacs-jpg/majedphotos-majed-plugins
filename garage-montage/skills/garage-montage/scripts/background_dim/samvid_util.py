import numpy as np, cv2
FIXNEG=[[540,60],[150,150],[930,150],[540,1880],[120,1860],[960,1860]]
def clean(m):
    m=m.astype(np.uint8); n,lab,st,_=cv2.connectedComponentsWithStats(m,8)
    if n<=1: return m
    k=1+int(np.argmax(st[1:,4])); m=(lab==k).astype(np.uint8)
    cs,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); o=np.zeros_like(m); cv2.drawContours(o,cs,-1,1,-1); return o
def fps(mask,k,step=12):
    ys,xs=np.nonzero(mask[::step,::step]); P=np.stack([xs*step,ys*step],1)
    if len(P)==0: return []
    sel=[P[len(P)//2]]; d=np.linalg.norm(P-sel[0],axis=1)
    for _ in range(k-1):
        i=int(np.argmax(d)); sel.append(P[i]); d=np.minimum(d,np.linalg.norm(P-P[i],axis=1))
    return [list(map(int,p)) for p in sel]
K=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(81,81)); K2=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(121,121))
