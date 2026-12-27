import cv2, numpy as np, json, sys, os, subprocess
sys.path.insert(0, 'stk')
FPS, N = 30, 242
OUT = sys.argv[1] if len(sys.argv) > 1 else 'lx/out_v.mp4'
PREV = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else None
trk = json.load(open('lx/trk.json'))
L = cv2.imread('lx/lexus_logo.png', cv2.IMREAD_UNCHANGED).astype(np.float32) / 255.0
LH, LW = L.shape[:2]

T0, TA, T1 = 0.30, 0.80, 1.30   # rise from behind the car, apex, land in front
P_START, P_APEX, P_END = (424.0, 770.0), (474.0, 360.0), (544.0, 1683.0)
S_START, S_APEX, S_END = 0.35, 0.62, 1.0
W_FINAL = 430.0              # logo width on frame at scale 1
SIL = np.float32([[0,583],[100,571],[254,568],[354,578],[434,598],[484,618],[524,653],[574,703],[624,753],[659,783],[684,793],[804,833],[894,883],[974,953],[1024,993],[1080,1043]])
def clip_y(x): return np.interp(x, SIL[:, 0], SIL[:, 1])   # Lexus roof/A-pillar/hood outline (ref coords)
SH1 = (1.38, 1.88)
GL1 = 1.55
X0, X1 = 2.30, 2.60         # fast exit

def eo_expo(x): x = min(max(x, 0), 1); return 1 - 2 ** (-10 * x) if x < 1 else 1.0
def eio(x): x = min(max(x, 0), 1); return x * x * (3 - 2 * x)

def logo_state(t):
    if t < T0 or t >= X1: return None
    q = (t - T0) / (T1 - T0)
    if t < TA:
        u = (t - T0) / (TA - T0); e = 1 - (1 - u) ** 3
        x = P_START[0] + (P_APEX[0] - P_START[0]) * e
        y = P_START[1] + (P_APEX[1] - P_START[1]) * e
        s = S_START + (S_APEX - S_START) * e
    else:
        u = min((t - TA) / (T1 - TA), 1.0); e = 0.6 * eio(u) + 0.4 * u * u
        x = P_APEX[0] + (P_END[0] - P_APEX[0]) * u
        y = P_APEX[1] + (P_END[1] - P_APEX[1]) * e
        s = S_APEX + (S_END - S_APEX) * u
    if t > T1:
        u = (t - T1) / 0.40
        if u < 1: s *= 1 + 0.09 * np.exp(-5 * u) * np.cos(np.pi * u)
    yrot = 70 * (1 - min(q, 1.0) ** 0.8)
    op = 1.0
    if t > X0:
        v = (t - X0) / (X1 - X0)
        s *= 1 + 0.18 * v * v
        op = max(0.0, 1 - v) ** 1.5
    return x, y, s, yrot, op

def warp_logo(s, yrot):
    w = W_FINAL * s; h = w * LH / LW
    cx = np.cos(np.radians(yrot))
    src = np.float32([[0, 0], [LW, 0], [LW, LH], [0, LH]])
    hw, hh = w / 2 * cx, h / 2
    p = 0.10 * np.sin(np.radians(yrot))
    dst = np.float32([[-hw, -hh * (1 - p)], [hw, -hh * (1 + p)], [hw, hh * (1 + p)], [-hw, hh * (1 - p)]])
    return src, dst

