#!/usr/bin/env python3
"""Year-end opening for the garage: the twelve months pass with the garage's own cars inside the letters, then the year, then the camera
flies through its last digit into the next clip. Letters are drawn from the font's outline at every size, so they stay sharp at any zoom.
  python3 garage_year.py OPENING.json OUT.jpg t t t ..      preview frames (seconds)
OPENING.json: {"year":"2026","months":[[clip,start_s,cx,cy,zoom] x12],"inside":[clip,start_s,cx,cy,zoom],"land":[clip,start_s]}"""
import sys, os, json; HERE = os.path.dirname(os.path.abspath(__file__)); G = os.environ.get('GARAGE', HERE); sys.path.insert(0, G)
import numpy as np, cv2, garage_plate as g
from fontTools.ttLib import TTFont; from fontTools.pens.recordingPen import DecomposingRecordingPen
W, H = 2160, 3840; MON = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split(); _F = TTFont(os.path.join(os.path.dirname(G), 'assets/fonts/Anton-Regular.ttf')); _S = _F.getGlyphSet(); _C = _F.getBestCmap(); CAP = _F['OS/2'].sCapHeight or 1434
CY = 1850; FIRST, STEP, YEAR, GROW, LAND = 0.40, 0.1818, 2.40, 2.82, 4.14   # seconds: first month, each month, the year appears, it starts to grow, we are through
def outline(ch):
    p = DecomposingRecordingPen(_S); _S[_C[ord(ch)]].draw(p); out, cur = [], []
    for op, a in p.value:
        if op == 'moveTo': cur = [a[0]]
        elif op == 'lineTo': cur.append(a[0])
        elif op == 'qCurveTo':
            q = [cur[-1], *a]; pts = q[1:-1]; s = np.float64(q[0])
            for i, c in enumerate(pts):
                e = np.float64(q[-1]) if i == len(pts) - 1 else (np.float64(c) + pts[i + 1]) / 2; t = np.linspace(0, 1, 25)[1:, None]; cur += list((1 - t) ** 2 * s + 2 * t * (1 - t) * np.float64(c) + t * t * e); s = e
        elif op == 'curveTo':
            s, c1, c2, e = np.float64([cur[-1], *a]); t = np.linspace(0, 1, 33)[1:, None]; cur += list((1 - t) ** 3 * s + 3 * t * (1 - t) ** 2 * c1 + 3 * t * t * (1 - t) * c2 + t ** 3 * e)
        elif op in ('closePath', 'endPath') and cur: out.append(np.float64(cur)); cur = []
    return out, _S[_C[ord(ch)]].width
def word(t, cap, cy=CY, slant=.176):
    """polygons per letter in frame pixels, centred"""
    k = cap / CAP; x = 0; L = []
    for ch in t: o, w = outline(ch); L.append([np.c_[(p[:, 0] + x + p[:, 1] * slant) * k, -p[:, 1] * k] for p in o]); x += w * .985
    a = np.concatenate([p for l in L for p in l]); off = np.float64([W / 2 - (a[:, 0].min() + a[:, 0].max()) / 2, cy + cap / 2]); return [[p + off for p in l] for l in L]
def fit(t, cap, wide=1840):
    a = np.concatenate([p for l in word(t, cap) for p in l]); return word(t, min(cap, cap * wide / (a[:, 0].max() - a[:, 0].min())))
def mask(polys):
    m = np.zeros((H, W), np.uint8); P = [np.clip(np.round(p * 16), -2 ** 26, 2 ** 26).astype(np.int32) for p in polys]; cv2.fillPoly(m, P, 255, cv2.LINE_AA, 4); return m.astype(np.float32)[..., None] / 255
class Opening:
    def __init__(s, spec, path=lambda n: n): s.o = spec; s.p = path; s.r = {}; s.M = [mask(sum(fit(m, 1040), [])) for m in MON]; s.Y = fit(spec.get('year', '2026'), 900); s.back = mask(sum(s.Y[:-1], []))
    def clip(s, key, n, start, t):
        c = s.r.get(key)
        if c is None: q = g.Clip(s.p(n)); s.r = {k: v for k, v in s.r.items() if k in ('land', 'inside')}; c = s.r[key] = [q, q.read(w=W, h=H, start=int(start * q.fps)), -1, None]
        k = int(t * c[0].fps + 1e-6)
        while c[2] < k:
            try: _, c[3] = next(c[1])
            except StopIteration: c[1] = iter(())
            c[2] += 1
        return c[3]
    def inside(s, key, e, t): n, st, cx, cy, z = e; f = s.clip(key, n, st, t); z = z * (1 + .05 * t); return cv2.warpAffine(f, np.float32([[z, 0, W / 2 - z * cx], [0, z, CY - z * cy]]), (W, H), flags=cv2.INTER_AREA if z < 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101).astype(np.float32)
    def draw(s, t):
        """frame at t seconds, black outside the letters; from LAND on it is simply the next clip"""
        if t < YEAR: i = 0 if t < FIRST else min(11, 1 + int((t - FIRST) / STEP + 1e-6)); a = 0 if i == 0 else FIRST + (i - 1) * STEP; return (s.inside(i, s.o['months'][i], t - a) * s.M[i] + .5).astype(np.uint8)
        n, st = s.o['land']; land = lambda: s.clip('land', n, st, max(0, t - 3.42))
        if t >= LAND: return land().copy()
        pic = s.inside('inside', s.o['inside'], t - YEAR) if t < 3.42 else land().astype(np.float32); last = s.Y[-1]; p = min(1, max(0, (t - GROW) / (LAND - GROW))); z = float(np.exp(np.log(46) * p ** 1.45))
        a = np.concatenate(last); w = a[:, 0].max() - a[:, 0].min(); h = a[:, 1].max() - a[:, 1].min(); c = np.float64([a[:, 0].min() + w * .175, a[:, 1].min() + h * .52]); q = min(1, p * 1.25); q = q * q * (3 - 2 * q); d = c + (np.float64([W / 2, H / 2]) - c) * q; big = mask([(x - c) * z + d for x in last]) if z > 1.001 else mask(last)
        return (pic * np.maximum(big, s.back) + .5).astype(np.uint8)
if __name__ == '__main__':
    j = json.load(open(sys.argv[1])); o = Opening(j, lambda n: n if os.path.isabs(n) else os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), n)); R = [cv2.putText(cv2.resize(o.draw(float(t)), (270, 480), interpolation=cv2.INTER_AREA), t, (5, 20), 0, .6, (0, 255, 0), 2) for t in sys.argv[3:]]
    while len(R) % 8: R.append(R[0] * 0)
    cv2.imwrite(sys.argv[2], np.vstack([np.hstack(R[i:i + 8]) for i in range(0, len(R), 8)]))
