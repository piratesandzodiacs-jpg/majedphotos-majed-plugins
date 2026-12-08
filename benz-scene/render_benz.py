"""Mercedes reveal on clip IMG_7002 (plate already covered): the star bursts up from behind the
car's roof, lands with a shake and a flash, a shine sweeps across it, it holds, then dives back.

python3 render_benz.py <covered.mp4> <benz_logo.png> <masks_dir> <out.mp4> [--set NAME=value ...] [--still N ...]
masks_dir holds m_###.png: car cut-out for rows 500..2300 of every 2160x3840 frame.
"""
import sys, os, math, subprocess
import numpy as np, cv2
from scipy.ndimage import median_filter, gaussian_filter1d

clip, logo_p, mdir, out = sys.argv[1:5]
stills = [int(x) for x in sys.argv[sys.argv.index("--still") + 1:]] if "--still" in sys.argv else []
# --set NAME=value (repeatable, before --still) overrides the timing/placement constants below
SETS = dict(a.split("=", 1) for a in (sys.argv[i + 1] for i, v in enumerate(sys.argv) if v == "--set"))
W, H, FPS = 2160, 3840, 30
Y0, Y1 = 0, 2300                 # rows we touch (wall + roof); the floor below is left as shot
MY0 = 500                        # first row of the masks
REF = 40

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease_io(x): x = clamp(x); return x * x * (3 - 2 * x)
def ease_out_back(x, k=2.0): x = clamp(x) - 1; return 1 + (k + 1) * x ** 3 + k * x ** 2

T_RISE, RISE = 0.90, 0.32
T_SHINE, SHINE = 1.55, 0.70
T_OUT, OUT = 4.30, 0.32
D = 800                                   # ring diameter (ref frame px)
CX, CY_END, CY_START = 1180, 640, 1640    # logo centre in ref-frame coords
for _k, _v in SETS.items():
    globals()[_k] = type(globals()[_k])(float(_v))
T_HIT = T_RISE + RISE * 0.55
F_LO = int((T_RISE - 0.1) * FPS)
F_HI = int((T_OUT + OUT + 0.8) * FPS)

def read_frames(path, gray_half=False):
    vf = ["-vf", "scale=1080:1920", "-pix_fmt", "gray"] if gray_half else ["-pix_fmt", "rgb24"]
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo"] + vf + ["-"], stdout=subprocess.PIPE)
    shp = (1920, 1080) if gray_half else (H, W, 3)
    size = int(np.prod(shp))
    while True:
        b = p.stdout.read(size)
        if len(b) < size:
            break
        yield np.frombuffer(b, np.uint8).reshape(shp)

# ---- camera: similarity from REF to every frame, from the wall only (top of the frame) ----
grays = list(read_frames(clip, True))
N = len(grays)
orb = cv2.ORB_create(3000)
wall = np.zeros((1920, 1080), np.uint8); wall[0:520] = 255
kr, dr = orb.detectAndCompute(grays[REF], wall)
bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
S2 = np.diag([2.0, 2.0, 1.0])
M = {}
for n in range(N):
    k, d = orb.detectAndCompute(grays[n], wall)
    mt = sorted(bf.match(dr, d), key=lambda m: m.distance)[:800]
    A, _ = cv2.estimateAffinePartial2D(np.float32([kr[m.queryIdx].pt for m in mt]),
                                       np.float32([k[m.trainIdx].pt for m in mt]), method=cv2.RANSAC)
    M[n] = (S2 @ np.vstack([A, [0, 0, 1]]) @ np.linalg.inv(S2))[:2]
keys = sorted(M); arr = np.array([M[n] for n in keys])
arr = np.stack([np.convolve(np.pad(arr[:, i, j], 4, mode="edge"), np.ones(9) / 9, "valid")
                for i in range(2) for j in range(3)], 1).reshape(-1, 2, 3)
M = {n: arr[i] for i, n in enumerate(keys)}
del grays

# ---- car: soft cut-out + its top edge (everything under the edge hides the logo, windows included) ----
def load_mask(n):
    m = cv2.imread(os.path.join(mdir, f"m_{n:03d}.png"), 0)
    full = np.zeros((Y1 - Y0, W), np.uint8)
    full[MY0 - Y0:MY0 - Y0 + m.shape[0]] = m[:Y1 - MY0]
    return full

def top_line(m):
    c = m > 128
    t = np.where(c.any(0), c.argmax(0), Y1 - Y0).astype(float)
    t = median_filter(t, 15, mode="nearest")
    big = median_filter(t, 91, mode="nearest")
    t = np.where(np.abs(t - big) > 25, big, t)
    return gaussian_filter1d(t, 2.0, mode="nearest")

rng = range(max(0, F_LO - 3), min(N, F_HI + 4))
tops = np.array([top_line(load_mask(n)) for n in rng])
tops = median_filter(tops, size=(5, 1), mode="nearest")
TOP = {n: tops[i] for i, n in enumerate(rng)}
yy = np.arange(Y1 - Y0, dtype=np.float32)[:, None]
ramp = np.clip((1900 - yy) / 600, 0, 1)        # wall darkening fades out towards the floor

