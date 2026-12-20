# per clip: rising whoosh as the logo comes out from behind the car and spins, swish mid-spin, impact + sub + ding on
# landing, light swish as it fades at the end; all on top of that clip's quiet garage room tone.
import numpy as np,json,wave,sys
from cfg import CL
n=sys.argv[1]; car=CL[n]; SR=48000; RISE=0.85; rng=np.random.RandomState(int(n))
room=wave.open(f'../room{n}.wav'); amb=np.frombuffer(room.readframes(room.getnframes()),'<i2').reshape(-1,2).astype(np.float64)/32767
NF=json.load(open('nf.json'))[n]; DUR=NF/30; N=int(DUR*SR); amb=amb[:N]; sfx=np.zeros((N,2))
z=np.load('/home/user/majedphotos-majed-plugins/majed-video/video-ad-editor/sfx/bank.npz'); ix=json.loads(bytes(z['_index']).decode())
B={k:[z[x['n']].astype(np.float64)/32767 for x in v] for k,v in ix.items()}
def add(s,tm,g,pan):
    i=max(0,int(tm*SR)); j=min(N,i+len(s)); sfx[i:j,0]+=s[:j-i]*g*np.sqrt(0.5*(1-pan)); sfx[i:j,1]+=s[:j-i]*g*np.sqrt(0.5*(1+pan))
def whoosh(d):
    m=int(d*SR); tt=np.arange(m)/SR; x=rng.randn(m); y=np.empty(m); zz=0.; a=np.linspace(0.02,0.30,m)
    for i in range(m): zz+=a[i]*(x[i]-zz); y[i]=zz
    y/=np.abs(y).max(); return y*np.sin(np.pi*np.clip(tt/d,0,1))**1.4
def sub(d=0.7):
    m=int(d*SR); tt=np.arange(m)/SR; f=85*np.exp(np.log(38/85)*tt/d); s=np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-tt/0.22); return s/np.abs(s).max()
k=int(n)%7; t0=car['d']; t1=t0+RISE; e0=DUR-0.32; pan=float(np.clip((car['H'][0]/1440-0.5)*0.9,-0.7,0.7))
add(B['air'][k%len(B['air'])],t0,0.30,pan); add(whoosh(RISE+0.1),t0,0.36,pan)
add(B['swish'][(k*3)%len(B['swish'])],t0+0.45,0.40,pan)
add(B['impact'][k%len(B['impact'])],t1-0.01,0.70,pan*0.5); add(B['hit'][k%len(B['hit'])],t1,0.40,pan*0.5)
add(sub(),t1,0.50,0); add(B['ding'][k%len(B['ding'])],t1+0.08,0.30,pan)
add(B['swish'][(k*3+7)%len(B['swish'])],e0+0.02,0.22,-pan)
pk=np.abs(sfx).max(); s=np.tanh(sfx/pk*1.3)/np.tanh(1.3)*0.85
mix=s+amb; mix*=np.clip((DUR-np.arange(N)/SR)/0.3,0,1)[:,None]; mix=np.clip(mix,-0.95,0.95)
o=wave.open(f'audio{n}.wav','wb'); o.setnchannels(2); o.setsampwidth(2); o.setframerate(SR); o.writeframes((mix*32767).astype('<i2').tobytes()); o.close()
print(n,'rise',round(t0,2),'land',round(t1,2),'exit',round(e0,2),'peak dB %.1f'%(20*np.log10(np.abs(mix).max())))
