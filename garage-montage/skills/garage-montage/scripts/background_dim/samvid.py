import sys,time; sys.path.insert(0,sys.argv[1]); import samlib as L, cv2, numpy as np
cap=cv2.VideoCapture('src11.mp4'); NMAX=int(sys.argv[2]) if len(sys.argv)>2 else 9999; DBG=[]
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
init_pos=[[200,700],[300,850],[625,1000],[150,1000],[825,650],[900,950],[450,1075],[520,1250],[25,1000]]
init_neg=[[540,120],[200,250],[900,250],[540,1820],[150,1650],[950,1750],[1040,900],[1000,1300],[300,1350],[600,500]]
LOG=[]; SM=[]; prev=None; prevlow=None; t0=time.time(); i=0
while True:
    ok,f=cap.read()
    if not ok or i>=NMAX: break
    e=L.embed(cv2.cvtColor(f,cv2.COLOR_BGR2RGB))
    if prev is None:
        _,iou,low=L.decode(e,init_pos,init_neg)
    else:
        pos=fps(cv2.erode(prev,K),10); neg=fps(cv2.erode(1-prev,K2),10)+FIXNEG
        _,iou,low=L.decode(e,pos,neg,mask_in=np.clip(prevlow,-10,10))
    lg=L.lowres_to_full(low[0,0]); m=clean(lg>0)
    LOG.append(low[0,0].astype(np.float16)); SM.append(cv2.resize(m,(540,960),interpolation=cv2.INTER_NEAREST))
    if prev is not None:
        a0=prev.mean(); a1=m.mean()
        if abs(a1-a0)/a0>0.03: print('JUMP',i,a0,a1,flush=True)
    if i in (0,1,2,10,30,60): 
        v=f.copy(); cs,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cv2.drawContours(v,cs,-1,(0,0,255),4)
        if prev is not None:
            for p in pos: cv2.circle(v,tuple(p),12,(0,255,0),-1)
            for p in neg: cv2.circle(v,tuple(p),12,(255,0,0),-1)
        DBG.append(cv2.resize(v,(360,640)))
    prev=m; prevlow=low; i+=1
    if i%20==0: print(i,round(time.time()-t0),float(np.ravel(iou)[0]),m.mean(),flush=True)
cv2.imwrite('bg/samdbg.jpg',np.hstack(DBG)) if DBG else None
np.savez_compressed('bg/sam_seq.npz',low=np.array(LOG),m=np.array(SM))
print('done',i)