def place(canvas_rgb, canvas_a, x, y, s, yrot, op, cam, clip=True):
    tx, ty, cs = cam
    src, dst = warp_logo(s * cs, yrot)
    X, Y = x * cs + tx, y * cs + ty
    dst = dst + np.float32([X, Y])
    M = cv2.getPerspectiveTransform(src, dst)
    rgba = cv2.warpPerspective(L, M, (1080, 1920), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    a = rgba[..., 3] * op
    if clip:
        xs = np.arange(1080, dtype=np.float32)[None, :]
        cy = clip_y((xs - tx) / cs) * cs + ty
        yy = np.arange(1920, dtype=np.float32)[:, None]
        a = a * np.clip((cy - yy) / 2.5, 0, 1)
    canvas_rgb += rgba[..., :3] * a[..., None]
    canvas_a += a
    return canvas_rgb, canvas_a, (X, Y, dst)

frames_in = [cv2.imread(f'lx/fr_{n:03d}.png') for n in range(N)]

def star(img, cx, cy, size, amt, rot):
    if amt <= 0: return img
    h = np.zeros((1920, 1080), np.float32)
    for ang in (0, 90, 45, 135):
        L_ = size if ang in (0, 90) else size * 0.45
        a = np.radians(ang + rot)
        p1 = (int(cx - L_ * np.cos(a)), int(cy - L_ * np.sin(a))); p2 = (int(cx + L_ * np.cos(a)), int(cy + L_ * np.sin(a)))
        cv2.line(h, p1, p2, 1.0, 3 if ang in (0, 90) else 2, cv2.LINE_AA)
    h = cv2.GaussianBlur(h, (0, 0), 1.6) * 1.4
    core = np.zeros_like(h); cv2.circle(core, (int(cx), int(cy)), max(1, int(size * 0.16)), 1.0, -1, cv2.LINE_AA)
    h += cv2.GaussianBlur(core, (0, 0), size * 0.12) * 1.3
    h += cv2.GaussianBlur(core, (0, 0), size * 0.45) * 0.6
    return np.clip(img + (h * amt)[..., None], 0, 1)

def render(n):
    t = n / FPS
    cam = (trk['tx'][n], trk['ty'][n], trk['s'][n])
    base = frames_in[n].astype(np.float32) / 255.0
    st = logo_state(t)
    if st is None: return base
    moving = t < T1 + 0.05 or t > X0 - 0.02
    subs = list(np.linspace(-0.25, 0.25, 9) / FPS) if moving else [0.0]
    acc_rgb = np.zeros((1920, 1080, 3), np.float32); acc_a = np.zeros((1920, 1080), np.float32)
    info = None; cnt = 0
    for i, d in enumerate(subs):
        s2 = logo_state(t + d)
        if s2 is None: continue
        r = np.zeros_like(acc_rgb); a = np.zeros_like(acc_a)
        r, a, info2 = place(r, a, *s2, cam, clip=(t + d) < TA)
        acc_rgb += r; acc_a += a; cnt += 1
        if i == len(subs) // 2 or info is None: info = info2
    acc_rgb /= len(subs); acc_a /= len(subs)
    x, y, s, yrot, op = st
    X, Y, dst = info
    a3 = acc_a[..., None]
    cs = cam[2]
    if t > T1 - 0.15:
        f_in = eio((t - T1 + 0.15) / 0.20) * op
        sh = np.zeros((1920, 1080), np.float32)
        cv2.ellipse(sh, (int(X), int(Y + 150 * s * cs)), (int(215 * s * cs), int(36 * s * cs)), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
        sh = cv2.GaussianBlur(sh, (0, 0), 14) * 0.8 * f_in
        base = base * (1 - sh[..., None])
    if False:
        refl = cv2.flip(acc_rgb, 0); ra = cv2.flip(acc_a, 0)
        M = np.float32([[1, 0, 0], [0, 1, 2 * (Y + 168 * s * cs) - 1920]])
        refl = cv2.warpAffine(refl, M, (1080, 1920)); ra = cv2.warpAffine(ra, M, (1080, 1920))
        yy = np.arange(1920, dtype=np.float32)[:, None]
        fade = np.clip(1 - (yy - (Y + 168 * s * cs)) / (150 * s * cs), 0, 1) * 0.16 * f_in
        refl = cv2.GaussianBlur(refl, (0, 0), 2.5); ra = cv2.GaussianBlur(ra, (0, 0), 2.5) * fade
        base = base * (1 - ra[..., None]) + refl * fade[..., None]
    g = 0.0
    if t >= T1 - 0.04: g = (np.exp(-((t - T1) / 0.30) ** 2) * 0.85 + 0.12) * op
    if g > 0:
        glow = cv2.GaussianBlur(acc_a, (0, 0), 38) * g
        base = np.clip(base + glow[..., None] * np.float32([0.85, 1.0, 0.9]) * 0.9, 0, 1)
    lum = acc_rgb.mean(axis=2) / np.maximum(acc_a, 1e-3)
    out_rgb = acc_rgb.copy()
    for (s0, s1) in (SH1,):
        if s0 <= t <= s1:
            q = eio((t - s0) / (s1 - s0))
            xs = np.arange(1080, dtype=np.float32)[None, :]; ys = np.arange(1920, dtype=np.float32)[:, None]
            w = 240 * s * cs
            pos = (X - w * 1.6) + q * (w * 3.2)
            dd = (xs - pos) + (ys - Y) * 0.55
            band = np.exp(-(dd / (w * 0.16)) ** 2) + 0.35 * np.exp(-(dd / (w * 0.42)) ** 2)
            boost = band * (0.55 + 0.65 * np.clip(lum, 0, 1)) * acc_a
            out_rgb = out_rgb + boost[..., None] * 0.95
    comp = np.clip(base * (1 - a3) + out_rgb, 0, 1)
    for gt in (GL1,):
        u = (t - gt) / 0.40
        if 0 <= u <= 1:
            amt = np.sin(np.pi * u) ** 1.5
            rx, ry = dst[1]
            gx = X + (rx - X) * 0.70; gy = Y + (ry - Y) * 0.70
            comp = star(comp, gx, gy, 85 * s * cs * (0.6 + 0.4 * amt), amt, 20 * u)
    if T1 - 0.02 <= t <= T1 + 0.12:
        comp = np.clip(comp + np.exp(-((t - T1) / 0.05) ** 2) * 0.22, 0, 1)
    if X1 - 0.06 <= t <= X1 + 0.06:
        comp = np.clip(comp + np.exp(-((t - X1 + 0.02) / 0.035) ** 2) * 0.15, 0, 1)
    return comp

if PREV:
    cells = []
    for n in PREV:
        im = (render(n) * 255).astype(np.uint8)
        cv2.putText(im, f'{n/FPS:.2f}s', (20, 70), 0, 2, (0, 0, 255), 4)
        cells.append(cv2.resize(im, (360, 640)))
    rows = [np.hstack(cells[i:i + 5]) for i in range(0, len(cells), 5)]
    w = max(r.shape[1] for r in rows)
    rows = [np.pad(r, ((0, 0), (0, w - r.shape[1]), (0, 0))) for r in rows]
    cv2.imwrite(OUT, np.vstack(rows)); sys.exit()

enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '1080x1920', '-r', str(FPS), '-i', '-',
                        '-c:v', 'libx264', '-crf', '16', '-preset', 'slow', '-pix_fmt', 'yuv420p', OUT], stdin=subprocess.PIPE)
for n in range(N):
    enc.stdin.write((render(n) * 255).astype(np.uint8).tobytes())
enc.stdin.close(); enc.wait(); print('done', OUT)
