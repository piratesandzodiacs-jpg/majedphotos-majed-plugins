"""Year-recap photo wall of the garage (after the owner's reference). python3 wall.py sheet OUT t.. | part A B OUT"""
import os,sys,pickle,subprocess,functools,cv2,numpy as np
G=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,G)
import garage_year as Y; from garage_end import End; cv2.setNumThreads(2)
W,H=2160,3840; B=.39216; C=3*B; T,CH=pickle.load(open(os.environ.get('TILES','tiles.pkl'),'rb')); NAMES=list(CH)
TEX=len(NAMES)*C; TRED=TEX+3*B; TRING=TRED+1*B; TLOGO=TRING+1.6*B; DUR=TLOGO+8*B; N=int(round(DUR*60)); CY=1860
eo=lambda x:1-(1-min(1,max(0,x)))**3; ss=lambda x:(lambda u:u*u*(3-2*u))(min(1,max(0,x)))
def back(x): x=min(1,max(0,x))-1; return 1+x*x*(2.7*x+1.7)
rng=np.random.default_rng(7); L=[]
for m,name in enumerate(NAMES):
    ids=CH[name]; n=len(ids); tm=m*C
    for k,i in enumerate(rng.permutation(ids)):
        a=k*2.39996+m*1.3+rng.uniform(-.25,.25); r=np.sqrt((k+.6)/n)
        x=np.cos(a)*(300+r*720); y=np.sin(a)*(430+r*1180)
        if abs(x)<520 and abs(y)<330: y=(330+rng.uniform(40,200))*(1 if y>=0 else -1)
        d0=rng.uniform(1.02,1.55) if m else rng.uniform(1.3,1.75)
        t0=tm-.14+(k/n)*.55 if m else -1.+k/n*.5
        big=rng.uniform(380,600)*(1.18 if k%7==0 else 1.)
        L.append(dict(i=int(i),m=m,x=float(x),y=float(y),d0=float(d0),t0=float(t0),w=float(big),v=float(rng.uniform(.13,.26)),off=int(rng.integers(0,60))))
# the reference opens already full: a deeper second layer behind the first chapter
_more=[int(i) for c in NAMES[1:] for i in CH[c][-3:]][:26]
for k,i in enumerate(_more):
    an=k*2.39996+.4; r=np.sqrt((k+.6)/len(_more)); x=np.cos(an)*(260+r*640); y=np.sin(an)*(360+r*1000)
    if abs(x)<500 and abs(y)<320: y=360 if y>=0 else -360
    L.insert(0,dict(i=i,m=0,x=float(x),y=float(y),d0=float(rng.uniform(1.6,2.0)),t0=-1.0,w=float(rng.uniform(420,600)),v=float(rng.uniform(.2,.3)),off=int(rng.integers(0,60))))
@functools.lru_cache(maxsize=420)
def dec(i,k): return cv2.imdecode(np.frombuffer(T[i]['f'][k],np.uint8),1)
@functools.lru_cache(maxsize=250)
def mask(w,h):
    r=max(6,int(min(w,h)*.085)); m=np.zeros((h,w),np.uint8); cv2.rectangle(m,(r,0),(w-r-1,h-1),255,-1); cv2.rectangle(m,(0,r),(w-1,h-r-1),255,-1)
    for c in ((r,r),(w-r-1,r),(r,h-r-1),(w-r-1,h-r-1)): cv2.circle(m,c,r,255,-1,cv2.LINE_AA)
    return m
def depth(q,t):
    a=max(0,t-q['t0']); d=q['d0']-q['v']*a
    if t>TEX: u=t-TEX; d-=1.5*u*u+.25*u
    return d