# ---- logo ----
logo = cv2.cvtColor(cv2.imread(logo_p, cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA).astype(np.float32)
LH, LW = logo.shape[:2]
lyy, lxx = np.mgrid[0:LH, 0:LW].astype(np.float32)

def logo_rgba(t):
    img = logo.copy()
    p = (t - T_SHINE) / SHINE
    if 0 < p < 1:
        pos = -0.3 * LW + p * 1.6 * LW
        dd = (lxx + lyy * 0.6) - pos
        band = np.exp(-(dd / 90.0) ** 2) * 0.8 + np.exp(-(dd / 260.0) ** 2) * 0.18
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
    return CY_START + (CY_END - CY_START) * e, 0.75 + 0.25 * clamp(e, 0, 1.06)

def shake(t):
    k = t - T_HIT
    if k < 0 or k > 0.4: return 0.0, 0.0
    a = 26 * math.exp(-k * 10); return a * math.sin(k * 95), a * 0.7 * math.cos(k * 77)

RH = Y1 - Y0
gy, gx = np.mgrid[Y0:Y1, 0:W].astype(np.float32)

def logo_layer(t, A):
    st = logo_state(t)
    if st is None: return None
    cy, s = st
    d = D * s; sc = d / LW
    P = np.array([[sc, 0, CX - d / 2], [0, sc, cy - LH * sc / 2 - Y0], [0, 0, 1]])   # D = logo width; centred on (CX, cy)
    T = np.vstack([A, [0, 0, 1]]) @ P
    lg = logo_rgba(t)
    pm = np.dstack([lg[..., :3] * lg[..., 3:] / 255, lg[..., 3]])
    L = cv2.warpAffine(pm, T[:2], (W, RH), flags=cv2.INTER_AREA if sc < 1 else cv2.INTER_LINEAR)
    Ts = T.copy(); Ts[0, 2] += 22; Ts[1, 2] += 56
    sh = cv2.GaussianBlur(cv2.warpAffine(lg[..., 3] * 0.6, Ts[:2], (W, RH)), (0, 0), 40)
    return L, sh

def frame(n, img_full):
    t = n / FPS
    img = img_full[Y0:Y1].astype(np.float32)
    A = M[n]
    car = load_mask(n).astype(np.float32) / 255
    occ = np.clip((yy - TOP[n][None, :]) / 1.6 + 0.5, 0, 1)
    dark = ease_io((t - T_HIT + 0.05) / 0.5) * (1 - ease_io((t - T_OUT - 0.1) / 0.6))
    flash = math.exp(-max(0.0, t - T_HIT) * 7) if t >= T_HIT - 0.02 else 0.0
    keep = np.maximum(car, occ)[..., None]
    bg = img * (1 - 0.6 * dark * (1 - keep) * ramp[..., None]) * (1 - 0.12 * dark * ramp[..., None])
    c = A @ np.array([CX, CY_END, 1])
    glow = np.exp(-(((gx - c[0]) / 760) ** 2 + ((gy - c[1]) / 600) ** 2)) * (0.14 * dark + 0.5 * flash)
    bg = bg + glow[..., None] * np.array([235, 242, 255], np.float32) * (1 - occ[..., None])
    fast = (T_RISE - 0.01 < t < T_RISE + RISE + 0.06) or (T_OUT - 0.01 < t < T_OUT + OUT + 0.02)
    subs = [(i / 10 - 0.5) * (0.5 / FPS) for i in range(10)] if fast else [0.0]
    Lsum = 0; Ssum = 0; got = False
    for dt in subs:
        r = logo_layer(t + dt, A)
        if r is None: continue
        Lsum = Lsum + r[0]; Ssum = Ssum + r[1]; got = True
    if got:
        Lp = Lsum / len(subs); S_ = Ssum / len(subs) / 255
        vis = (1 - occ)[..., None]
        bg = bg * (1 - S_[..., None] * vis)
        a = Lp[..., 3:] / 255 * vis
        bg = bg * (1 - a) + Lp[..., :3] * vis
    outf = img_full.astype(np.float32)
    outf[Y0:Y1] = bg
    dx, dy = shake(t)
    if dx or dy:
        z = 1 + 2.4 * math.hypot(dx, dy) / W
        outf = cv2.warpAffine(outf, np.float32([[z, 0, W / 2 * (1 - z) + dx], [0, z, H / 2 * (1 - z) + dy]]), (W, H),
                              borderMode=cv2.BORDER_REFLECT)
    return np.clip(outf, 0, 255).astype(np.uint8)

ff = None
if not stills:
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                           "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
for n, f in enumerate(read_frames(clip)):
    if stills:
        if n in stills:
            cv2.imwrite(os.path.join(os.path.dirname(out), f"still_{n}.jpg"), cv2.cvtColor(frame(n, f), cv2.COLOR_RGB2BGR),
                        [cv2.IMWRITE_JPEG_QUALITY, 88])
        if n >= max(stills):
            break
        continue
    ff.stdin.write((frame(n, f) if F_LO <= n <= F_HI else f).tobytes())
if ff:
    ff.stdin.close(); ff.wait()
print("frames", n + 1, "T_HIT", round(T_HIT, 3))
