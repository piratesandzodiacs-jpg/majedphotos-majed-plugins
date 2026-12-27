"""BMW reveal on a video: the roundel bursts up from behind the car in the wide primer shot,
holds with a shine, then dives back before the camera moves.

python3 render_bmw.py <clip.mp4> <bmw_logo.png> <work_dir with frames/ masks/> <out.mp4> [--still N ...]
"""
import sys, os, math, subprocess
import numpy as np, cv2
from scipy.ndimage import median_filter, gaussian_filter1d

clip, logo_p, work, out = sys.argv[1:5]
stills = [int(x) for x in sys.argv[sys.argv.index("--still") + 1:]] if "--still" in sys.argv else []
FPS, REF = 60, 260
F0, F1 = 186, 321                       # frames we touch (shot B)
fr = lambda n: os.path.join(work, "frames", f"{n:04d}.png")
mk = lambda n: os.path.join(work, "masks", f"{n:04d}.png")

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease_io(x): x = clamp(x); return x * x * (3 - 2 * x)
def ease_out_back(x, k=2.0): x = clamp(x) - 1; return 1 + (k + 1) * x ** 3 + k * x ** 2

T_RISE, RISE = 3.30, 0.28
T_HIT = T_RISE + RISE * 0.55
T_SHINE, SHINE = 3.85, 0.6
T_OUT, OUT = 4.78, 0.30
D = 440                                   # logo diameter (ref frame px)
CX, CY_END, CY_START = 560, 420, 1250     # logo centre in ref-frame coords

# ---- camera tracking: similarity from REF to every frame (slow zoom) ----
orb = cv2.ORB_create(3000)
ref = cv2.imread(fr(REF), 0); kr, dr = orb.detectAndCompute(ref, None)
bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
M = {}
for n in range(F0, F1 + 1):
    g = cv2.imread(fr(n), 0); k, d = orb.detectAndCompute(g, None)
    mt = sorted(bf.match(dr, d), key=lambda m: m.distance)[:800]
    A, _ = cv2.estimateAffinePartial2D(np.float32([kr[m.queryIdx].pt for m in mt]),
                                       np.float32([k[m.trainIdx].pt for m in mt]), method=cv2.RANSAC)
    M[n] = A
# smooth the track over time
keys = sorted(M); arr = np.array([M[n] for n in keys])
arr = np.stack([np.convolve(np.pad(arr[:, i, j], 4, mode="edge"), np.ones(9) / 9, "valid")
                for i in range(2) for j in range(3)], 1).reshape(-1, 2, 3)
M = {n: arr[i] for i, n in enumerate(keys)}

# ---- car top silhouette per frame, cleaned spatially and over time ----
H, W = ref.shape
from car_edge import car_top
def top_line(n):
    mm = cv2.imread(mk(n), 0)
    m = mm > 20
    t = np.where(m.any(0), m.argmax(0), H).astype(float)
    t = median_filter(t, 61, mode="nearest")
    # under the logo: the exact paper / roof edge against the bright wall
    e = car_top(cv2.imread(fr(n)), mm)
    ok = ~np.isnan(e)
    e2 = median_filter(np.where(ok, e, t), 9, mode="nearest")
    big = median_filter(e2, 61, mode="nearest")
    e2 = np.where(np.abs(e2 - big) > 14, big, e2)
    e2 = gaussian_filter1d(e2, 3.5, mode="nearest")    # no stair-steps on the edge
    t[ok] = e2[ok]
    return t
tops = np.array([top_line(n) for n in range(F0, F1 + 1)])
tops = median_filter(tops, size=(5, 1), mode="nearest")
TOP = {n: tops[i] for i, n in enumerate(range(F0, F1 + 1))}
yy = np.arange(H, dtype=np.float32)[:, None]

# ---- logo + shadow, prepared once ----
logo = cv2.imread(logo_p, cv2.IMREAD_UNCHANGED).astype(np.float32)
logo = cv2.cvtColor(logo, cv2.COLOR_BGRA2RGBA)
LS = logo.shape[0]
lyy, lxx = np.mgrid[0:LS, 0:LS].astype(np.float32)

def logo_rgba(t):
    img = logo.copy()
    p = (t - T_SHINE) / SHINE
    if 0 < p < 1:
        pos = -0.3 * LS + p * 1.6 * LS
        dd = (lxx + lyy * 0.6) - pos
        band = np.exp(-(dd / 70.0) ** 2) * 0.75 + np.exp(-(dd / 200.0) ** 2) * 0.15
        img[..., :3] = np.minimum(255, img[..., :3] + 255 * band[..., None] * (img[..., 3:] / 255))
    return img

def logo_state(t):
    p = (t - T_RISE) / RISE
    if p <= 0: return None
    e = ease_out_back(p)
    q = (t - T_OUT) / OUT
    if q >= 1: return None
    if q > 0:
        k = 1.8; q = clamp(q); e = 1 - ((k + 1) * q ** 3 - k * q ** 2)
    return CY_START + (CY_END - CY_START) * e, 0.75 + 0.25 * clamp(e, 0, 1.06), e

