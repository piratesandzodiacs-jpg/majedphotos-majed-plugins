# one clip: the car's logo starts hidden behind the car, rises out with a full 3D 360° spin, lands floating above it,
# stays locked to the car, fades just before the end.   usage: render.py 7303 [prev f1,f2,..]
import cv2,numpy as np,subprocess,sys,pickle
from scipy.ndimage import gaussian_filter1d as g1
from cfg import CL,EDGE
n=sys.argv[1]; car=dict(CL[n]); PREV=[int(x) for x in sys.argv[3].split(',')] if len(sys.argv)>3 else None
FPS=30; W,H=1440,2560; RISE=0.85; Z0=3.2; D=0.07
def load(p):
    L=cv2.imread(p,cv2.IMREAD_UNCHANGED).astype(np.float32)/255; a=L[...,3:4]; lv=[np.concatenate([L[...,:3]*a,a],2)]
    while lv[-1].shape[1]>30:
        h,w=lv[-1].shape[:2]; lv.append(cv2.resize(lv[-1],(round(w/1.4142),round(h/1.4142)),interpolation=cv2.INTER_AREA))
    return lv
LG={car['lg']:load(car['lg']+'.png')}
P=pickle.load(open(f'prep{n}.pkl','rb')); NF=P['N']
ks=sorted(P['M']); M=np.array([P['M'][k] for k in ks])
S=g1(np.sqrt(np.abs(np.linalg.det(M[:,:2,:2]))),6,mode='nearest')
pt=lambda p: g1(np.einsum('nij,j->ni',M,[p[0],p[1],1.])[:,:2],1.5,axis=0,mode='nearest')
E_,H_=pt(car['E']),pt(car['H'])
def anchor(fi):
    fi=min(max(fi,0),NF-1); i0=int(fi); i1=min(NF-1,i0+1); u=fi-i0; L=lambda X: X[i0]*(1-u)+X[i1]*u
    return L(E_),L(H_),L(S)
def eo(x): x=min(max(x,0),1); return 1-(1-x)**3
def times(): t0=car['d']; return t0,t0+RISE,car.get('x0',NF/FPS-0.32),car.get('x1',NF/FPS-0.05)
def proj(th,ph,z,hr):
    x=np.array([-.5,.5,.5,-.5]); y=np.array([-hr/2,-hr/2,hr/2,hr/2]); z=np.full(4,z)
    y2=y*np.cos(ph)-z*np.sin(ph); z2=y*np.sin(ph)+z*np.cos(ph)
    x3=x*np.cos(th)+z2*np.sin(th); z3=-x*np.sin(th)+z2*np.cos(th)
    Zc=Z0+z3; return np.stack([x3*Z0/Zc,y2*Z0/Zc],1), z3.mean()
def state(t):
    t0,t1,e0,e1=times()
    if t<t0 or t>e1: return None
    E,Hh,s=anchor(t*FPS); u=min(1,(t-t0)/RISE); e=eo(u)
    lv=LG[car['lg']][0]; hr=lv.shape[0]/lv.shape[1]
    w=car['w']*s*(0.62+0.38*e); v=(t-t1)/0.45
    if 0<=v<1: w*=1+0.07*np.sin(np.pi*v)*(1-v)**1.5
    p=E+(Hh-E)*e; th=2*np.pi*(1-u)**2.0; ph=np.radians(12)*(1-u)**2; op=1.0
    if t>e0: x=(t-e0)/(e1-e0); op=1-x*x; w*=1-0.2*x
    occ=1-np.clip((u-0.62)/0.25,0,1)
    return p[0],p[1],w,th,ph,u,w*hr,op,occ
