"""Cut the Mercedes star out of a fake checkerboard background with exact geometric edges.

The light star facets are as bright as the checker squares, so colour keying alone eats them.
Instead: a rough colour mask -> fit the real shapes (ring = two circles, star = 6-vertex polygon)
-> draw an anti-aliased alpha from the fitted shapes -> fill edge colours from inside (no checker bleed).

python3 cut_logo.py logo_src.jpg benz_logo.png [preview_dir]
"""
import sys, os, math
import numpy as np, cv2
from scipy.optimize import minimize

src, out = sys.argv[1:3]
prev = sys.argv[3] if len(sys.argv) > 3 else None
img = cv2.cvtColor(cv2.imread(src), cv2.COLOR_BGR2RGB).astype(np.float32)
H, W = img.shape[:2]
L = img.mean(2); sat = img.max(2) - img.min(2)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

# ---- 1. checker grid: square size + phase from the background corners ----
def fit(sig):
    best = (-1, 0, 0)
    for s in np.arange(15.5, 18.0, 0.01):
        for o in np.arange(0, 2 * s, 0.25):
            pat = np.where(((np.arange(len(sig)) - o) // s) % 2 == 0, 1, -1)
            sc = (pat * (sig - sig.mean())).sum()
            if sc > best[0]: best = (sc, s, o)
    return best[1:]
sx, ox = fit(L[0:14].mean(0)); sy, oy = fit(L[:, 0:14].mean(1))
par = ((np.floor((xx - ox) / sx) + np.floor((yy - oy) / sy)) % 2).astype(int)
edge = np.zeros((H, W), bool); edge[:30] = edge[-30:] = True; edge[:, :30] = edge[:, -30:] = True
tones = [np.median(L[edge & (par == p)]) for p in (0, 1)]
exp = np.where(par == 0, tones[0], tones[1])
fx = ((xx - ox) / sx) % 1; fy = ((yy - oy) / sy) % 1
nearb = (np.minimum(fx, 1 - fx) * sx < 1.8) | (np.minimum(fy, 1 - fy) * sy < 1.8)
bg = (sat < 10) & ((np.abs(L - exp) < 7) | (nearb & (L > min(tones) - 5)))
rough = ~bg
rough = cv2.morphologyEx(rough.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
print(f"grid {sx:.2f}x{sy:.2f} phase {ox:.1f},{oy:.1f} tones {tones}")

# ---- 2. ring: outer and inner circles from boundary points along rays ----
n, lab, st, _ = cv2.connectedComponentsWithStats(rough.astype(np.uint8), 8)
big = 1 + np.argmax(st[1:, 4]); comp = lab == big
ys, xs = np.nonzero(comp)
c0 = np.array([xs.mean(), ys.mean()])
r_out0 = (xs.max() - xs.min() + ys.max() - ys.min()) / 4

def ray(theta, r0, r1, step=0.25):
    rs = np.arange(r0, r1, step)
    px = c0[0] + rs * np.cos(theta); py = c0[1] + rs * np.sin(theta)
    ok = (px >= 0) & (px < W - 1) & (py >= 0) & (py < H - 1)
    v = np.zeros(len(rs), bool)
    v[ok] = comp[np.round(py[ok]).astype(int), np.round(px[ok]).astype(int)]
    return rs, v, px, py

outer, inner = [], []
for th in np.linspace(0, 2 * np.pi, 720, endpoint=False):
    rs, v, px, py = ray(th, r_out0 * 0.6, r_out0 * 1.15)
    on = np.nonzero(v)[0]
    if len(on) == 0: continue
    k = on[-1]; outer.append((px[k], py[k]))
    k2 = on[0]; inner.append((th, px[k2], py[k2]))

def circle_fit(p):
    p = np.asarray(p, float); A = np.c_[2 * p, np.ones(len(p))]
    b = (p ** 2).sum(1); cx, cy, c = np.linalg.lstsq(A, b, rcond=None)[0]
    return np.array([cx, cy]), math.sqrt(c + cx * cx + cy * cy)

def robust_circle(p, it=4, tol=1.5):
    p = np.asarray(p, float)
    for _ in range(it):
        c, r = circle_fit(p)
        d = np.abs(np.hypot(*(p - c).T) - r)
        p = p[d < max(tol, 2.5 * np.median(d))]
    return circle_fit(p)

C, R_out = robust_circle(outer)
# inner edge: rays that run into a star arm give outliers, the robust fit drops them
inner = np.array(inner)
C_in, R_in = robust_circle(inner[:, 1:])
print(f"ring centre {C.round(2)} R_out {R_out:.2f} | inner centre {C_in.round(2)} R_in {R_in:.2f}")

# ---- 3. star: 6-vertex polygon fitted to the rough mask inside the ring ----
inside = (np.hypot(xx - C_in[0], yy - C_in[1]) < R_in - 3)
target = (comp & inside).astype(np.float32)

def star_pts(p, ss=1.0):
    cx, cy, rot, rt, rc = p
    pts = []
    for k in range(3):
        a = rot + k * 2 * np.pi / 3
        pts.append((cx + rt * np.cos(a), cy + rt * np.sin(a)))
        b = a + np.pi / 3
        pts.append((cx + rc * np.cos(b), cy + rc * np.sin(b)))
    return np.array(pts) * ss

# The light facets look like the checker squares, so the rough mask has holes there.
# Each arm is mirror-symmetric, so fit only on the dark facet of each arm (crisp against the
# background): wedges right of the top arm and under the two lower arms (y-down angles).
ang = np.degrees(np.arctan2(yy - C_in[1], xx - C_in[0]))
dark_side = ((ang > -90) & (ang < -30)) | ((ang > 30) & (ang < 150))
region = inside & dark_side

def iou_loss(q):
    rot, rt, rc = q
    m = np.zeros((H, W), np.uint8)
    pts = star_pts((C_in[0], C_in[1], rot, rt, rc))
    cv2.fillPoly(m, [np.round(pts * 8).astype(np.int32)], 1, cv2.LINE_8, shift=3)
    m = (m > 0) & region
    t = (target > 0) & region
    inter = (m & t).sum(); uni = (m | t).sum()
    return 1 - inter / max(uni, 1)

best = None
for rt in (R_in, R_in + 10, R_in + 20):
    for rc in (0.14, 0.2, 0.26):
        r = minimize(iou_loss, np.array([-np.pi / 2, rt, R_in * rc]), method="Nelder-Mead",
                     options=dict(xatol=0.02, fatol=1e-6, maxiter=2000))
        if best is None or r.fun < best.fun: best = r
P = np.array([C_in[0], C_in[1], *best.x])
print(f"star centre ({P[0]:.2f},{P[1]:.2f}) rot {math.degrees(P[2]):.2f} tip r {P[3]:.2f} "
      f"concave r {P[4]:.2f} | IoU {1 - best.fun:.4f}")

# ---- 4. alpha from the fitted shapes, 2x output, 4x supersampled ----
S, SS = 2, 4
K = S * SS
Hb, Wb = H * K, W * K
a = np.zeros((Hb, Wb), np.uint8)
cv2.circle(a, tuple(np.round(C * K * 16).astype(int)), int(round(R_out * K * 16)), 255, -1, cv2.LINE_8, shift=4)
cv2.circle(a, tuple(np.round(C_in * K * 16).astype(int)), int(round(R_in * K * 16)), 0, -1, cv2.LINE_8, shift=4)
st_ = np.zeros_like(a)
cv2.fillPoly(st_, [np.round(star_pts(P) * K * 8).astype(np.int32)], 255, cv2.LINE_8, shift=3)
disc = np.zeros_like(a)   # the star lives inside the ring: its tips end in the ring, never past it
cv2.circle(disc, tuple(np.round(C_in * K * 16).astype(int)), int(round((R_in + 6) * K * 16)), 255, -1, cv2.LINE_8, shift=4)
a = np.maximum(a, np.minimum(st_, disc))
alpha = cv2.resize(a, (W * S, H * S), interpolation=cv2.INTER_AREA)

# ---- 5. colours: 2x Lanczos, edge band refilled from inside (no checker bleed) ----
rgb = cv2.resize(img, (W * S, H * S), interpolation=cv2.INTER_LANCZOS4)
solid = (alpha > 250).astype(np.uint8)
core = cv2.erode(solid, np.ones((7, 7), np.uint8))
band = ((alpha > 0) & (core == 0)).astype(np.uint8)
rgb8 = np.clip(rgb, 0, 255).astype(np.uint8)
fill = cv2.inpaint(cv2.cvtColor(rgb8, cv2.COLOR_RGB2BGR), band, 4, cv2.INPAINT_TELEA)
rgb8 = np.where(band[..., None] > 0, cv2.cvtColor(fill, cv2.COLOR_BGR2RGB), rgb8)

ys, xs = np.nonzero(alpha)
x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
rgba = np.dstack([rgb8, alpha])[y0:y1, x0:x1]
cv2.imwrite(out, cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA))
print("saved", out, rgba.shape)

if prev:
    os.makedirs(prev, exist_ok=True)
    for name, col in (("dark", (18, 18, 22)), ("wall", (225, 228, 232)), ("blue", (40, 90, 160))):
        bgc = np.full(rgba.shape[:2] + (3,), col, np.float32)
        al = rgba[..., 3:4] / 255.0
        comp_ = rgba[..., :3] * al + bgc * (1 - al)
        cv2.imwrite(os.path.join(prev, f"logo_{name}.jpg"), cv2.cvtColor(comp_.astype(np.uint8), cv2.COLOR_RGB2BGR))
    # fit overlay on the source for checking
    ov = cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_RGB2BGR)
    cv2.circle(ov, tuple(np.round(C).astype(int)), int(round(R_out)), (255, 0, 255), 1, cv2.LINE_AA)
    cv2.circle(ov, tuple(np.round(C_in).astype(int)), int(round(R_in)), (255, 0, 255), 1, cv2.LINE_AA)
    cv2.polylines(ov, [np.round(star_pts(P)).astype(np.int32)], True, (255, 0, 255), 1, cv2.LINE_AA)
    cv2.imwrite(os.path.join(prev, "fit_overlay.png"), ov)
