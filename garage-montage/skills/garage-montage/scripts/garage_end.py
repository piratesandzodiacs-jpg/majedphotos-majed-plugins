#!/usr/bin/env python3
"""The garage's fixed ending: the last shot keeps moving, goes soft, fog rolls in, the garage logo comes in two steps.

The Corvette with the red line drops in alone and flashes; then the yellow name shoots out from behind it, letter by letter,
locks in front of it with a second flash, and one shine runs over the whole logo. Put both flashes on beats of the song.

Never a black card. The owner's song runs to the last frame and no effect sounds in here.
    python3 -I garage_end.py CLIP.mov OUT.png --t 1.5          # still of the ending over a clip's last frame
From a renderer:
    E = End(land=.55, lock=.54); frame = E.draw(shot_frame, seconds)              # shot_frame: 2160x3840 BGR uint8, the last shot still
                                                                # playing; seconds counts from the start of the ending;
                                                                # Corvette stands at `land`, name locks `lock` later
Keep feeding moving frames (slow the clip and blend neighbours if it is short). About 2.2 s long.
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, numpy as np

W, H = 2160, 3840
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets')
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)


def dec(n, t): return float(np.exp(-n / t)) if n >= 0 else 0.


def cloud(seed):
    """soft cloud that repeats at its edges, so it can drift without a seam"""
    g = np.random.default_rng(seed); o = np.zeros((960, 960), np.float32)
    for n, a in ((3, 1.), (6, .55), (12, .3), (24, .16)):
        q = np.pad(g.random((n, n)).astype(np.float32), 2, mode='wrap'); k = 960 // n
        o += a * cv2.resize(q, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)[2 * k:-2 * k, 2 * k:-2 * k]
    return (o - o.min()) / (o.max() - o.min())


class End:
    def __init__(s, badge_y=1240, badge_w=780, land=.55, lock=.54):
        """badge_y: where the badge's middle stops; put it on a calm area above the car's roof"""
        s.y, s.w = badge_y, badge_w; s.c = cloud(5), cloud(11); s.gr = np.linspace(0, 1, 960, dtype=np.float32)[:, None]
        s.land, s.lock = land * 60, lock * 60
        g = cv2.imread(os.path.join(ASSETS, 'garage-emblem.png'), cv2.IMREAD_UNCHANGED).astype(np.float32); s.a = g[..., 3] / 255; s.g = g[..., :3] * s.a[..., None]
        l = np.load(os.path.join(ASSETS, 'garage-name.npz')); s.l = l['a'].astype(np.float32) / 255; s.ly = int(l['y']); s.lx = [float(np.nonzero(q.max(0) > .5)[0][[0, -1]].mean()) for q in s.l]

    def fog(s, t):
        """how thick the fog is: heavy along the floor, thin wisps over the car"""
        def at(n, dx, dy):
            q = np.take(np.take(n, (np.arange(960) + int(dy // 1)) % 960, 0), (np.arange(540) + int(dx // 1)) % 960, 1)
            return cv2.warpAffine(q, np.float32([[1, 0, -(dx % 1)], [0, 1, -(dy % 1)]]), (540, 960), borderMode=cv2.BORDER_REPLICATE)
        c = np.clip((.6 * at(s.c[0], 46 * t + 80, 10 * t) + .4 * at(s.c[1], 400 - 70 * t, 16 * t) - .30) / .42, 0, 1); c = c * c * (3 - 2 * c)
        return c * (.20 + .62 * np.clip((s.gr - .42) / .40, 0, 1) ** 1.2) + .16 * np.clip((s.gr - .60) / .3, 0, 1)

    def top(s, t):
        """height of the badge's middle: falls in, settles a little, stands still"""
        return s.y - (s.y + 660) * np.exp(-t * 9.5) * np.cos(min(t, .6) * 7.5) if t >= 0 else -900.

    def draw(s, f, t):
        e = min(1., t / .37); e = e * e * (3 - 2 * e); o = f.astype(np.float32)
        if e > 0:
            d = cv2.GaussianBlur(cv2.resize(f, (540, 960), interpolation=cv2.INTER_AREA).astype(np.float32), (0, 0), max(.3, 4.6 * e))
            m = min(1., t / .1); o = o * (1 - m) + cv2.resize(d, (W, H), interpolation=cv2.INTER_CUBIC) * m
        A = cv2.resize(s.fog(t), (W, H), interpolation=cv2.INTER_CUBIC)[..., None] * min(1., t / .57); o = o * (1 - A) + np.float32([226, 223, 219]) * A
        u = t - .1
        if u >= 0:
            h0, w0 = s.a.shape; c = s.w / w0; v = abs(s.top(u + .004) - s.top(u - .004)); n = 1 if v < 2 else int(min(33, max(9, v / 4))); C = np.zeros((H, W, 3), np.float32); X = np.zeros((H, W), np.float32)
            # start small enough for a clean edge, then place it n times along its own fall: true shutter blur
            k = min(1., c); g, a = (cv2.resize(q, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) for q in (s.g, s.a)); c /= k; h0, w0 = a.shape
            for i in range(n):
                M = np.float32([[c, 0, W / 2 - w0 * c / 2], [0, c, s.top(u + (i - (n - 1) / 2) / n / 120) - h0 * c / 2]])
                C += cv2.warpAffine(g, M, (W, H), flags=cv2.INTER_LINEAR) / n; X += cv2.warpAffine(a, M, (W, H), flags=cv2.INTER_LINEAR) / n
            S = cv2.resize(cv2.GaussianBlur(cv2.resize(X, (540, 960), interpolation=cv2.INTER_AREA), (0, 0), 11), (W, H))[..., None] * .8
            o = o * (1 - S) + np.float32([26, 24, 24]) * S; o = o * (1 - X[..., None]) + C
        n = t * 60 - s.land
        return np.clip((s.name(o, n, s.top(u)) if n >= -1 else o) + .5, 0, 255).astype(np.uint8)

    def name(s, q, n, cy):
        """n = frames (at 60) since the Corvette stands still; cy = its middle now"""
        lock, c, h0 = s.lock, s.w / s.a.shape[1], s.a.shape[0]; bw, bh = min(W, int(s.w * 1.45) // 2 * 2), int(h0 * c * 2.4) // 2 * 2; X0, Y0 = (W - bw) // 2, int(np.clip(cy - bh / 2, 0, H - bh)); ox, oy = W / 2 - s.w / 2 - X0, cy - h0 * c / 2 - Y0
        em = cv2.warpAffine(s.a, np.float32([[c, 0, ox], [0, c, oy]]), (bw, bh), flags=cv2.INTER_AREA); z = np.zeros((bh, bw), np.float32); mid = 950.; pop = 1 + .20 * dec(n - lock, 2.6)
        for a, cx in zip(s.l, s.lx):
            t0 = 9 + 9 * (1 - abs(cx - mid) / 880)
            if n <= t0: continue
            m = 6 if n < lock else 1
            for r in range(m):
                p = 1 - (1 - min(1, max(0, (n + (r - (m - 1) / 2) / m * .5 - t0) / (lock - 1 - t0)))) ** 3; x = mid + (cx - mid) * p * pop; k = c * (.75 + .25 * p) * pop
                z += cv2.warpAffine(a, np.float32([[k, 0, ox + x * c - cx * k], [0, k, oy + (s.ly + 50) * c - 50 * k]]), (bw, bh), flags=cv2.INTER_AREA) / m
        z = z.clip(0, 1); front = min(1, max(0, (n - lock + 3) / 3)); hide = 1 - em * (1 - front); R = q[Y0:Y0 + bh, X0:X0 + bw]
        R *= 1 - (cv2.GaussianBlur(z, (0, 0), 14) * .55 * (1 - em))[..., None]
        for m, col in (cv2.GaussianBlur(cv2.dilate(z, np.ones((5, 5), np.uint8)), (0, 0), 1.) * .9, (12, 12, 13)), (z, (0, 204, 255)): m = (m * hide)[..., None]; R[:] = R * (1 - m) + np.float32(col) * m
        al = np.zeros((H, W), np.float32); al[Y0:Y0 + bh, X0:X0 + bw] = np.maximum(em, z); x, y = XX - W / 2, YY - cy; lit = lambda q, m: q + (255 - q) * (m[..., None] if np.ndim(m) else m)
        w = max(dec(n, 6.) * .75 if n >= 0 else .35, 0 if n < lock - 1 else dec(n - lock, 7.) if n >= lock else .45)
        if w > .01: b = np.exp(-(x / 900) ** 2 - (y / 520) ** 2) * .85 + np.exp(-(x / 1500) ** 2 - (y / 26) ** 2) * .95 + np.exp(-(x / 20) ** 2 - (y / 620) ** 2) * .45; q = lit(lit(lit(q, np.clip(b * w, 0, 1) * (1 - .55 * al)), .62 * w * al), .28 * w)
        for a0, D, am in (3, 20, .85), (lock + 7, 28, .98):
            p = (n - a0) / D
            if 0 < p < 1:
                e = x + .45 * y + s.w / 2 + 260 - p * (s.w + 520); q = q * (1 - (np.exp(-((e - 120) / 60) ** 2) + .8 * np.exp(-((e + 72) / 26) ** 2)) * al * .5)[..., None]; b = (np.exp(-(e / 46) ** 2) + .5 * np.exp(-((e + 120) / 18) ** 2)) * al * am
                q = lit(lit(q, b.clip(0, 1)), np.clip(cv2.resize(cv2.GaussianBlur(cv2.resize(b, (540, 960), interpolation=cv2.INTER_AREA), (0, 0), 9), (W, H)) * 1.5, 0, .8))
        k = np.exp(-((n - lock - 33) / 4.5) ** 2)
        if k > .02: gx, gy = x - s.w * .317, y + h0 * c * .48; b = np.exp(-(gx / (170 * k + 1)) ** 2 - (gy / 5) ** 2) + np.exp(-(gx / 5) ** 2 - (gy / (170 * k + 1)) ** 2) + .8 * np.exp(-(gx ** 2 + gy ** 2) / (26 * k + 1) ** 2); q = lit(q, np.clip(b * k, 0, 1))
        return q


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('clip'); p.add_argument('out'); p.add_argument('--t', type=float, default=1.5); p.add_argument('--y', type=int, default=1240); a = p.parse_args()
    v = cv2.VideoCapture(a.clip); n = int(v.get(cv2.CAP_PROP_FRAME_COUNT)); v.set(cv2.CAP_PROP_POS_FRAMES, max(0, n - 3)); ok, f = v.read()
    if not ok: sys.exit('could not read the clip')
    cv2.imwrite(a.out, End(a.y).draw(cv2.resize(f, (W, H)), a.t))
