"""Cover the Jeep's plate (partly behind the spare tyre, sliding off the left of the frame).
Top/bottom edges: fitted from the yellow every frame. Left end: fitted while in frame, then carried
by the tracked motion. Right end (hidden behind the tyre): from the plate's divider proportions.
The tyre's edge is measured from the yellow each frame and the tyre is put back over the cover.
python3 jeep_cover.py src.mov T.json crops_dir cover.png out.mp4 quads.json"""
import sys, json, subprocess, numpy as np, cv2
from scipy.ndimage import gaussian_filter1d
src, tj, cdir, cov_p, out, qout = sys.argv[1:7]
W, H, CY = 2160, 3840, 1950
T = {int(k): np.array(v) for k, v in json.load(open(tj)).items()}
N = len(T)
R_PLATE, MV = 3.53, 0.05
MU = ((1 + 2 * MV) * 4.73 / R_PLATE - 1) / 2
# frame 0 plate: left end x=100, divider 1 at x~231 = 0.484 of the length -> right end ~371
X_L0, X_R0 = 100.0, 100.0 + 131.0 / 0.484

def line(p, q):
    p, q = np.array(p, float), np.array(q, float); return p, q - p
def at_x(l, x):  # y on line l at x
    p, d = l; return p[1] + (x - p[0]) * d[1] / d[0]
def tf(n, x, y):
    A = T[n]; return A @ np.array([x, y, 1.0])

tops, bots, lefts = [], [], []
for n in range(N):
    try:
        d = json.load(open(f"{cdir}/c_{n + 1:03d}.json"))
        q = np.array(d['quad']) + [0, CY]; cut = d['left_cut']
        tops.append((q[0], q[1])); bots.append((q[3], q[2])); lefts.append(None if cut else (q[0], q[3]))
    except Exception:
        tops.append(None); bots.append(None); lefts.append(None)
# fill gaps by neighbours
for arr in (tops, bots):
    for n in range(N):
        if arr[n] is None:
            k = min((m for m in range(N) if arr[m] is not None), key=lambda m: abs(m - n)); arr[n] = arr[k]
# per-frame left-end x (at plate mid-height) from fit vs tracked; offset carried after it leaves frame
track_L = np.array([tf(n, X_L0, 2190)[0] for n in range(N)])
fitL = np.array([np.nan if lefts[n] is None or min(lefts[n][0][0], lefts[n][1][0]) < 4 else
                 (lefts[n][0][0] + lefts[n][1][0]) / 2 for n in range(N)])
off = fitL - track_L
good = ~np.isnan(off)
last = np.nonzero(good)[0]
offs = np.interp(np.arange(N), np.nonzero(good)[0], gaussian_filter1d(off[good], 2.0, mode='nearest'))
print('left end fitted in', good.sum(), 'frames; last', last.max(), 'offset there', round(offs[last.max()], 1))

Q = {}
corners = []
for n in range(N):
    tl = line(*tops[n]); bl = line(*bots[n])
    xl = track_L[n] + offs[n]
    # right end from tracked geometry (scale follows the camera), same offset
    xr = tf(n, X_R0, 2190)[0] + offs[n]
    corners.append([xl, at_x(tl, xl), xr, at_x(tl, xr), xr, at_x(bl, xr), xl, at_x(bl, xl)])
C = gaussian_filter1d(np.array(corners), 1.5, axis=0, mode='nearest')
unit = np.float32([[0, 0], [1, 0], [1, 1], [0, 1]])
ex = np.float32([[[-MU, -MV], [1 + MU, -MV], [1 + MU, 1 + MV], [-MU, 1 + MV]]])
for n in range(N):
    q = np.float32(C[n]).reshape(4, 2)
    Hm = cv2.getPerspectiveTransform(unit, q)
    Q[n] = cv2.perspectiveTransform(ex, Hm)[0]
json.dump({n: Q[n].tolist() for n in Q}, open(qout, 'w'))

