import cv2,numpy as np,json
N=134
g0=cv2.cvtColor(cv2.imread('bmw/fr_000.png'),cv2.COLOR_BGR2GRAY)
orb=cv2.ORB_create(3000)
mask=np.zeros_like(g0); mask[1560:1900,200:]=255; mask[0:900,:]=255
k0,d0=orb.detectAndCompute(g0,mask)
bf=cv2.BFMatcher(cv2.NORM_HAMMING,crossCheck=True)
res=[]
for n in range(N):
    g=cv2.cvtColor(cv2.imread(f'bmw/fr_{n:03d}.png'),cv2.COLOR_BGR2GRAY)
    k,d=orb.detectAndCompute(g,mask)
    m=bf.match(d0,d)
    p0=np.float32([k0[x.queryIdx].pt for x in m]); p1=np.float32([k[x.trainIdx].pt for x in m])
    A,inl=cv2.estimateAffinePartial2D(p0,p1,method=cv2.RANSAC,ransacReprojThreshold=2.0)
    s=np.sqrt(A[0,0]**2+A[1,0]**2); res.append([A[0,2],A[1,2],s,int(inl.sum())])
r=np.array(res); t=np.arange(N); np.save("bmw/raw.npy",r)
out={}
for i,name in enumerate(['tx','ty','s']):
    from scipy.ndimage import gaussian_filter1d
    from scipy.signal import medfilt; sm=gaussian_filter1d(medfilt(r[:,i],7),2.0,mode='nearest'); out[name]=sm.tolist()
    print(name,'max frame-step raw',np.abs(np.diff(r[:,i])).max().round(3),'smoothed',np.abs(np.diff(sm)).max().round(3))
print('inliers min',r[:,3].min())
json.dump(out,open('bmw/trk.json','w'))
