"""Track the Jeep's rear-left corner (plate + bumper + tail light) from frame 0 with LK, chained affine.
python3 jeep_track.py src.mov out.json"""
import sys, json, subprocess, numpy as np, cv2
W, H = 2160, 3840
p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', sys.argv[1], '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], stdout=subprocess.PIPE)
X0, X1, Y0, Y1 = 0, 700, 1750, 2600
def roi_mask():
    m = np.zeros((H, W), np.uint8); m[Y0:Y1, X0:X1] = 255; return m
prev = None; T = np.eye(3); out = {}
pts = None
n = 0
while True:
    b = p.stdout.read(W * H)
    if len(b) < W * H: break
    g = np.frombuffer(b, np.uint8).reshape(H, W)
    if prev is None:
        out[0] = T[:2].tolist()
    else:
        nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev, g, pts, None, winSize=(31, 31), maxLevel=4)
        back, st2, _ = cv2.calcOpticalFlowPyrLK(g, prev, nxt, None, winSize=(31, 31), maxLevel=4)
        ok = (st.ravel() == 1) & (st2.ravel() == 1) & (np.linalg.norm((back - pts).reshape(-1, 2), axis=1) < 0.7)
        A, inl = cv2.estimateAffine2D(pts[ok], nxt[ok], method=cv2.RANSAC, ransacReprojThreshold=1.0)
        T = np.vstack([A, [0, 0, 1]]) @ T
        out[n] = T[:2].tolist()
    # (re)detect on the current frame, inside the tracked region
    m = roi_mask()
    pts = cv2.goodFeaturesToTrack(g, 600, 0.01, 8, mask=m, blockSize=7)
    prev = g; n += 1
json.dump(out, open(sys.argv[2], 'w'))
print('frames', n)
