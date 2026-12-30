#!/usr/bin/env python3
"""One tool for the garage's clips: glue the garage plate cover to the car's plate (tilt, perspective, no slide), keep it on while
the plate leaves or enters the frame, and optionally raise a car logo from behind the roof. 4K, no sound, colours untouched.

  garage_plate.py find   CLIP                         frames, plate position over time, suggested reference frame + picture
  garage_plate.py cover  CLIP OUT.mp4 [options]       lock + cover (+ logo) + checks + review sheet
  garage_plate.py cover  CLIP OUT.mp4 --preview       same, but only writes the review sheet (seconds, not minutes)

options
  --ref N               reference frame (default: biggest, sharpest frame with the whole plate in view)
  --corners "x,y x,y x,y x,y"   plate corners TL TR BR BL at --ref, in output pixels (needed when the plate is not yellow)
  --ratio 4.727         real plate width/height (default: 4.727 long Omani plate, or 2.0 when it measures as a short one)
  --logo NAME|FILE.png  mercedes bmw audi lexus toyota nissan gmc jeep porsche landrover corvette byd, or a cut-out PNG
  --roof "N:x,y x,y .." roof edge at frame N, 4+ points in output pixels (needed with --logo); snapped to the real edge
  --roof-clean a,b      x range where the roof has a plain background (best for tracking the height)
  --logo-x X --logo-w 640 --times ".30,.95,3.90,4.30"   start, landed, starts sinking, gone (seconds)
  --work DIR            cache folder (default: OUT_work); --relock forgets the cached lock
Exit code 2 = something must be looked at; the reason is printed. Never deliver on exit code 2 without looking."""
import argparse, json, os, subprocess, sys
import numpy as np, cv2
from scipy.ndimage import gaussian_filter1d, median_filter
HERE = os.path.dirname(os.path.abspath(__file__)); ASSETS = os.path.join(os.path.dirname(HERE), 'assets')
sys.path.insert(0, HERE); import logo3d as L3
cv2.setNumThreads(4)
M, PH, GR = 60, 220, 9; YLO, YHI = (12, 170, 130), (30, 255, 255); BAD = []
def bad(s): BAD.append(s); print('!!', s, flush=True)

# ------------------------------------------------------------------ reading
class Clip:
    def __init__(s, path):
        s.path = path
        j = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_streams', '-of', 'json', path], capture_output=True, check=True).stdout)['streams'][0]
        w, h = j['width'], j['height']; rot = next((abs(int(d['rotation'])) for d in j.get('side_data_list', []) if 'rotation' in d), 0)
        if rot % 180 == 90: w, h = h, w
        k = 1 if min(w, h) >= 2160 else 2160 / min(w, h); s.W, s.H = int(round(w * k / 2)) * 2, int(round(h * k / 2)) * 2; s.up = k > 1
        s.rate = j['r_frame_rate']; a, b = map(int, s.rate.split('/')); s.fps = a / b
        s.full = j.get('color_range') == 'pc'; s.mat = j.get('color_space', 'bt709'); s.prim = j.get('color_primaries', 'bt709'); s.trc = j.get('color_transfer', 'bt709')
        if s.trc in ('arib-std-b67', 'smpte2084'): sys.exit('HDR clip: convert it to SDR first, then run this on the result.')
        if s.mat not in ('bt709', 'bt601', 'smpte170m'): s.mat = 'bt709'
    def read(s, vf='', w=None, h=None, pix='bgr24', start=0, count=None):
        """frames start.. (exact), after an optional crop/scale filter giving w x h"""
        w, h = w or s.W, h or s.H; r = 'pc' if s.full else 'tv'; m = s.mat if s.mat != 'smpte170m' else 'bt601'
        f = f'scale={s.W}:{s.H}:in_color_matrix={m}:in_range={r}:out_range=pc:flags=lanczos+accurate_rnd+full_chroma_int,format=bgr24'
        if (w, h) != (s.W, s.H) and not vf and pix == 'bgr24': f = f.replace(f'scale={s.W}:{s.H}:', f'scale={w}:{h}:force_original_aspect_ratio=increase:').replace(',format=bgr24', f',crop={w}:{h},format=bgr24')   # a trimmed clip is not exactly 9:16: fill the frame, never let the rows slip
        if vf: f += ',' + vf
        c = ['ffmpeg', '-v', 'error', '-i', s.path] if not start else ['ffmpeg', '-v', 'error', '-ss', f'{max(0, (start - .5) / s.fps):.5f}', '-i', s.path]
        if count: c += ['-frames:v', str(count)]
        p = subprocess.Popen(c + ['-vf', f, '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', pix, '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); ch = 3 if pix == 'bgr24' else 1; k = start
        try:
            while count is None or k < start + count:
                b = p.stdout.read(w * h * ch)
                if len(b) < w * h * ch: break
                yield k, np.frombuffer(b, np.uint8).reshape((h, w, 3) if ch == 3 else (h, w)); k += 1
        finally: p.stdout.close(); p.wait()

def scan(c):
    """yellow plate box per frame, quarter size. Keeps one continuous object (the plate), not every yellow thing."""
    w, h = c.W // 4 // 2 * 2, c.H // 4 // 2 * 2; B, SH = [], []
    for k, f in c.read(f'scale={w}:{h}:flags=area', w, h):
        m = cv2.inRange(cv2.cvtColor(f, cv2.COLOR_BGR2HSV), YLO, YHI); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)); n, lab, st, _ = cv2.connectedComponentsWithStats(m); cand = []
        for x, y, bw, bh, a in st[1:]:
            edge = x <= 1 or x + bw >= w - 1
            if a < 60 or bh < 10 or a / (bw * bh) < .45 or (not edge and not 1.2 < bw / bh < 8): continue
            if not edge:                                                              # a plate has dark lettering on it; a plain yellow thing has not
                v = f[y:y + bh, x:x + bw].max(2); d = float((v < .62 * np.percentile(v, 85)).mean())
                if bw < 22 or not .05 < d < .55: continue
            cand.append((a, x, y, bw, bh, edge))
        B.append(cand); g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY); SH.append(g)
    best = max(((q[0], k, q) for k, cd in enumerate(B) for q in cd if not q[5]), default=None)
    n = len(B); out = np.full((n, 5), np.nan); sharp = np.zeros(n)
    if best is None: return out * 4, sharp, (w, h)
    def near(p, q): return abs(p[1] + p[3] / 2 - q[1] - q[3] / 2) < .12 * w + .3 * p[3] and abs(p[2] - q[2]) < .06 * h
    for rng in (range(best[1], n), range(best[1] - 1, -1, -1)):
        p = best[2]; miss = 0
        for k in rng:
            cd = [q for q in B[k] if near(p, q)]
            if not cd:
                miss += 1
                if miss > 12: break
                continue
            p = max(cd, key=lambda q: q[0]); miss = 0; out[k] = [p[1], p[2], p[3], p[4], p[5]]
            x, y, bw, bh = p[1:5]; sharp[k] = cv2.Laplacian(SH[k][y:y + bh, x:x + bw], cv2.CV_32F).std()
    for k in range(n):
        if np.isnan(out[k, 0]) and any(q[0] > 500 and 1.6 < q[3] / q[4] < 7 and not q[5] for q in B[k]): out[k, 4] = 9     # some other plate-like yellow
    out[:, :4] *= 4; return out, sharp, (w, h)

