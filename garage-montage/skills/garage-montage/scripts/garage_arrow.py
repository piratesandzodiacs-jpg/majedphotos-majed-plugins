"""A red arrow that lands on a spot of the car on the beat, its words on a red plate with a black edge above it, both carried by the car's own surface.
  T = track(clip, start_s, seconds, t_ref_s, (x, y))     positions in 2160x3840, one per source frame, t_ref counted from start_s
  A = Arrow("REMOVED"); A.draw(frame, point, offset, n, out)     n: frames since it starts (it lands at n = LAND), out: 1 .. 0 to leave
Start it LAND frames before a beat, and put a real sound on both: a swish when it starts, a hit when it lands."""
import numpy as np, cv2, garage_plate as g, garage_year as Y, garage_3d as D3
from scipy.ndimage import gaussian_filter1d as gf
W, H = 2160, 3840; LAND = 11; eo = lambda x: 1 - (1 - min(1, max(0, x))) ** 3
def track(clip, start, seconds, tref, pt, r=230):
    c = g.Clip(clip); v = [f.copy() for _, f in c.read(vf='scale=1080:1920:flags=area,format=gray', w=1080, h=1920, pix='gray', start=int(start * c.fps), count=int(seconds * c.fps) + 2)]; k0 = min(len(v) - 1, int(tref * c.fps)); p = np.float64(pt) / 2; m = np.zeros((1920, 1080), np.uint8); cv2.circle(m, (int(p[0]), int(p[1])), r, 255, -1); P0 = cv2.goodFeaturesToTrack(v[k0], 180, .008, 6, mask=m); R = np.zeros((len(v), 2)); R[k0] = p; w = 1.
    for d in (1, -1):
        q = P0.copy()
        for k in range(k0 + d, len(v) if d > 0 else -1, d):
            q2, _, _ = cv2.calcOpticalFlowPyrLK(v[k - d], v[k], q, None, winSize=(25, 25), maxLevel=4); M, inl = cv2.estimateAffinePartial2D(P0, q2, method=cv2.RANSAC, ransacReprojThreshold=1.6, maxIters=4000); w = min(w, float(inl.mean())); e = (P0[:, 0] @ M[:, :2].T + M[:, 2]).astype(np.float32); bad = np.hypot(*(e - q2[:, 0]).T) > 4; q2[bad, 0] = e[bad]; q = q2; R[k] = M[:, :2] @ p + M[:, 2]
    return gf(R * 2, 1.2, axis=0, mode='nearest'), w