cover = cv2.imread(cov_p, cv2.IMREAD_UNCHANGED)
if cover.shape[2] == 3: cover = np.dstack([cover, np.full(cover.shape[:2], 255, np.uint8)])
cw = 900; cover = cv2.resize(cover, (cw, int(round(cw * cover.shape[0] / cover.shape[1]))), interpolation=cv2.INTER_AREA)
ch = cover.shape[0]
cov = cover.astype(np.float32); cov[..., :3] *= cov[..., 3:] / 255

def ymask(bgr):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    return (hsv[..., 0] >= 12) & (hsv[..., 0] <= 34) & (hsv[..., 1] > 110) & (hsv[..., 2] > 70)

# tyre edge per frame: rightmost plate yellow per row -> line x = a + b*y
X0, X1, Y0, Y1 = 0, 800, 1950, 2450
rd = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
frames_ab = []
ab = []
raw = []
for n in range(N):
    b = rd.stdout.read(W * H * 3)
    f = np.frombuffer(b, np.uint8).reshape(H, W, 3)
    roi = f[Y0:Y1, X0:X1]
    m = ymask(roi)
    tl = line(*tops[n]); bl = line(*bots[n])
    ys, xs = [], []
    for yy in range(Y0, Y1):
        r = m[yy - Y0]
        if not r.any(): continue
        x = np.nonzero(r)[0].max() + X0
        yt, yb = at_x(tl, x), at_x(bl, x)
        if yt + 0.15 * (yb - yt) < yy < yb - 0.15 * (yb - yt):
            ys.append(yy); xs.append(x + 0.5)
    ys, xs = np.array(ys, float), np.array(xs, float)
    for _ in range(3):
        bb, aa = np.polyfit(ys, xs, 1); res = xs - (aa + bb * ys); k = np.abs(res) < max(1.5, 2.5 * np.median(np.abs(res)))
        ys, xs = ys[k], xs[k]
    ab.append((aa, bb))
ab = gaussian_filter1d(np.array(ab), 1.0, axis=0, mode='nearest')

rd = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
wr = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', '30', '-i', '-',
                       '-c:v', 'libx264', '-preset', 'medium', '-crf', '14', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
gy, gx = np.mgrid[Y0:Y1, X0:X1].astype(np.float32)
for n in range(N):
    f = np.frombuffer(rd.stdout.read(W * H * 3), np.uint8).reshape(H, W, 3).copy()
    q = Q[n] - [X0, Y0]
    Hm = cv2.getPerspectiveTransform(np.float32([[0, 0], [cw, 0], [cw, ch], [0, ch]]), np.float32(q))
    L = cv2.warpPerspective(cov, Hm, (X1 - X0, Y1 - Y0), flags=cv2.INTER_LINEAR)
    L = cv2.GaussianBlur(L, (0, 0), 0.8)
    a = L[..., 3:] / 255
    aa, bb = ab[n]
    edge = aa + bb * np.arange(Y0, Y1, dtype=np.float32)
    # the tread is notched: plate yellow peeks through the gaps, so push the edge out to the
    # rightmost yellow of each row (dilated a little) wherever the plate is
    ym = cv2.dilate(ymask(f[Y0:Y1, X0:X1]).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    near = (gx > edge[:, None] - 12) & (gx < edge[:, None] + 40)
    rr = np.where((ym & near).any(1), np.where(ym & near, gx, 0).max(1) + 1.5, 0)
    from scipy.ndimage import maximum_filter1d
    from scipy.ndimage import gaussian_filter1d as g1
    ext = maximum_filter1d(rr, 21)
    edge = np.maximum(edge, np.maximum(g1(ext, 4.0) + 2, rr))      # smooth curve, never inside the yellow
    tyre = np.clip((gx - edge[:, None]) / 1.5 + 0.5, 0, 1)[..., None]   # 1 = tyre in front
    a = a * (1 - tyre)
    roi = f[Y0:Y1, X0:X1].astype(np.float32)
    roi = roi * (1 - a) + L[..., :3] * (1 - tyre)
    f[Y0:Y1, X0:X1] = np.clip(roi, 0, 255).astype(np.uint8)
    wr.stdin.write(f.tobytes())
wr.stdin.close(); wr.wait()
print('done', out, 'MU', round(MU, 3))