def pick_ref(box, sharp):
    ok = ~np.isnan(box[:, 0]) & (box[:, 4] == 0)
    if not ok.any(): return None
    a = np.where(ok, box[:, 2] * box[:, 3], 0); c = np.flatnonzero(a > .6 * a.max()); mid = c[np.argsort(-sharp[c])[:max(3, len(c) // 5)]]
    return int(mid[np.argmin(np.abs(mid - np.median(np.flatnonzero(ok))))])

# ------------------------------------------------------------------ the lock
def corners(f, box):
    x, y, w, h = box[:4]; x0, y0 = max(0, int(x - 40)), max(0, int(y - 40)); s = f[y0:int(y + h + 40), x0:int(x + w + 40)]
    m = cv2.inRange(cv2.cvtColor(s, cv2.COLOR_BGR2HSV), (12, 150, 120), (34, 255, 255)); m = cv2.morphologyEx(cv2.copyMakeBorder(m, 60, 60, 60, 60, cv2.BORDER_CONSTANT), cv2.MORPH_CLOSE, np.ones((45, 45), np.uint8))[60:-60, 60:-60]
    c = max(cv2.findContours(m, 0, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea).reshape(-1, 2).astype(float); q = np.array([c[c.sum(1).argmin()], c[(c[:, 0] - c[:, 1]).argmax()], c[c.sum(1).argmax()], c[(c[:, 0] - c[:, 1]).argmin()]])
    for tol in (20, 8, 5):
        L = []
        for j in range(4):
            a, b = q[j], q[(j + 1) % 4]; ab = b - a; nn = np.array([-ab[1], ab[0]]) / np.linalg.norm(ab); u = (c - a) @ ab / (ab @ ab); t = c[(u > .1) & (u < .9) & (np.abs((c - a) @ nn) < tol)]
            vx, vy, px, py = cv2.fitLine(t.astype(np.float32), cv2.DIST_HUBER, 0, .01, .01).ravel(); L.append((np.array([px, py]), np.array([vx, vy])))
        q = np.array([L[j - 1][0] + np.linalg.solve(np.array([L[j - 1][1], -L[j][1]]).T, L[j][0] - L[j - 1][0])[0] * L[j - 1][1] for j in range(4)])
    return q + [x0, y0]

class Lock:
    """every frame matched to ONE flat picture of the plate itself (its lettering only: the holder sits at another depth)"""
    def __init__(s, G, OY, W, q, ref, ratio):
        s.G, s.OY, s.W, s.n, s.ref = G, OY, W, len(G), ref; s.PW = PW = int(round(PH * ratio)); s.P = np.float32([[M, M], [M + PW, M], [M + PW, M + PH], [M, M + PH]]); s.R = s.rect(ref, q)
        mk = np.zeros_like(s.R); mk[M + 12:M + PH - 12, M + 16:M + PW - 16] = 255; s.p = cv2.goodFeaturesToTrack(s.R, 900, .006, 6, mask=mk, blockSize=5)
        if s.p is None or len(s.p) < 40: sys.exit('too little detail on the plate at the reference frame; choose another --ref')
        s.Q = np.full((s.n, 4, 2), np.nan); s.Q[ref] = q; s.stat = {}
    def Hm(s, q): return cv2.getPerspectiveTransform(s.P, np.float32(q - [0, s.OY]))
    def rect(s, k, q): return cv2.warpPerspective(s.G[k], s.Hm(q), (s.PW + 2 * M, PH + 2 * M), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP)
    def match(s, k, q, win, lev, tol):
        v = cv2.perspectiveTransform(s.p, s.Hm(q))[:, 0]; h = s.G[k].shape[0]; ins = (v[:, 0] > 20) & (v[:, 0] < s.W - 22) & (v[:, 1] > 8) & (v[:, 1] < h - 8); pp = s.p[ins]
        if len(pp) < 14: return None, None
        g = s.rect(k, q); kw = dict(winSize=(win, win), maxLevel=lev, criteria=(3, 40, .003)); a, s1, _ = cv2.calcOpticalFlowPyrLK(s.R, g, pp, None, **kw); b, s2, _ = cv2.calcOpticalFlowPyrLK(g, s.R, a, None, **kw)
        ok = (s1 & s2).ravel().astype(bool) & (np.abs(b - pp).reshape(-1, 2).max(1) < tol)
        return (pp[ok].reshape(-1, 2), a[ok].reshape(-1, 2)) if ok.sum() >= 14 else (None, None)
    def run(s):
        for rng in (range(s.ref + 1, s.n), range(s.ref - 1, -1, -1)):
            q = s.Q[s.ref].copy(); prev = None
            for k in rng:
                c = q if prev is None else q + np.clip((q - prev).mean(0), -120, 120); good = False      # keep moving the way it was moving
                for it in range(6):
                    a, b = s.match(k, c, 45 if it == 0 else 31, 4 if it == 0 else 2, 1.2 if it == 0 else .8)
                    if a is None: break
                    if np.ptp(a[:, 0]) / s.PW > .4: D, inl = cv2.findHomography(a, b, cv2.RANSAC, 5. if it == 0 else 2.)
                    else: D, inl = cv2.estimateAffine2D(a, b, ransacReprojThreshold=5. if it == 0 else 2.); D = None if D is None else np.vstack([D, [0, 0, 1]])
                    if D is None or inl.sum() < 12: good = False; break
                    n = cv2.perspectiveTransform(cv2.perspectiveTransform(s.P[None], D), s.Hm(c))[0] + [0, s.OY]; mv = np.abs(n - c).max(); c = n; good = it > 0
                    if it and mv < .05: break
                if not good: print(f'lettering lock ends at frame {k}'); break
                prev, q = q, c; s.Q[k] = c
        return s.Q
    def stability(s, ks):
        """how far the real lettering sits from the cover's own coordinates, left / middle / right, in output pixels"""
        O = []
        for k in ks:
            a, b = s.match(k, s.Q[k], 31, 2, .8) if not np.isnan(s.Q[k, 0, 0]) else (None, None); sc = np.linalg.norm(s.Q[k, 1] - s.Q[k, 0]) / s.PW; r = [[np.nan] * 2] * 3
            if a is not None:
                e = np.linspace(M, M + s.PW, 4); r = [np.median((b - a)[t], 0) * sc if (t := (a[:, 0] >= e[i]) & (a[:, 0] < e[i + 1])).sum() > 8 else [np.nan] * 2 for i in range(3)]
            O.append(r)
        return np.array(O, float)

def edge_exit(F, Q, W, OY, PW, P):
    """canonical case: plate leaves at the RIGHT, frames in time order. F colour bands, Q lettering lock. What is still visible
    (left, top, bottom yellow edges) carries the pose; the lettering gives the stretch as long as it can be read."""
    n, h = len(F), F[0].shape[0]; vis = np.array([np.clip((W - 1 - q[[0, 3], 0].mean()) / max(1., (q[[1, 2], 0] - q[[0, 3], 0]).mean()), 0, 9) if not np.isnan(q[0, 0]) else 0 for q in Q]); jv = int(np.flatnonzero(vis >= 1)[-1])
    def lf(u, v):
        if len(u) < 8: return None
        c = [np.median(np.diff(v[::20])) / 20 if len(u) > 60 else np.polyfit(u, v, 1)[0], 0]; c[1] = np.median(v - c[0] * u)
        for t in (14, 6, 3, 2, 2):
            ok = np.abs(np.polyval(c, u) - v) < t
            if ok.sum() < 8: return None
            c = np.polyfit(u[ok], v[ok], 1)
        return c
    L = {}; px = None
    for j in range(max(0, jv - 38), n):
        m = cv2.inRange(cv2.cvtColor(F[j], cv2.COLOR_BGR2HSV), YLO, YHI); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); nn, lab, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((1, 25), np.uint8)))
        cd = [i for i in range(1, nn) if st[i, 4] >= 250 and (px is None and abs(st[i, 0] - Q[j][[0, 3], 0].mean()) < 60 or px is not None and abs(st[i, 0] - px) < 90)]
        if not cd:
            if px is None: continue
            break
        i = max(cd, key=lambda i: st[i, 4]); x, y, bw, bh, _ = st[i]; px = x; m = (lab == i) & (m > 0); ys = np.arange(y + int(.2 * bh), y + int(.8 * bh)); xx = np.array([np.argmax(m[r]) if m[r].any() else -1 for r in ys]); g = (xx >= 0) & (xx < x + 60)
        left = lf(ys[g].astype(float), xx[g].astype(float)) if bw > 8 else None; xs = np.arange(x + (30 if bw > 90 else min(12, bw // 3)), min(x + bw - 25, W) if x + bw < W - 3 else W - 1); xs = xs[m[:, xs].any(0)] if len(xs) else xs
        if len(xs) == 0: continue
        t = m[:, xs].argmax(0).astype(float); b = h - 1. - m[::-1][:, xs].argmax(0); xs = xs.astype(float); big = len(xs) > 60
        L[j] = dict(left=left, T=lf(xs, t) if big else None, B=lf(xs, b) if big else None, bw=bw, mt=np.median(t), mb=np.median(b), mx=np.median(xs), x=x)
    js = sorted(L); last = js[-1]
    if last <= jv: return Q, last
    def trend(d):
        kk = np.array(sorted(d)); v = np.array([d[k] for k in kk]); v = gaussian_filter1d(median_filter(v, 5), 1.5); c = np.polyfit(kk[-20:], v[-20:], 1); return lambda k: np.interp(k, kk, v) if k <= kk[-1] else np.polyval(c, k) + v[-1] - np.polyval(c, kk[-1])
    fT = trend({k: L[k]['T'][0] for k in js if L[k]['T'] is not None}); fB = trend({k: L[k]['B'][0] for k in js if L[k]['B'] is not None}); fL = trend({k: L[k]['left'][0] for k in js if L[k]['left'] is not None and L[k]['bw'] > 40}); C = {}
    for k in js:
        d = L[k]; yc = (d['mt'] + d['mb']) / 2; a = fL(k); bl = (np.polyval(d['left'], yc) if d['left'] is not None else d['x']) - a * yc; pts = []
        for ln, sl, md in ((d['T'], fT(k), d['mt']), (d['B'], fB(k), d['mb'])):
            x_ = a * md + bl + 60 if ln is not None else d['mx']; y_ = np.polyval(ln, x_) if ln is not None else md; yy = (sl * bl + y_ - sl * x_) / (1 - sl * a); pts.append([a * yy + bl, yy])
        C[k] = np.array(pts) + [0, OY]
    ov = [k for k in js if k <= jv]; bias = np.median([Q[k][[0, 3]] - C[k] for k in ov], 0); pu = np.float32([[[M + .5 * PW, M], [M + .5 * PW, M + PH]]]); PU = np.float32([[M, M], pu[0, 0], pu[0, 1], [M, M + PH]]); S0 = np.array([[1, 0, 0], [0, 1, -OY], [0, 0, 1.]])
    def ratio(q):
        u = cv2.perspectiveTransform(pu, cv2.getPerspectiveTransform(P, np.float32(q)))[0]; hh = np.linalg.norm(q[3] - q[0]); return np.array([np.linalg.norm(u[0] - q[0]) / hh, np.linalg.norm(u[1] - q[3]) / hh])
    def quad(k, r):
        tl, bl = C[k] + bias; hh = np.linalg.norm(bl - tl); dt = np.array([1, fT(k)]) / np.hypot(1, fT(k)); db = np.array([1, fB(k)]) / np.hypot(1, fB(k)); return np.float32([tl, tl + dt * r[0] * hh, bl + db * r[1] * hh, bl])
    rect = lambda k, Hm: cv2.cvtColor(cv2.warpPerspective(F[k], S0 @ Hm, (PW + 2 * M, PH + 2 * M), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP), cv2.COLOR_BGR2GRAY)
    R = rect(jv, cv2.getPerspectiveTransform(P, np.float32(Q[jv]))); mk = np.zeros_like(R); mk[M + 12:M + PH - 12, M + 40:M + PW - 20] = 255; P0 = cv2.goodFeaturesToTrack(R, 500, .01, 6, mask=mk); RR = {k: ratio(Q[k]) for k in ov[-28:]}; r = RR[jv].copy()
    for k in [k for k in js if k > jv]:
        ok = False
        for it in range(4):
            Hm = cv2.getPerspectiveTransform(PU, quad(k, r)); g = rect(k, Hm); vx = cv2.perspectiveTransform(np.float32([[[W - 12, C[k][:, 1].mean()]]]), np.linalg.inv(Hm))[0, 0, 0]; pp = P0[P0[:, 0, 0] < vx - 14]
            if len(pp) < 10: break
            kw = dict(winSize=(31, 31), maxLevel=2); p1, s1, _ = cv2.calcOpticalFlowPyrLK(R, g, pp, None, **kw); pb, s2, _ = cv2.calcOpticalFlowPyrLK(g, R, p1, None, **kw); q_ = (s1 & s2).ravel().astype(bool) & (np.abs(pb - pp).reshape(-1, 2).max(1) < .8)
            if q_.sum() < 8: break
            x = (pp[q_, 0, 0] - M) / PW; x1 = (p1[q_, 0, 0] - M) / PW; keep = np.ones(len(x), bool); lam = .02 if vx > M + .5 * PW else 5.
            for _ in range(3):
                A = np.c_[x[keep], -x[keep] * x1[keep]]; th = np.linalg.solve(A.T @ A + np.diag([1e-9, lam * keep.sum() / 20]), A.T @ x1[keep]); res = np.abs(x1 * (1 + th[1] * x) - th[0] * x); keep = res < max(.0015, 2.5 * np.median(res))
            f = th[0] / (1 + th[1] * .5); r = r * f; ok = .8 < f < 1.25
            if abs(f - 1) < 3e-4 or not ok: break
        if ok: RR[k] = r.copy()
        else: r = RR[max(RR)].copy()
    kk = np.array(sorted(RR)); A = gaussian_filter1d(median_filter(np.array([RR[k] for k in kk]), (5, 1)), 2.5, axis=0)
    rat = lambda k: np.array([np.interp(k, kk, A[:, j]) if k <= kk[-1] else A[-1, j] + np.polyfit(kk[-15:], A[-15:, j], 1)[0] * (k - kk[-1]) for j in (0, 1)])
    N = Q.copy(); N[jv + 1:] = np.nan
    for k in js:
        if k < jv - 3: continue
        E = cv2.perspectiveTransform(P[None], cv2.getPerspectiveTransform(PU, quad(k, rat(k))))[0]; t = np.clip((1. - vis[k]) / .28, 0, 1); t = t * t * (3 - 2 * t); t = 1 if np.isnan(Q[k, 0, 0]) else t; N[k] = E if t >= 1 else Q[k] * (1 - t) + E * t
    g = [k for k in range(jv, last + 1) if not np.isnan(N[k, 0, 0])]
    for a in range(4):
        for b in (0, 1): N[jv:last + 1, a, b] = np.interp(np.arange(jv, last + 1), g, N[g, a, b])
    g0 = max([k for k in js if L[k]['bw'] > 105] + [jv]); kk2 = np.arange(max(0, g0 - 14), g0 + 1)        # the last sliver: carry the motion out of the frame
    for k in range(g0 + 1, min(n, last + 9)):
        pr = np.array([[np.polyval(np.polyfit(kk2, N[kk2, a, b], 2 if len(kk2) > 8 else 1), k) for b in (0, 1)] for a in range(4)])
        if k in C: pr[:, 0] += np.clip((C[k] + bias)[:, 0].mean() - pr[[0, 3], 0].mean(), -40, 40)
        elif k > last: pr[:, 0] += max(0, W + 12 - pr[[0, 3], 0].min()) if k > last + 1 else 0
        N[k] = pr
    return N, last

def partials(c, Q, OY, OH, PW, P):
    n = len(Q); W = c.W; full = np.array([not np.isnan(q[0, 0]) and q[:, 0].min() > 3 and q[:, 0].max() < W - 4 for q in Q]); N = Q.copy(); fv = np.flatnonzero(full); swap = [1, 0, 3, 2]
    if len(fv) == 0: bad('the plate is never fully in view'); return N
    runs = []
    if fv[0] > 0: runs.append((0, fv[0] - 1, -1))
    for a, b in zip(fv[:-1], fv[1:]):
        if b - a > 1: mid = (a + b) // 2; runs += [(a + 1, mid, 1), (mid + 1, b - 1, -1)]
    if fv[-1] < n - 1: runs.append((fv[-1] + 1, n - 1, 1))
    for a, b, d in runs:
        near = [k for k in range(a, b + 1) if not np.isnan(Q[k, 0, 0])]
        if not near or b < a: continue
        lo, hi = (max(0, a - 45), min(n - 1, b, a + 260)) if d > 0 else (max(0, a, b - 260), min(n - 1, b + 45)); ks = list(range(lo, hi + 1)); F = [f.copy() for _, f in c.read(f'crop={W}:{OH}:0:{OY}', W, OH, start=lo, count=hi - lo + 1)]; q = Q[lo:lo + len(F)].copy(); ks = ks[:len(F)]
        k0 = near[0] if d > 0 else near[-1]; mirror = Q[k0, :, 0].min() <= 3
        if d < 0: F, q, ks = F[::-1], q[::-1], ks[::-1]
        if mirror: F = [f[:, ::-1].copy() for f in F]; q = q[:, swap].copy(); q[..., 0] = W - 1 - q[..., 0]
        if (~np.isnan(q[:, 0, 0]) & (q[:, :, 0].max(1) < W - 4) & (q[:, :, 0].min(1) > 3)).sum() < 10: bad(f'frames {a}-{b}: plate cut by the frame edge with too few whole frames next to it'); continue
        try: r, last = edge_exit(F, q, W, OY, PW, P)
        except Exception as e: bad(f'frames {a}-{b}: edge fit failed ({e})'); continue
        if mirror: r = r.copy(); r[..., 0] = W - 1 - r[..., 0]; r = r[:, swap]
        for j, k in enumerate(ks):
            if (d > 0 and k >= a - 4 and k <= b) or (d < 0 and k <= b + 4 and k >= a): N[k] = r[j]
        print(f"plate {'leaves' if d > 0 else 'enters'} at the {'left' if mirror else 'right'}: followed on its edges, last seen at frame {ks[last]}")
    return N

# ------------------------------------------------------------------ roof edge for the logo
def roof_track(c, spec, clean, Q):
    k0, pts = spec.split(':'); k0 = int(k0); pts = np.array([[float(v) for v in p.split(',')] for p in pts.split()]); xs = np.arange(int(pts[0, 0]), int(pts[-1, 0]) + 1, 10); g0 = np.interp(xs, pts[:, 0], pts[:, 1]); mv = np.nan_to_num(Q[:, :, 1].mean(1) - Q[k0, :, 1].mean())
    y0 = max(0, int(g0.min() + min(0, mv.min()) * 1.5 - 260)); y1 = min(c.H, int(g0.max() + max(0, mv.max()) * 1.5 + 260)); h = (y1 - y0) // 2 * 2; crop = f'crop={c.W}:{h}:0:{y0}'; vfs = [crop + ',format=gray', crop + ',format=gbrp,colorchannelmixer=rr=2:rb=-2,extractplanes=r']       # brightness, or colour (warm wall against a grey/blue roof)
    def clear(vf):
        g = cv2.GaussianBlur(next(g for _, g in c.read(vf, c.W, h, 'gray', k0, 1)), (0, 0), 2).astype(np.float32); return np.median([np.abs(g[int(v - y0) - 12:int(v - y0), x - 2:x + 3].mean() - g[int(v - y0) + 6:int(v - y0) + 18, x - 2:x + 3].mean()) for x, v in zip(xs, g0)])
    st = [clear(v) for v in vfs]; use_c = int(st[1] > 1.6 * st[0]); print('roof read by', 'colour' if use_c else 'brightness', [round(float(v)) for v in st])
    G = [g.copy() for _, g in c.read(vfs[use_c], c.W, h, 'gray')]; n = len(G)
    bl = lambda k: cv2.GaussianBlur(G[k], (0, 0), 2).astype(np.float32); g = bl(k0); e = np.full(len(xs), np.nan); sg = 0; D = g[:-6] - g[6:]
    cols = [D[max(0, int(v - y0) - 32):int(v - y0) + 26, x - 2:x + 3].mean(1) for x, v in zip(xs, g0)]; sg = 1 if np.median([s.max() for s in cols]) >= np.median([-s.min() for s in cols]) else -1
    for i, (s, v) in enumerate(zip(cols, g0)):
        s = s * sg
        if s.max() > 10: e[i] = max(0, int(v - y0) - 32) + s.argmax() + 3
    X = (xs - xs.mean()) / np.ptp(xs) * 2; ok = ~np.isnan(e)
    for _ in range(6): cf = np.polyfit(X[ok], e[ok], 3); r = np.abs(e - np.polyval(cf, X)); ok = ~np.isnan(e) & (np.nan_to_num(r, nan=99) < max(2.5, 2 * np.nanmedian(r[ok])))
    base = np.polyval(cf, X); print(f'roof edge: {ok.sum()} of {len(xs)} points on the real edge')
    if ok.mean() < .5: bad('roof points do not sit on a clear edge; check --roof')
    low = lambda col, j: col[j + 8:j + 34].mean(); lv = np.nanmedian([low(g[:, x - 2:x + 3].mean(1), int(v)) for x, v in zip(xs, base)])
    ang = (Q[:, 1, 1] - Q[:, 0, 1]) / (Q[:, 1, 0] - Q[:, 0, 0]); cx = Q[:, :, 0].mean(1); a, b = map(int, clean.split(',')) if clean else (xs[0], xs[-1]); xm = xs.mean()
    shape = lambda k: np.interp(xs - (cx[k] - cx[k0]), xs, base) + (ang[k] - ang[k0]) * (xs - xm); V = np.full((n, len(xs)), np.nan); V[k0] = base; weak = 0
    use = (xs >= a) & (xs <= b); SS = np.arange(-30, 31)
    def score(k, s0):
        """edge strength along the WHOLE roof curve for every small height shift; only edges with car (not wall) right below count"""
        g = bl(k); v = shape(k)[use] + s0; Z = []
        for x, y in zip(xs[use], v):
            t = int(round(y)) - 3; r = np.clip(np.arange(t - 34, t + 74), 0, g.shape[0] - 1); col = g[r, x - 2:x + 3].mean(1); d = np.minimum((col[:-6] - col[6:]) * sg, 45)[4:65]; lw = np.array([col[4 + q + 8:4 + q + 32].mean() for q in range(61)]); Z.append(np.where((d > 6) & (np.abs(lw - lv) < 45), d, 0))
        z = np.convolve(np.mean(Z, 0), [.25, .5, .25], 'same'); return z, v
    top = score(k0, 0.)[0].max()
    for rng in (range(k0 + 1, n), range(k0 - 1, -1, -1)):
        s0 = 0.
        for k in rng:
            if np.isnan(Q[k, 0, 0]): break
            z, _ = score(k, s0); w = z - .012 * top * np.abs(SS); q = int(w.argmax())
            if z[q] > .3 * top and 0 < q < 60:
                l, m_, r = z[q - 1:q + 2]; s0 += SS[q] + .5 * (l - r) / (l - 2 * m_ + r - 1e-6)
            else: weak += 1
            V[k] = shape(k) + s0
    ac = np.abs(np.diff(V.mean(1), 2)); ac = ac[~np.isnan(ac)]; print(f'roof followed, weak frames {weak}, largest jerk {ac.max():.1f} px')
    if ac.max() > 9: bad(f'roof line jumps ({ac.max():.0f} px); fix --roof / --roof-clean')
    if weak > n * .1: bad(f'roof edge weak on {weak} frames; give --roof-clean a range with a plain background')
    x2 = np.r_[xs[0] - 300, xs, xs[-1] + 300]; sl = lambda i, j: (V[:, i] - V[:, j]) / (xs[i] - xs[j]); V = np.c_[V[:, 0] - 300 * sl(0, 8), V, V[:, -1] + 300 * sl(-1, -9)]; return x2, V + y0

def car_track(c, spec):
    """no plate in the shot: follow the car itself (features under the roof line) so the logo has something to hold on to. Returns a small quad per frame."""
    k0, pts = spec.split(':'); k0 = int(k0); pts = np.array([[float(v) for v in p.split(',')] for p in pts.split()]) / 2; x0, y0 = pts.min(0); x1, y1 = pts.max(0); w = x1 - x0
    G = [g.copy() for _, g in c.read(f'scale={c.W // 2}:{c.H // 2}:flags=area,format=gray', c.W // 2, c.H // 2, 'gray')]; n = len(G); m = np.zeros_like(G[0]); m[int(y0):int(min(y1 + w * .75, c.H / 2)), int(x0):int(x1)] = 255
    P0 = cv2.goodFeaturesToTrack(G[k0], 700, .008, 9, mask=m); M = [None] * n; M[k0] = np.eye(3); low = 9999; prm = dict(winSize=(31, 31), maxLevel=4)
    for rng in (range(k0 + 1, n), range(k0 - 1, -1, -1)):
        A = np.eye(3)
        for k in rng:
            g = cv2.transform(P0, A[:2]).astype(np.float32); p, st, _ = cv2.calcOpticalFlowPyrLK(G[k0], G[k], P0, g.copy(), flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **prm); b, sb, _ = cv2.calcOpticalFlowPyrLK(G[k], G[k0], p, P0.copy(), flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **prm)
            ok = (st[:, 0] > 0) & (sb[:, 0] > 0) & (np.linalg.norm(b - P0, axis=2)[:, 0] < 1.); T, inl = cv2.estimateAffinePartial2D(P0[ok], p[ok], ransacReprojThreshold=1.5) if ok.sum() > 12 else (None, None)
            if T is not None: A = np.vstack([T, [0, 0, 1]]); low = min(low, int(inl.sum()))
            else: low = 0
            M[k] = A.copy()
    q = np.float64([[[x0, y1], [x1, y1], [x1, y1 + w * .2], [x0, y1 + w * .2]]]); Q = np.stack([cv2.transform(q, A[:2])[0] for A in M]) * 2; print(f'no yellow plate, so no cover is drawn (check for a plate of another colour): following the car on {len(P0)} points, fewest in one frame {low}')
    if low < 25: bad('the car is not followed well enough for the logo')
    return Q

# ------------------------------------------------------------------ drawing
rng_ = np.random.RandomState(4); NOISE = cv2.GaussianBlur(rng_.randn(1500, 2600).astype(np.float32), (0, 0), .9); NOISE /= NOISE.std()
def design(PW):
    """the garage plate at the plate's own shape: full design on long plates, logo in a gold frame on short ones"""
    w, h = (PW + 2 * GR) * 2, (PH + 2 * GR) * 2
    if PW / PH > 3.6: return cv2.resize(cv2.imread(f'{ASSETS}/plate-cover-hd.png')[..., :3], (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)
    d = np.zeros((h, w, 3), np.float32); t = int(h * .035); cv2.rectangle(d, (t, t), (w - t - 1, h - t - 1), (45, 180, 230), max(3, t // 2)); l = cv2.imread(f'{ASSETS}/logo-wide.png', -1).astype(np.float32); s = min(.84 * w / l.shape[1], .74 * h / l.shape[0]); l = cv2.resize(l, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    y, x = (h - l.shape[0]) // 2, (w - l.shape[1]) // 2; a = l[..., 3:] / 255; r = d[y:y + l.shape[0], x:x + l.shape[1]]; r[:] = r * (1 - a) + l[..., :3] * a; return d
class Cover:
    def __init__(s, c, Q, PW, gain):
        s.W, s.H, s.Q, s.n, s.PW, s.gain = c.W, c.H, Q, len(Q), PW, gain; s.P = np.float32([[M, M], [M + PW, M], [M + PW, M + PH], [M, M + PH]]); s.LAB = []; cov = design(PW); ch, cw = cov.shape[:2]; a = np.zeros((ch, cw), np.float32); r = 40
        cv2.rectangle(a, (r, 0), (cw - r - 1, ch), 1, -1); cv2.rectangle(a, (0, r), (cw, ch - r - 1), 1, -1)
        for x in (r, cw - r - 1):
            for y in (r, ch - r - 1): cv2.circle(a, (x, y), r, 1, -1)
        s.cov = cv2.copyMakeBorder(cov, 16, 16, 16, 16, cv2.BORDER_REPLICATE); s.a = cv2.copyMakeBorder(a, 16, 16, 16, 16, cv2.BORDER_CONSTANT); o = M - GR - 8; s.S = np.array([[.5, 0, o], [0, .5, o], [0, 0, 1]])
    def draw(s, f, k):
        Q, PW, W, H = s.Q, s.PW, s.W, s.H
        if np.isnan(Q[k, 0, 0]): return
        Hm = cv2.getPerspectiveTransform(s.P, np.float32(Q[k])); q = cv2.perspectiveTransform(np.float32([[[M - 20, M - 20], [M + PW + 20, M - 20], [M + PW + 20, M + PH + 20], [M - 20, M + PH + 20]]]), Hm)[0]; x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 6, 0); x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 6, [W, H])
        if x1 - x0 < 2 or y1 - y0 < 2: return
        rc = cv2.warpPerspective(f, Hm, (PW + 2 * M, PH + 2 * M), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP); z = rc[M + PH + 14:M + PH + 34]; e = max(110, PW // 10); B = []       # the holder's own black gives the cover's black, left and right
        for t in (z[:, M + 4:M + e], z[:, M + PW - e:M + PW - 4]):
            t = t.reshape(-1, 3); t = t[t.max(1) > 0]; v = np.percentile(t, 40, 0) if len(t) > 800 else None
            if v is not None and (v.max() > 110 or np.ptp(v) > 45): v = np.clip(np.percentile(t, 5, 0), 0, 40).mean() + np.zeros(3)     # no black holder there
            B.append(v)
        if B[0] is not None or B[1] is not None: s.LAB.append(np.r_[B[0] if B[0] is not None else B[1], B[1] if B[1] is not None else B[0]])
        bl = np.mean(s.LAB[-12:], 0) if s.LAB else np.full(6, 28.); u = np.linspace(0, 1, s.cov.shape[1], dtype=np.float32)[None, :, None]; lift = bl[:3] * (1 - u) + bl[3:] * u; C = lift + s.cov * (s.gain - lift / 255 * s.gain)
        T = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1.]]) @ Hm @ s.S; w, h = x1 - x0, y1 - y0; sc = np.linalg.norm(Q[k, 1] - Q[k, 0]) / (PW * 2); pre = max(.3, .42 / max(sc, .1))
        c = cv2.warpPerspective(cv2.GaussianBlur(C.astype(np.float32), (0, 0), pre), T, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); a = cv2.warpPerspective(cv2.GaussianBlur(s.a, (0, 0), pre), T, (w, h), flags=cv2.INTER_LINEAR)
        p, n_ = Q[max(k - 1, 0)], Q[min(k + 1, s.n - 1)]; v = np.nan_to_num((n_.mean(0) - p.mean(0)) / 2); L = np.linalg.norm(v) * .22                   # phone shutter
        if L > 1.5:
            m = int(L * 2) | 1; K = np.zeros((2 * m + 1, 2 * m + 1), np.float32); d = v / np.linalg.norm(v) * L / 2; cv2.line(K, tuple(int(round(t)) for t in m - d), tuple(int(round(t)) for t in m + d), 1, 1); K /= K.sum(); c = cv2.filter2D(c, -1, K); a = cv2.filter2D(a, -1, K)
        c = cv2.GaussianBlur(c, (0, 0), 1.) + np.resize(NOISE[:h, k % 60:], (h, w))[..., None] * .7 if w > 2500 else cv2.GaussianBlur(c, (0, 0), 1.) + NOISE[:h, k % 60:k % 60 + w, None] * .7
        a = cv2.GaussianBlur(a, (0, 0), .8)[..., None]; f[y0:y1, x0:x1] = np.clip(f[y0:y1, x0:x1] * (1 - a) + c * a + .5, 0, 255).astype(np.uint8)
class Logo:
    def __init__(s, c, Q, name, roof, x, width, times, k0):
        p = name if os.path.exists(name) else f'{ASSETS}/logos/{name.lower()}.png'; t = cv2.imread(p, -1)
        if t is None or t.ndim != 3 or t.shape[2] != 4: sys.exit(f'logo {name}: need a cut-out PNG; saved ones: ' + ' '.join(sorted(f[:-4] for f in os.listdir(f'{ASSETS}/logos'))))
        # toyota.png is an open chrome badge: light side walls, else a dark line shows in the holes
        t = t.astype(np.float32) / 255; s.W, s.H, s.fps = c.W, c.H, c.fps; k = 900 / t.shape[1]; L3.F = 3800.; s.T = L3.prep(cv2.resize(t, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC).clip(0, 1), **(dict(side=(.95, .95, .97), bevel=.2) if 'toyota' in os.path.basename(p).lower() else dict(side=(.42, .42, .44), bevel=.5))); s.asp = t.shape[0] / t.shape[1]; s.RX, s.RY = roof
        cx = Q[:, :, 0].mean(1); x = x or s.RX[1:-1].mean(); s.AX = gaussian_filter1d(np.nan_to_num(x + cx - cx[k0]), 1.); m = np.abs(s.RX - x) < 130; s.AY = gaussian_filter1d(np.nan_to_num(s.RY[:, m].mean(1)), 1.); s.t = times; a, b = int(times[0] * c.fps), int(times[3] * c.fps) + 1
        if np.isnan(s.RY[a:min(b, len(s.RY))]).any(): bad('the plate or roof is not tracked during the whole logo move')
        room = s.AY[a:b].min() - 90 - 60; s.D = min(width, room / s.asp)
        if s.D < width: print(f'logo width {width} -> {int(s.D)} so it stays inside the frame')
    def draw(s, f, k):
        tt = k / s.fps; T0, T1, TX, TE = s.t; D = s.D; Hh = D * s.asp
        if not T0 <= tt < TE: return
        if tt <= T1: q = (tt - T0) / (T1 - T0); e = q * q * (3 - 2 * q); yaw = -2 * np.pi * (1 - (1 - (1 - q) ** 3))
        elif tt <= TX: e = 1.; yaw = .16 * np.sin((tt - T1) * 2.1)
        else: q = (tt - TX) / (TE - TX); e = 1 - q * q; yaw = .16 * np.sin((TX - T1) * 2.1) + 1.4 * q * q
        cy = s.AY[k] + Hh / 2 + 40 - (Hh + 130) * e; cx = s.AX[k]; w, h = int(D * 1.5), int(Hh + 420); x0, y0 = max(0, int(cx) - w // 2), max(0, int(s.AY[k] - Hh - 260)); w, h = min(w, s.W - x0), min(h, s.H - y0); gl = -1.1 + 2.2 * (tt - T1 - .4) / .8 if T1 + .4 <= tt <= T1 + 1.2 else 9.
        img, a = L3.render(s.T, w, h, cx - x0, cy - y0, D, yaw, .06, depth=.045, gloss=gl); occ = np.clip((np.interp(np.arange(x0, x0 + w), s.RX, s.RY[k])[None] - np.arange(y0, y0 + h, dtype=np.float32)[:, None]) / 2.5 + .5, 0, 1)       # hidden below the real roof edge
        sh = np.roll(a, 22, 0); sh[:22] = 0; sh = cv2.GaussianBlur(sh, (0, 0), 20) * .26 * occ; img = cv2.GaussianBlur(img, (0, 0), 1.) + NOISE[:h, 100 + k % 50:100 + k % 50 + w, None] * .8; a = (cv2.GaussianBlur(a, (0, 0), 1.) * occ)[..., None]
        R = f[y0:y0 + h, x0:x0 + w].astype(np.float32) * (1 - sh[..., None]); f[y0:y0 + h, x0:x0 + w] = np.clip(R * (1 - a) + img * a + .5, 0, 255).astype(np.uint8)

def leftover(f, q):
    """solid plate yellow still visible on or right around the plate"""
    c = q.mean(0); g = (q - c) * [1.04, 1.2] + c; x0, y0 = np.maximum(np.floor(g.min(0)), 0).astype(int); x1, y1 = np.minimum(np.ceil(g.max(0)).astype(int), [f.shape[1], f.shape[0]])
    if x1 - x0 < 4 or y1 - y0 < 4: return 0
    s = f[y0:y1, x0:x1]; m = cv2.inRange(cv2.cvtColor(s, cv2.COLOR_BGR2HSV), (12, 190, 170), (28, 255, 255)); z = np.zeros_like(m); cv2.fillConvexPoly(z, np.int32(g - [x0, y0]), 255); return int((cv2.morphologyEx(m & z, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8)) > 0).sum())

# ------------------------------------------------------------------ commands
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('cmd', choices=['find', 'cover']); ap.add_argument('clip'); ap.add_argument('out', nargs='?')
    for a in ('ref', 'corners', 'ratio', 'logo', 'roof', 'roof-clean', 'logo-x', 'times', 'work'): ap.add_argument('--' + a)
    ap.add_argument('--logo-w', type=float, default=640); ap.add_argument('--preview', action='store_true'); ap.add_argument('--relock', action='store_true'); ap.add_argument('--no-plate', action='store_true', help='the shot has no plate (a lamp may look like one): logo only'); o = ap.parse_args()
    if o.cmd == 'cover' and not o.out: ap.error('cover needs OUT.mp4')
    if o.logo and not o.roof: ap.error('--logo needs --roof')
    c = Clip(o.clip); work = o.work or os.path.splitext(o.out or o.clip)[0] + '_work' if o.cmd == 'cover' or o.work else '.'; os.makedirs(work, exist_ok=True); lk = os.path.join(work, 'lock.npz')
    if o.cmd == 'find' or o.relock or not os.path.exists(lk):
        box, sharp, _ = scan(c); n = len(box)
        if o.no_plate: box[:] = np.nan
        ref = int(o.ref) if o.ref else pick_ref(box, sharp); see = np.flatnonzero(~np.isnan(box[:, 0])); other = np.flatnonzero(box[:, 4] == 9)
        print(f'{n} frames, {c.fps:g} fps, output {c.W}x{c.H}' + (' (enlarged to 4K)' if c.up else '')); print(f'plate seen in frames {see[0]}-{see[-1]}, whole in {int((box[see, 4] == 0).sum())}, reference frame {ref}' if len(see) else 'no yellow plate found: give --ref and --corners')
        if len(other): bad(f'another plate-like yellow object, frames {other[0]}-{other[-1]}: look at it')
        if o.cmd == 'find':
            S = [cv2.resize(f, (c.W // 5, c.H // 5), interpolation=cv2.INTER_AREA) for k, f in c.read() if k in set(np.linspace(0, n - 1, 6).astype(int)) | {ref}]; p = os.path.join(work, 'find.jpg'); cv2.imwrite(p, np.hstack(S)); print('look for plates of other cars too:', p); return
        if ref is None and o.logo: Q = car_track(c, o.roof); np.savez(lk, Q=Q, PW=0, gain=0., seen=np.zeros(n, bool), ref=0)      # logo only, no plate in the shot
        if ref is None and not o.logo: sys.exit(2)
    if not os.path.exists(lk) or o.relock and ref is not None:
        if len(see): y0, y1 = int(np.nanmin(box[:, 1])) - 260, int(np.nanmax(box[:, 1] + box[:, 3])) + 260
        q = np.array([[float(v) for v in p.split(',')] for p in o.corners.split()]) if o.corners else None
        if q is not None: a, b = int(q[:, 1].min()) - 600, int(q[:, 1].max()) + 600; y0, y1 = (min(a, y0), max(b, y1)) if len(see) else (a, b)      # given corners always count: masking tape can pass for a yellow plate
        y0, y1 = max(0, y0) // 2 * 2, min(c.H, y1) // 2 * 2; OH = y1 - y0
        if n * OH * c.W > 7e9: sys.exit('clip too long for one go: split it into parts under ~20 s')
        f0 = next(f for _, f in c.read(start=ref, count=1)); q = corners(f0, box[ref]) if q is None else q
        e = [np.linalg.norm(q[(i + 1) % 4] - q[i]) for i in range(4)]; meas = max(np.nanmax(box[box[:, 4] == 0, 2] / box[box[:, 4] == 0, 3]) if (box[:, 4] == 0).any() else 0, (e[0] + e[2]) / (e[1] + e[3])); ratio = float(o.ratio) if o.ratio else (4.727 if meas > 2.9 else 2.0); print(f'plate measures {meas:.2f} wide, using ratio {ratio}')
        m = np.zeros(f0.shape[:2], np.uint8); cv2.fillConvexPoly(m, np.int32(q), 255); v95 = float(np.percentile(f0.max(2)[m > 0], 90)); gain = .84 * float(np.clip(v95 / 243, .35, 1))
        G = [g.copy() for _, g in c.read(f'crop={c.W}:{OH}:0:{y0},format=gray', c.W, OH, 'gray')]; L = Lock(G, y0, c.W, q, ref, ratio); L.run(); Q = partials(c, L.Q, y0, OH, L.PW, L.P); L.Q = Q; T = L.stability(range(n))
        if np.isfinite(T).any():
            st = np.abs(np.diff(T, axis=0)); print(f'cover against the real lettering: off by at most {np.nanmax(np.abs(T)):.1f} px, frame-to-frame p99 {np.nanpercentile(st, 99):.1f} px, worst {np.nanmax(st):.1f} px (of {c.W})')
            if np.nanpercentile(st, 99) > 2.5 or np.nanmax(np.abs(T)) > 9: bad('the cover is not steady enough')
        np.savez(lk, Q=Q, PW=L.PW, gain=gain, seen=~np.isnan(box[:, 0]), ref=ref); del G, L
    z = np.load(lk); Q, PW, gain, seen, ref = z['Q'], int(z['PW']), float(z['gain']), z['seen'], int(z['ref']); n = len(Q); hole = np.flatnonzero(seen & np.isnan(Q[:, 0, 0]))
    if len(hole): bad(f'plate visible but NOT covered in {len(hole)} frames: {hole[:12].tolist()}')
    cov = Cover(c, Q, PW, gain) if PW else None; logo = None; dur = n / c.fps
    if o.logo:
        t = [float(v) for v in o.times.split(',')] if o.times else [.3, .95, min(3.9, dur - 1.6), min(4.3, dur - 1.2)]; k0 = int(o.roof.split(':')[0]); roof = roof_track(c, o.roof, o.roof_clean, Q); np.savez(os.path.join(work, 'roof.npz'), x=roof[0], y=roof[1]); logo = Logo(c, Q, o.logo, roof, float(o.logo_x) if o.logo_x else None, o.logo_w, t, k0)
    vis = np.flatnonzero(~np.isnan(Q[:, 0, 0]) & (Q[:, :, 0].min(1) < c.W - 3) & (Q[:, :, 0].max(1) > 3)); pk = set(np.linspace(vis[0], vis[-1], 12).astype(int).tolist()) if len(vis) else set(); pk |= {int(v) for v in np.r_[vis[:2], vis[-4:]]}; lkf = {int(x * c.fps) for x in (np.array([.55, .85]) * (t[1] - t[0]) + t[0]).tolist() + [t[1] + .8, (t[1] + t[2]) / 2, t[2] + .6 * (t[3] - t[2]), t[3] + .1]} if logo else set(); SP, SL, Y = [], [], []
    enc = None if o.preview else subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{c.W}x{c.H}', '-r', c.rate, '-i', '-', '-an', '-vf', 'scale=out_color_matrix=bt709:in_range=pc:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries', c.prim if c.prim in ('bt709', 'smpte432') else 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart', o.out], stdin=subprocess.PIPE)
    k = -1
    for k, f in c.read():
        if o.preview and k not in pk | lkf: continue
        f = f.copy()
        if logo: logo.draw(f, k)
        if cov: cov.draw(f, k)
        if cov and not np.isnan(Q[k, 0, 0]): Y.append((k, leftover(f, Q[k])))
        if enc: enc.stdin.write(f.tobytes())
        if cov and k in pk:
            q = Q[k]; cy = int(np.clip(q[:, 1].mean() - 300, 0, c.H - 600)); cx = int(np.clip(q[:, 0].mean() - 600, 0, c.W - 1200)); s = cv2.resize(f[cy:cy + 600, cx:cx + 1200], (600, 300), interpolation=cv2.INTER_AREA); cv2.putText(s, str(k), (8, 26), 0, .8, (0, 255, 0), 2); SP.append(s)
        if k in lkf: s = cv2.resize(f, (c.W * 640 // c.H, 640), interpolation=cv2.INTER_AREA); cv2.putText(s, f'{k / c.fps:.2f}s', (8, 26), 0, .8, (0, 255, 0), 2); SL.append(s)
    if enc: enc.stdin.close(); enc.wait()
    if k + 1 != n: bad(f'read {k + 1} frames, expected {n}')
    y = [a for a in Y if a[1]]; print(f'plate yellow left in {len(Y)} checked frames:', 'none' if not y else y[:8])
    if y: bad(f'plate still showing in {len(y)} frames')
    while len(SP) % 3: SP.append(np.zeros((300, 600, 3), np.uint8))
    sp = os.path.join(work, 'plate.jpg'); SP and cv2.imwrite(sp, np.vstack([np.hstack(SP[i:i + 3]) for i in range(0, len(SP), 3)])); SP and print('look at:', sp)
    if SL: sl = os.path.join(work, 'logo.jpg'); cv2.imwrite(sl, np.hstack(SL)); print('look at:', sl)
    print(('preview only' if o.preview else f'wrote {o.out} ({n} frames)') + (' -- CHECK THE !! LINES' if BAD else (' -- sampled frames only' if o.preview else ' -- all checks passed'))); sys.exit(2 if BAD else 0)
if __name__ == '__main__': main()