def tile(o,q,t):
    a=t-q['t0']
    if a<0: return
    d=depth(q,t)
    if d<.27: return
    info=T[q['i']]; n=len(info['f']); k=int((max(0,a)*30+q['off']))%(2*n-2 or 1); k=k if k<n else 2*n-2-k
    pop=.55+.45*back(a/.26); al=min(1,a/.09)*min(1,max(0,(d-.27)/.16))
    s=pop/d; wpx=q['w']*(1 if info['w']>=info['h'] else .72)*s; hpx=wpx*info['h']/info['w']
    cx=W/2+q['x']/d; cy=CY+q['y']/d
    if cx+wpx/2<0 or cx-wpx/2>W or cy+hpx/2<0 or cy-hpx/2>H or wpx<8: return
    blur=max(0,(.74-d))*46
    im=dec(q['i'],k); iw,ih=info['w'],info['h']
    if blur>1.5: f=max(2,int(blur/2.2)); im=cv2.resize(cv2.GaussianBlur(cv2.resize(im,(iw//f,ih//f),interpolation=cv2.INTER_AREA),(0,0),1.4),(iw,ih),interpolation=cv2.INTER_LINEAR)
    sc=wpx/iw
    if sc<.75: im=cv2.resize(im,None,fx=sc*1.15,fy=sc*1.15,interpolation=cv2.INTER_AREA); iw,ih=im.shape[1],im.shape[0]; sc=wpx/iw
    x0=cx-wpx/2; y0=cy-hpx/2; pad=int(36*min(1.6,s))+8; X0,Y0=max(0,int(x0)-pad),max(0,int(y0)-pad); X1,Y1=min(W,int(x0+wpx)+pad),min(H,int(y0+hpx)+pad)
    if X1-X0<2 or Y1-Y0<2: return
    M=np.float32([[sc,0,x0-X0],[0,sc,y0-Y0]]); size=(X1-X0,Y1-Y0)
    mm=cv2.warpAffine(mask(iw,ih),M,size,flags=cv2.INTER_LINEAR).astype(np.float32)/255
    sm=cv2.resize(mm,(max(1,size[0]//6),max(1,size[1]//6)),interpolation=cv2.INTER_AREA); sm=cv2.GaussianBlur(sm,(0,0),max(.8,2.4*s))
    sm=cv2.resize(sm,size,interpolation=cv2.INTER_LINEAR); sm=np.roll(sm,(int(14*s),int(6*s)),(0,1))
    roi=o[Y0:Y1,X0:X1]
    roi[:]=cv2.multiply(roi,cv2.merge([1-.55*al*sm]*3),dtype=cv2.CV_8U)
    wim=cv2.warpAffine(im,M,size,flags=cv2.INTER_CUBIC if sc>1 else cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    al_=mm*al; roi[:]=cv2.blendLinear(wim,roi,al_,1-al_)
def background():
    yy,xx=np.mgrid[0:H//4,0:W//4].astype(np.float32)*4
    r=np.hypot((xx-W/2)/1500,(yy-CY)/2100); g=np.clip(1-r,0,1)[...,None]
    bg=np.float32([4,3,30])+(np.float32([10,8,92])-np.float32([4,3,30]))*g**.9
    bg=np.clip(bg,0,255).astype(np.uint8)
    for k,(yb,c) in enumerate(((760,.80),(860,.66))):   # the two soft lips along the bottom
        m=np.zeros(bg.shape[:2],np.uint8); cv2.ellipse(m,(W//8,yb),(W//8+40,90),0,0,180,255,-1); cv2.rectangle(m,(0,0),(W//4,yb),255,-1)
        edge=cv2.GaussianBlur(m,(0,0),7).astype(np.float32)/255; lift=np.clip(cv2.GaussianBlur(m,(0,0),22).astype(np.float32)/255-edge*0,0,1)
        below=(1-edge)*np.clip(1-(yy-yb)/400,0,1)
        bg=np.clip(bg*(1-.42*below[...,None]),0,255).astype(np.uint8)
    return cv2.resize(bg,(W,H),interpolation=cv2.INTER_CUBIC)
BG=background()
def glyphs(text,cap,col,glow=0.,slant=0.):
    """a sprite with alpha: the text in the garage lettering, soft glow and shadow"""
    Ls=Y.word(text,cap,slant=slant); a=np.concatenate(sum(Ls,[])); lo=a.min(0)-90; hi=a.max(0)+90; w,h=(hi-lo).astype(int)
    m=np.zeros((h,w),np.uint8); cv2.fillPoly(m,[np.round((p-lo)*16).astype(np.int32) for l in Ls for p in l],255,cv2.LINE_AA,4); m=m.astype(np.float32)/255
    g=cv2.GaussianBlur(m,(0,0),22)*glow; sh=cv2.GaussianBlur(np.roll(m,(10,6),(0,1)),(0,0),11)*.6
    alpha=np.clip(m+(1-m)*np.maximum(g,sh),0,1)
    rgb=np.ones((h,w,3),np.float32)*np.float32(col)*m[...,None]; rest=(1-m)[...,None]
    rgb+=rest*np.where((g>sh)[...,None],np.float32([190,190,255]),np.float32([0,0,0]))
    return rgb,alpha
def put(o,sp,cx,cy,al=1.,clip=None):
    rgb,a=sp; h,w=a.shape; x0=int(round(cx-w/2)); y0=int(round(cy-h/2)); X0,Y0,X1,Y1=max(0,x0),max(0,y0),min(W,x0+w),min(H,y0+h)
    if clip: Y0=max(Y0,clip[0]); Y1=min(Y1,clip[1])
    if X1<=X0 or Y1<=Y0 or al<=0: return
    A=(a[Y0-y0:Y1-y0,X0-x0:X1-x0]*al)[...,None]; r=o[Y0:Y1,X0:X1]; r[:]=np.clip(r*(1-A)+rgb[Y0-y0:Y1-y0,X0-x0:X1-x0]*A+.5,0,255).astype(np.uint8)
WHITE=(255,255,255); YEL=(10,204,255)
D={c:glyphs(c,300,WHITE,1.0) for c in '267'}; D0=glyphs('0',300,WHITE,1.0); MON=[glyphs(n,132,YEL,0.,.176) for n in NAMES]
ADV={c:(Y.outline(c)[1])*300/Y.CAP*.985 for c in '0267'}
def year(o,t,al=1.):
    p=ss((t-C*.9)/(C*10.4)); seen=ss((t-C*.55)/C); gone=ss((t-(TEX-C*.55))/(C*.5))
    w=[ADV[c] for c in '2026']; x=W/2-sum(w)/2
    for k,c in enumerate('202'): put(o,D0 if c=='0' else D[c],x+w[k]/2,CY-60,al); x+=w[k]
    cx=x+w[3]/2; step=270
    put(o,D['6'],cx,CY-60-step*p,al*(1-gone)); put(o,D['7'],cx,CY-60+step*(1-p),al*seen*(.35+.65*min(1,p*2.2+gone)))
def month(o,t,al=1.):
    m=min(len(NAMES)-1,max(0,int(t/C))); u=(t-m*C)/.16; y=CY+190; clip=(y-95,y+95)
    if m and u<1:
        e=eo(u); put(o,MON[m-1],W/2,y-190*e,al*(1-e),clip); put(o,MON[m],W/2,y+190*(1-e),al*e,clip)
    else: put(o,MON[m],W/2,y,al,clip)
HANDLE_TEXT=os.environ.get('GARAGE_HANDLE','')   # the account name on screen, never written in this public repo
HANDLE=glyphs(HANDLE_TEXT,54,WHITE) if HANDLE_TEXT else None
SLOG=(glyphs('SAME GARAGE.',170,WHITE,0.,.176),glyphs('NEW YEAR. 2027',170,YEL,0.,.176))
E=End(badge_y=1560,badge_w=940,land=.55,lock=.54); RED=np.uint8((8,6,200))
def wall(t):
    o=BG.copy()
    live=[q for q in L if t>=q['t0'] and depth(q,t)>.27]
    live.sort(key=lambda q:(depth(q,t)<.72, q['t0'] if depth(q,t)>=.72 else -depth(q,t)))
    # tiles that are still far go under the year; the ones right at the lens pass over it
    for q in live:
        if depth(q,t)>=.72: tile(o,q,t)
    fade=1-ss((t-(TEX+1.9*B))/(B))
    for q in live:
        if depth(q,t)<.72: tile(o,q,t)
    yy0,yy1=CY-420,CY+330; sh=o[yy0:yy1,420:W-420]; k=np.outer(np.hanning(yy1-yy0),np.minimum(1,np.hanning(W-840)*1.7)).astype(np.float32)*.55*min(1,max(0,(t+1)))
    sh[:]=cv2.multiply(sh,cv2.merge([1-k]*3),dtype=cv2.CV_8U)
    year(o,t,fade); month(o,t,(1-ss((t-(TEX-.1))/.3)))
    return o
def frame(n):
    t=n/60+1e-4
    if t<TRED:
        o=wall(t)
    else: o=None
    if t>=TRED-.12:
        r=eo((t-(TRED-.12))/.45)*3000
        red=np.full((H,W,3),RED,np.uint8)
        if o is None: o=red
        else:
            m=np.zeros((H//4,W//4),np.uint8); cv2.circle(m,(W//8,(CY-60)//4),int(r/4),255,-1,cv2.LINE_AA); m=cv2.resize(m,(W,H),interpolation=cv2.INTER_LINEAR).astype(np.float32)/255
            o=cv2.blendLinear(red,o,m,1-m)
    if t>=TRING:
        u=t-TRING; c=(W//2,1560); R=560
        sweep=360*ss(u/(1.1*B))
        if t<TLOGO: cv2.ellipse(o,c,(R,R),-90,0,sweep,(255,255,255),14,cv2.LINE_AA)
        f=ss((t-(TRING+1.0*B))/(.6*B))
        if f>0:
            rr=int(R*(.3+.7*back(min(1,f)))); cv2.circle(o,c,rr,(14,12,12),-1,cv2.LINE_AA); cv2.circle(o,c,rr,(255,255,255),14,cv2.LINE_AA)
    if t>=TLOGO:
        o=E.draw(o,t-TLOGO)
        a=ss((t-TLOGO-1.25)/.35)
        put(o,SLOG[0],W/2,2420+40*(1-a),a); put(o,SLOG[1],W/2,2640+40*(1-ss((t-TLOGO-1.4)/.35)),ss((t-TLOGO-1.4)/.35))
    if HANDLE is not None: put(o,HANDLE,W/2 if t>=TRED else 520,2990 if t>=TRED else 2420,.95 if t>=TRED else .8*ss(t/.4)*(1-ss((t-TEX)/.3)))
    return o
if __name__=='__main__':
    if sys.argv[1]=='sheet':
        R=[]
        for s in map(float,sys.argv[3:]): f=cv2.resize(frame(int(s*60)),(360,640),interpolation=cv2.INTER_AREA); cv2.putText(f,f'{s}',(4,22),0,.7,(0,255,0),2); R.append(f)
        while len(R)%5: R.append(R[0]*0)
        cv2.imwrite(sys.argv[2],np.vstack([np.hstack(R[i:i+5]) for i in range(0,len(R),5)]))
    else:
        a,b=int(sys.argv[2]),int(sys.argv[3]); p=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r','60','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p','-c:v','libx265','-preset','superfast','-crf','10','-tag:v','hvc1','-x265-params','log-level=error:open-gop=0:keyint=60:rc-lookahead=10:pools=2:frame-threads=1:aq-mode=3:vbv-maxrate=68000:vbv-bufsize=75000:colorprim=bt709:transfer=bt709:colormatrix=bt709','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv',sys.argv[4]],stdin=subprocess.PIPE)
        for k in range(a,b): p.stdin.write(frame(k).tobytes())
        p.stdin.close(); print('part',a,b,'rc',p.wait(),flush=True)