def shake(t):
    k = t - T_HIT
    if k < 0 or k > 0.35: return 0.0, 0.0
    a = 14 * math.exp(-k * 11); return a * math.sin(k * 95), a * 0.7 * math.cos(k * 77)

gy, gx = np.mgrid[0:H, 0:W].astype(np.float32)

def logo_layer(t, A):
    """premultiplied RGB + alpha of logo and its soft shadow, in frame coords"""
    st = logo_state(t)
    if st is None: return None
    cy, s, _ = st
    d = D * s; sc = d / LS
    # ref-frame placement, then camera transform A
    P = np.array([[sc, 0, CX - d / 2], [0, sc, cy - d / 2], [0, 0, 1]])
    T = np.vstack([A, [0, 0, 1]]) @ P
    lg = logo_rgba(t)
    pm = np.dstack([lg[..., :3] * lg[..., 3:] / 255, lg[..., 3]])
    L = cv2.warpAffine(pm, T[:2], (W, H), flags=cv2.INTER_AREA if sc < 1 else cv2.INTER_LINEAR)
    Ts = T.copy(); Ts[0, 2] += 10; Ts[1, 2] += 26
    sh = cv2.warpAffine(lg[..., 3] * 0.55, Ts[:2], (W, H))
    sh = cv2.GaussianBlur(sh, (0, 0), 20)
    return L, sh

def frame(n, t):
    img = cv2.cvtColor(cv2.imread(fr(n)), cv2.COLOR_BGR2RGB).astype(np.float32)
    A = M[n]
    car = cv2.imread(mk(n), 0).astype(np.float32) / 255
    # occluder: everything below the car's top edge, soft 3px edge
    occ = np.clip((yy - TOP[n][None, :]) / 1.6 + 0.5, 0, 1)
    dark = ease_io((t - T_HIT + 0.05) / 0.5) * (1 - ease_io((t - T_OUT - 0.1) / 0.6))
    flash = math.exp(-max(0.0, t - T_HIT) * 7) if t >= T_HIT - 0.02 else 0.0
    keep = np.maximum(car, 0)[..., None]
    bg = img * (1 - 0.55 * dark * (1 - keep)) * (1 - 0.12 * dark)
    c = A @ np.array([CX, CY_END, 1])
    glow = np.exp(-(((gx - c[0]) / 430) ** 2 + ((gy - c[1]) / 330) ** 2)) * (0.16 * dark + 0.5 * flash)
    bg = bg + glow[..., None] * np.array([235, 242, 255], np.float32) * (1 - occ[..., None])
    # logo layer with motion blur during the fast moves
    fast = (T_RISE - 0.01 < t < T_RISE + RISE + 0.06) or (T_OUT - 0.01 < t < T_OUT + OUT + 0.02)
    subs = [(i / 8 - 0.5) * (0.5 / FPS) for i in range(8)] if fast else [0.0]
    Lsum = 0; Ssum = 0; got = False
    for dt in subs:
        r = logo_layer(t + dt, A)
        if r is None: continue
        Lsum = Lsum + r[0]; Ssum = Ssum + r[1]; got = True
    if got:
        Lp = Lsum / len(subs); S_ = Ssum / len(subs) / 255
        vis = 1 - occ
        bg = bg * (1 - S_[..., None] * vis[..., None])
        a = Lp[..., 3:] / 255 * vis[..., None]
        bg = bg * (1 - a) + Lp[..., :3] * vis[..., None]
    dx, dy = shake(t)
    if dx or dy:
        z = 1 + 2.4 * math.hypot(dx, dy) / W     # zoom just enough to hide the edges, back to 1 at rest
        bg = cv2.warpAffine(bg, np.float32([[z, 0, W / 2 * (1 - z) + dx], [0, z, H / 2 * (1 - z) + dy]]), (W, H),
                            borderMode=cv2.BORDER_REFLECT)
    return np.clip(bg, 0, 255).astype(np.uint8)

if stills:
    for n in stills:
        cv2.imwrite(os.path.join(work, f"still_{n}.jpg"), cv2.cvtColor(frame(n, n / FPS), cv2.COLOR_RGB2BGR))
    sys.exit()

cap = cv2.VideoCapture(clip)
ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                       "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                       "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
n = 0
while True:
    ok, f = cap.read()
    if not ok: break
    if F0 <= n <= F1 and (T_RISE - 0.05) * FPS <= n <= (T_OUT + OUT + 0.7) * FPS:
        ff.stdin.write(frame(n, n / FPS).tobytes())
    else:
        ff.stdin.write(cv2.cvtColor(f, cv2.COLOR_BGR2RGB).tobytes())
    n += 1
ff.stdin.close(); ff.wait()
print("frames", n, "T_HIT", T_HIT)