def render_logo(lg,x,y,w,th,ph,t,t1,box):
    lvls=LG[lg]; L=lvls[0]
    for l in lvls:
        if l.shape[1]>=1.3*w: L=l
    Hh,Ww=L.shape[:2]; hr=Hh/Ww; x0,y0,x1,y1=box; zf,zb=-D/2,D/2
    _,zfc=proj(th,ph,zf,hr); _,zbc=proj(th,ph,zb,hr)
    near,far=(zf,zb) if zfc<zbc else (zb,zf); back=near==zb
    acc=np.zeros((y1-y0,x1-x0,4),np.float32)
    def put(tex,z,flip):
        c,_=proj(th,ph,z,hr); dst=(c*w+[x,y]-[x0,y0]).astype(np.float32)
        src=np.float32([[Ww,0],[0,0],[0,Hh],[Ww,Hh]]) if flip else np.float32([[0,0],[Ww,0],[Ww,Hh],[0,Hh]])
        return cv2.warpPerspective(tex,cv2.getPerspectiveTransform(src,dst),(x1-x0,y1-y0),flags=cv2.INTER_LINEAR,borderValue=(0,0,0,0))
    def over(src): acc[:]=src+acc*(1-src[...,3:4])
    nn=int(np.clip((D*w*abs(np.sin(th))+1)*1.5,2,16)); el=0.45+0.55*abs(np.sin(th)); ec=np.float32(EDGE[lg]); a=L[...,3:4]
    for k in range(nn):
        z=far+(near-far)*k/nn; over(put(np.concatenate([a*ec*el*(0.55+0.45*k/nn),a],2),z,back))
    face=L.copy(); ang=np.degrees(np.arccos(min(1,abs(np.cos(th)*np.cos(ph)))))
    face[...,:3]=face[...,:3]*(0.78+0.22*np.cos(np.radians(ang)))+0.45*np.exp(-((ang-28)/10)**2)*a
    if t1+0.05<=t<=t1+0.65:
        pos=-0.3+1.9*(t-t1-0.05)/0.6
        uu=np.arange(Ww,dtype=np.float32)[None,:]/Ww; vv=np.arange(Hh,dtype=np.float32)[:,None]/Hh
        face[...,:3]+=(np.exp(-((uu+0.6*vv-pos)/0.09)**2)*0.6)[...,None]*a
    over(put(face,near,back)); return acc
def draw(f,i):
    img=f.astype(np.float32)/255; t=i/FPS; st=state(t)
    if st is None: return f
    t0,t1,_,_=times(); x,y,w,th,ph,u,hh,op,occ=st
    gs=max(4,w*0.10); m=int(max(60,3.3*gs+10)+w*0.15)
    x0,y0=int(max(0,x-w*0.6-m)),int(max(0,y-hh*0.7-m)); x1,y1=int(min(W,x+w*0.6+m)),int(min(H,y+hh*0.7+m))
    if x1<=x0+2 or y1<=y0+2: return f
    K=7 if u<1 else 1; acc=np.zeros((y1-y0,x1-x0,4),np.float32); kk=0
    for k in range(K):
        tt=t+(k/(K-1)-0.5)*0.5/FPS if K>1 else t; s2=state(tt)
        if s2 is None: continue
        acc+=render_logo(car['lg'],*s2[:5],tt,t1,(x0,y0,x1,y1)); kk+=1
    acc/=max(kk,1)
    if occ>0:
        A=P['M'].get(i,np.eye(3))@np.linalg.inv(P['M'][P['f0']])
        mk=cv2.warpAffine(P['mask'],A[:2],(W,H),flags=cv2.INTER_LINEAR)[y0:y1,x0:x1].astype(np.float32)/255
        acc*=(1-mk*occ)[...,None]
    roi=img[y0:y1,x0:x1]; pulse=0.55*np.exp(-((t-t1)/0.15)**2) if t>t1-0.3 else 0
    glow=cv2.GaussianBlur(acc[...,3],(0,0),gs)*(0.16+pulse)*op
    roi[:]=np.clip(roi+glow[...,None],0,1.2); roi[:]=roi*(1-acc[...,3:4]*op)+acc[...,:3]*op
    return (np.clip(img,0,1)*255+0.5).astype(np.uint8)
c=cv2.VideoCapture(f'../c{n}c.mp4')
if PREV:
    cells=[]
    for i in PREV:
        c.set(1,i); ok,f=c.read(); im=draw(f,i); cv2.putText(im,f'{i/FPS:.2f}s',(20,100),0,3,(0,0,255),6); cells.append(cv2.resize(im,(270,480),interpolation=cv2.INTER_AREA))
    cv2.imwrite(f'prev{n}.jpg',np.hstack(cells)); sys.exit()
enc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r','30','-i','-',
  '-vf','scale=out_color_matrix=bt709:out_range=full:flags=accurate_rnd+full_chroma_int','-c:v','libx264','-crf','14','-preset','medium',
  '-pix_fmt','yuvj420p','-color_range','pc','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',f'logo{n}.mp4'],stdin=subprocess.PIPE)
i=0
while True:
    ok,f=c.read()
    if not ok: break
    enc.stdin.write(draw(f,i).tobytes()); i+=1
enc.stdin.close(); enc.wait(); print('done',n,i)