class Arrow:
    def __init__(s, text, cap=118):
        ql = [l for l in Y.word(text.upper(), cap)]; q = sum(ql, []); a = np.concatenate(q); s.w, s.h = a[:, 0].max() - a[:, 0].min(), cap; mid = np.float64([(a[:, 0].min() + a[:, 0].max()) / 2, (a[:, 1].min() + a[:, 1].max()) / 2]); s.q = [p - mid for p in q]; s.ql = [[p - mid for p in l] for l in ql]; o = [a[:, 0].min() - 8, a[:, 1].min() - 8]; m = np.zeros((int(np.ptp(a[:, 1]) + 16), int(s.w + 16)), np.uint8); cv2.fillPoly(m, [np.round((p - o) * 16).astype(np.int32) for p in q], 255, cv2.LINE_AA, 4); s.m = m.astype(np.float32)[..., None] / 255
    def draw(s, o, P, off, n, out=1.):
        if n < 0 or out <= 0: return o
        P = np.float64(P); hw, hh = s.w / 2 + 48, s.h / 2 + 40; C = P + off; C[0] = min(max(C[0], hw + 70), W - hw - 70); C[1] = max(C[1], hh + 60); d = P - C; u = d / np.linalg.norm(d); k = min(hw / max(1e-6, abs(u[0])), hh / max(1e-6, abs(u[1]))); S = C + u * k; e = eo(n / LAND); tip = S + (P - S) * e
        lo = np.minimum(np.minimum(P, C - [hw, hh]), tip) - 100; hi = np.maximum(np.maximum(P, C + [hw, hh]), tip) + 100; x0, y0, x1, y1 = max(0, int(lo[0])), max(0, int(lo[1])), min(W, int(hi[0])), min(H, int(hi[1]))
        if x1 <= x0 or y1 <= y0: return o
        L = np.zeros((y1 - y0, x1 - x0), np.uint8); K = L.copy(); f = lambda v: tuple(int(round(z * 16)) for z in v - np.float64([x0, y0])); nn = np.array([-u[1], u[0]]); cv2.line(L, f(S), f(tip - u * 46), 255, 16, cv2.LINE_AA, 4); cv2.fillConvexPoly(L, np.array([f(tip), f(tip - u * 88 + nn * 38), f(tip - u * 88 - nn * 38)], np.int32), 255, cv2.LINE_AA, 4)
        if n >= LAND:   # the spot pulses for as long as the arrow stands
            for lag in (0, 15):
                k0 = n - LAND - lag
                if k0 >= 0: j = k0 % 30; Q = np.zeros_like(L); cv2.circle(Q, f(P), int((30 + 78 * eo(j / 26)) * 16), int(235 * max(0, 1 - j / 28)), 9, cv2.LINE_AA, 4); L = np.maximum(L, Q)
            cv2.circle(L, f(P), int(26 * min(1, (n - LAND + 1) / 4) * 16), 255, -1, cv2.LINE_AA, 4)
        g_ = eo((n - 1) / 9); sk = 28; cv2.fillConvexPoly(K, np.array([f(C + [-hw + sk, -hh * g_]), f(C + [hw + sk, -hh * g_]), f(C + [hw - sk, hh * g_]), f(C + [-hw - sk, hh * g_])], np.int32), 255, cv2.LINE_AA, 4)
        b = o[y0:y1, x0:x1].astype(np.float32); a = L.astype(np.float32) / 255 * out; k_ = K.astype(np.float32) / 255 * out; b *= 1 - cv2.GaussianBlur(np.maximum(a, k_), (0, 0), 10)[..., None] * .45; b = b * (1 - a[..., None]) + np.float32(D3.RED) * a[..., None]; kb = np.roll(k_, (22, 16), (0, 1))[..., None]; b = b * (1 - kb) + np.float32([12, 11, 11]) * kb; b = b * (1 - k_[..., None] * .96) + np.float32([26, 18, 196]) * k_[..., None] * .96; v = eo((n - 4) / 7) * out
        o[y0:y1, x0:x1] = np.clip(b + .5, 0, 255).astype(np.uint8)
        if v > 0: D3.paste(o, D3.solid([p + C for l in s.ql[:max(1, int((n - 4) * .8))] for p in l] or [p + C for p in s.q[:1]], C, -12, 50 * (1 - v / max(out, 1e-3)) - 14, s.h * .26, (253, 252, 250), .9 + .1 * v, side_col=(14, 10, 70)), v, .3)
        return o
def sweep(o, P, r, u):
    """a light runs once over the gloss black part around P: u 0 .. 1, r its reach in pixels; only the dark paint catches it"""
    if u <= 0 or u >= 1: return o
    x0, y0, x1, y1 = max(0, int(P[0] - r)), max(0, int(P[1] - r)), min(W, int(P[0] + r)), min(H, int(P[1] + r))
    if x1 - x0 < 9 or y1 - y0 < 9: return o
    z = o[y0:y1, x0:x1].astype(np.float32); yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); d = np.hypot(xx - P[0], yy - P[1]) / r; soft = np.clip((1 - d) / .35, 0, 1); lum = cv2.GaussianBlur(z.mean(2), (0, 0), 2); dark = np.clip((95 - lum) / 45, 0, 1); q = ((xx - P[0]) + (yy - P[1]) * .45) / r - (-1.5 + 3. * u); b = (np.exp(-(q / .16) ** 2) + .35 * np.exp(-(q / .42) ** 2)) * soft * dark; o[y0:y1, x0:x1] = np.clip(z + b[..., None] * np.float32([112, 118, 124]) + .5, 0, 255).astype(np.uint8); return o
