#!/usr/bin/env python3
"""The garage's fixed lettering, and the camera moves between shots.

Lettering (4K portrait frames, 2160x3840, BGR uint8):
    small yellow line + big yellow line, slanted, black sides, one shine pass; white words arrive one by one.
    python3 -I garage_title.py CLIP.mov OUT.png --top BUMPER --big PAINTING --line "inside the garage." --t 1.5
From a renderer:
    T = Title('BUMPER', 'PAINTING', 'inside the garage.', out=3.5); frame = T.draw(frame, seconds)
    frame = move('up'|'left'|'zoom'|'spin', shot_a_frame, shot_b_frame, p0, p1)   # p = ease(progress) at shutter open / close
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 2160, 3840
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'fonts', 'Anton-Regular.ttf')
YELLOW, BLACK, WHITE = np.float32([0, 204, 255]), np.float32([13, 12, 12]), np.float32([250, 252, 253])
FT = 1 / 30


def flat(text, cap, track=0., skew=0.):
    """one line of type as a soft mask; cap = height of the capitals. Returns mask, left edge, baseline, width"""
    f0 = ImageFont.truetype(FONT, 1000); f = ImageFont.truetype(FONT, int(round(cap * 1000 / -f0.getbbox('H', anchor='ls')[1])))
    d = ImageDraw.Draw(Image.new('L', (8, 8))); adv = [d.textlength(c, font=f) + track * cap for c in text]
    pad = int(cap * .45) + 20; h = int(cap * 1.45) + 2 * pad; base = pad + int(cap * 1.12)
    im = Image.new('L', (int(sum(adv)) + 2 * pad, h)); d = ImageDraw.Draw(im); x = pad
    for c, a in zip(text, adv): d.text((x, base), c, font=f, fill=255, anchor='ls'); x += a
    m = np.asarray(im, np.float32) / 255
    if skew: t = np.tan(np.deg2rad(skew)); m = cv2.warpAffine(m, np.float32([[1, -t, t * base], [0, 1, 0]]), (m.shape[1], h), flags=cv2.INTER_CUBIC).clip(0, 1)
    return m, pad, base, sum(adv)


def over(f, x0, y0, col, a):
    h, w = a.shape; X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if X1 <= X0 or Y1 <= Y0: return
    q = (slice(Y0 - y0, Y1 - y0), slice(X0 - x0, X1 - x0)); A = a[q][..., None]; c = col if np.ndim(col) == 1 else col[q]
    f[Y0:Y1, X0:X1] = np.clip(f[Y0:Y1, X0:X1] * (1 - A) + c * A + .5, 0, 255).astype(np.uint8)


def soft(a, s, k=.125):
    return cv2.resize(cv2.GaussianBlur(cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), (0, 0), s), (a.shape[1], a.shape[0]))


class Title:
    """start / shine / words / step / out are seconds. The words begin to leave at `out` and are gone 1/6 s later."""
    def __init__(s, top, big, line, cx=1050, by=2800, cap=400, start=.22, shine=.95, words=.78, step=.17, out=2.3):
        s.start, s.shine, s.words, s.step, s.out, s.cx, s.by = start, shine, words, step, out, cx, by
        while flat(big, cap, 0, 13.)[3] > 1700: cap -= 5
        rows = [(flat(big, cap, 0, 13.), 0)] + ([(flat(top, cap * .517, -.01, 13.), -cap * 1.045)] if top else [])
        wd = int(max(r[0].shape[1] for r, _ in rows)) + 200; ht = int(cap * 2.4) + 400; s.ax, s.ay = wd / 2, ht - 200; F = np.zeros((ht, wd), np.float32)
        for (m, px, bs, tot), dy in rows:
            x0, y0 = int(round(wd / 2 - px - tot / 2)), int(round(s.ay + dy - bs)); xa, xb, ya, yb = max(0, x0), min(wd, x0 + m.shape[1]), max(0, y0), min(ht, y0 + m.shape[0])
            F[ya:yb, xa:xb] = np.maximum(F[ya:yb, xa:xb], m[ya - y0:yb - y0, xa - x0:xb - x0])
        s.F, s.A = F, F.copy()
        for i in range(2, 21, 2): s.A = np.maximum(s.A, cv2.warpAffine(F, np.float32([[1, 0, i], [0, 1, i * .8]]), (wd, ht)))
        g = np.linspace(0, 1, ht, dtype=np.float32)[:, None, None]; s.C = (YELLOW * (1.03 - .12 * g)).clip(0, 255) * F[..., None] + BLACK * (1 - F[..., None])
        ys, xs = np.nonzero(F > .5); yy, xx = np.mgrid[0:ht, 0:wd].astype(np.float32); gx = np.clip((xx - xs.min()) / (xs.max() - xs.min()), 0, 1); gy = np.clip((yy - ys.min()) / (s.ay - ys.min()), 0, 1); s.u = (gx + .3 * (1 - gy)) / 1.3
        s.w = []; x = 0; lc = 100
        for w in line.split(): m = flat(w, lc, .012); s.w.append((m[0], m[1], m[2], x)); x += m[3] + lc * .55
        s.lx, s.ly = int(cx - rows[0][0][3] / 2 + 40), by + 250

    def draw(s, f, t):
        f = f.copy(); s._title(f, t); s._words(f, t); return f

    def _title(s, f, t):
        d = t - s.start; x = (t - s.out) / FT
        if d < 0 or x >= 5: return
        if d < 4 * FT: op, z = (.25, 0, .2, 0)[int(d / FT + 1e-6)], 1.3                 # two faint blinks, then it lands
        else: op, z = 1., 1 + .232 * (1 - min((d - 4 * FT) / .27, 1)) ** 2.6
        up = 0
        if x >= 3: op *= (.5, .15)[int(x - 3)]; up = (14, 60)[int(x - 3)]; z *= 1.04 if x < 4 else 1.12
        if op <= 0: return
        h, w = s.A.shape; x0, y0 = int(s.cx - z * s.ax), int(s.by - z * s.ay - up * 4); M = np.float32([[z, 0, s.cx - z * s.ax - x0], [0, z, s.by - z * s.ay - up * 4 - y0]]); sz = (int(w * z) + 2, int(h * z) + 2)
        a = cv2.warpAffine(s.A, M, sz, flags=cv2.INTER_CUBIC).clip(0, 1); c = cv2.warpAffine(s.C, M, sz); q = (t - s.shine) / .36
        if 0 < q < 1.25: b = np.exp(-((cv2.warpAffine(s.u, M, sz) - (-.25 + 1.5 * q)) / .17) ** 2) * cv2.warpAffine(s.F, M, sz).clip(0, 1); c = c + (np.float32([225, 250, 255]) - c) * (b * .85)[..., None]
        if d < 4 * FT or op < 1: a = cv2.GaussianBlur(a, (0, 0), 9)
        over(f, x0, y0 + 10, np.float32([16, 14, 14]), soft(a, 5) * .5 * op); over(f, x0, y0, c, a * op)

    def _words(s, f, t):
        o = (t - s.out) / (5 * FT)
        if o > 1: return
        o = max(o, 0); gone, L0, op0 = W * 1.05 * o ** 2.3, W * 1.05 * 2.3 * o ** 1.3 / (5 * FT) / 30, 1 - .75 * o ** 2; r = np.deg2rad(1.9); cr, sr = np.cos(r), np.sin(r)
        for i, (m, px, bs, x) in enumerate(s.w):
            d = t - s.words - i * s.step
            if d < 0: continue
            e = 1 - (1 - min(d / .13, 1)) ** 2; op = min(d / .09 + .15, 1) * op0; L = int(L0 + (1 - e) * 150); ex = L + 30; bx, by = s.lx + x * cr - 70 * (1 - e) + gone, s.ly + x * sr; X, Y = int(np.floor(bx)), int(np.floor(by)); h, w = m.shape
            A = np.float32([[cr, -sr, ex + px - px * cr + bs * sr + bx - X], [sr, cr, 30 + bs - px * sr - bs * cr + by - Y]]); a = cv2.warpAffine(m, A, (w + 2 * ex, h + 60), flags=cv2.INTER_CUBIC).clip(0, 1)
            if L >= 3: a = cv2.blur(a, (L, 1), borderType=cv2.BORDER_CONSTANT)
            over(f, X - ex - px, Y - 24 - bs, np.float32([16, 12, 14]), np.clip(cv2.GaussianBlur(a, (0, 0), 13) * 1.25, 0, 1) * .62 * op); over(f, X - ex - px, Y - 30 - bs, WHITE, a * op)


# ---- camera moves between two shots: 26 frames at 60 fps, 13 each side of the cut ----
def ease(t): return 0. if t <= 0 else 1. if t >= 1 else 8 * t ** 4 if t < .5 else 1 - 8 * (1 - t) ** 4


def _aff(z=1., r=0., dx=0., dy=0.): M = cv2.getRotationMatrix2D((W / 2, H / 2), r, z); M[0, 2] += dx; M[1, 2] += dy; return M


def _warp(f, M, b=cv2.BORDER_REFLECT_101): return cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=b)


def shutter(f, z=0., r=0., dx=0., dy=0.):
    """real shutter blur: the frame averaged along its own movement (32 steps by doubling, so no ghost copies)"""
    if max(abs(z) * H / 2, abs(np.radians(r)) * H / 2, abs(dx), abs(dy)) < 1.5: return f
    f = (_warp(f, _aff(np.exp(-z / 2), -r / 2)) if z or r else f).astype(np.float32)
    for q in range(5): e = 2. ** q / 32; f = (f + _warp(f, _aff(np.exp(z * e), r * e, dx * e, dy * e), cv2.BORDER_REPLICATE)) / 2
    return np.clip(f, 0, 255).astype(np.uint8)


def move(kind, a, b, p0, p1):
    p, v, first = (p0 + p1) / 2, p1 - p0, p0 + p1 < 1
    if kind in ('up', 'left'):
        ax = int(kind == 'left'); D = (H, W)[ax]; o = int(round(p * D)); f = np.concatenate([a, b], ax); f = np.ascontiguousarray(f[:, o:o + W] if ax else f[o:o + H])
        return shutter(f, dx=-v * D * .8 * ax, dy=-v * D * .8 * (1 - ax))
    if kind == 'zoom': L = np.log(2.6); return shutter(_warp(a if first else b, _aff(np.exp(p * L if first else -(1 - p) * L * .3))), z=v * L * (1 if first else .55))
    return shutter(_warp(a if first else b, _aff(1 + .25 * np.sin(np.pi * p), 70. * (p if first else p - 1))), r=v * 70.)


if __name__ == '__main__':
    import garage_plate as g
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); q.add_argument('clip'); q.add_argument('out'); q.add_argument('--top', default=''); q.add_argument('--big', required=True); q.add_argument('--line', default=''); q.add_argument('--t', type=float, default=1.5); q.add_argument('--by', type=int, default=2800); o = q.parse_args()
    c = g.Clip(o.clip); f = next(f for _, f in c.read(vf=f'scale={W}:{H}', w=W, h=H, start=int(o.t * c.fps), count=1)); cv2.imwrite(o.out, Title(o.top, o.big, o.line, by=o.by, out=o.t + 1).draw(f, o.t)); print('saved', o.out)
