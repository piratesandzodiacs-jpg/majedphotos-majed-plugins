#!/usr/bin/env python3
"""The garage's fixed ending: the last shot keeps moving, goes soft, fog rolls in, the garage badge drops in from above.

Never a black card. The owner's song runs to the last frame and no effect sounds in here.
    python3 -I garage_end.py CLIP.mov OUT.png --t 1.5          # still of the ending over a clip's last frame
From a renderer:
    E = End(); frame = E.draw(shot_frame, seconds)              # shot_frame: 2160x3840 BGR uint8, the last shot still
                                                                # playing; seconds counts from the start of the ending
Keep feeding moving frames (slow the clip and blend neighbours if it is short). About 2.2 s long.
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, numpy as np

W, H = 2160, 3840
LOGO = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'garage-logo.png')


def cloud(seed):
    """soft cloud that repeats at its edges, so it can drift without a seam"""
    g = np.random.default_rng(seed); o = np.zeros((960, 960), np.float32)
    for n, a in ((3, 1.), (6, .55), (12, .3), (24, .16)):
        q = np.pad(g.random((n, n)).astype(np.float32), 2, mode='wrap'); k = 960 // n
        o += a * cv2.resize(q, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)[2 * k:-2 * k, 2 * k:-2 * k]
    return (o - o.min()) / (o.max() - o.min())


class End:
    def __init__(s, badge_y=1240, badge_w=780):
        """badge_y: where the badge's middle stops; put it on a calm area above the car's roof"""
        s.y, s.w = badge_y, badge_w; s.c = cloud(5), cloud(11); s.gr = np.linspace(0, 1, 960, dtype=np.float32)[:, None]
        g = cv2.imread(LOGO, cv2.IMREAD_UNCHANGED); a = g[..., 3]; r, c = np.where(a.max(1) > 8)[0], np.where(a.max(0) > 8)[0]
        g = g[r[0]:r[-1] + 1, c[0]:c[-1] + 1].astype(np.float32); s.a = g[..., 3] / 255; s.g = g[..., :3] * s.a[..., None]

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
        return np.clip(o + .5, 0, 255).astype(np.uint8)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('clip'); p.add_argument('out'); p.add_argument('--t', type=float, default=1.5); p.add_argument('--y', type=int, default=1240); a = p.parse_args()
    v = cv2.VideoCapture(a.clip); n = int(v.get(cv2.CAP_PROP_FRAME_COUNT)); v.set(cv2.CAP_PROP_POS_FRAMES, max(0, n - 3)); ok, f = v.read()
    if not ok: sys.exit('could not read the clip')
    cv2.imwrite(a.out, End(a.y).draw(cv2.resize(f, (W, H)), a.t))
