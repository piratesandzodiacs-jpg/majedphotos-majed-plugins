"""The garage lettering as solid 3D letters: real thickness, sides lit by their own direction, a bevel on the face, a soft shadow.
Line3D(text, cap, cy, colour, t).draw(frame, t, left) works like garage_words.Line: it swings in, settles and keeps turning a little.
solid(polys, centre, ax, ay, depth, colour) -> x0, y0, bgr, alpha      angles in degrees, polys in 2160x3840"""
import numpy as np, cv2, garage_year as Y
W, H = 2160, 3840; FOC = 4600.; LIGHT = np.float64([-.42, -.78, -.46]); LIGHT /= np.linalg.norm(LIGHT); eo = lambda x: 1 - (1 - min(1, max(0, x))) ** 3
def solid(polys, c, ax, ay, depth, col, scale=1., shine=-1.):
    c = np.float64(c); a, b = np.radians(ax), np.radians(ay); R = np.float64([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]]) @ np.float64([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    def proj(p, z): q = np.c_[(p - c) * scale, np.full(len(p), z * scale)] @ R.T; k = FOC / (FOC + q[:, 2]); return q[:, :2] * k[:, None] + c
    P = [p if np.allclose(p[0], p[-1]) else np.r_[p, p[:1]] for p in polys]; F = [proj(p, 0.) for p in P]; B = [proj(p, depth) for p in P]; A = np.concatenate(F + B); x0, y0 = np.floor(A.min(0) - 6).astype(int); x1, y1 = np.ceil(A.max(0) + 6).astype(int); x0, y0, x1, y1 = max(-400, x0), max(0, y0), min(W + 400, x1), min(H, y1)
    if x1 - x0 < 8 or y1 - y0 < 8: return None
    s = 2; I = np.zeros(((y1 - y0) * s, (x1 - x0) * s, 3), np.uint8); M = np.zeros(I.shape[:2], np.uint8); o = np.float64([x0, y0]); T = lambda p: np.round((p - o) * s * 16).astype(np.int32); col = np.float64(col); warm = np.float64([.62, .80, 1.]) if col[0] < 60 else np.float64([1., .97, .94]); area = sum((lambda q: ((q[:-1, 0] * q[1:, 1] - q[1:, 0] * q[:-1, 1]).sum()))(p) for p in P); sg = np.sign(area)
    Q = []
    for p, f, k in zip(P, F, B):
        d = np.diff(p, axis=0); n = np.c_[d[:, 1], -d[:, 0], np.zeros(len(d))] * sg; n /= np.linalg.norm(n, axis=1)[:, None] + 1e-9; n = n @ R.T; l = np.clip(n @ LIGHT, 0, 1); fi, bi = T(f), T(k); e = f[1:] - f[:-1]; g = k[:-1] - f[:-1]; vis = (e[:, 0] * g[:, 1] - e[:, 1] * g[:, 0]) * sg < 0
        for j in np.where(vis)[0]: Q.append((l[j], np.array([fi[j], fi[j + 1], bi[j + 1], bi[j]])))
    for l, q in Q: v = np.clip(col * warm * (.20 + .46 * l), 0, 255); cv2.fillConvexPoly(I, q, v.tolist(), cv2.LINE_8, 4); cv2.fillConvexPoly(M, q, 255, cv2.LINE_8, 4); cv2.polylines(I, [q], True, v.tolist(), 1, cv2.LINE_8, 4); cv2.polylines(M, [q], True, 255, 1, cv2.LINE_8, 4)
    m = np.zeros(M.shape, np.uint8); cv2.fillPoly(m, [T(f) for f in F], 255, cv2.LINE_8, 4); h, w = y1 - y0, x1 - x0; I = cv2.resize(I, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32); M = cv2.resize(cv2.bitwise_or(M, m), (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255; m = cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    side = I / np.maximum(cv2.resize((cv2.bitwise_and(cv2.UMat(np.uint8(M * 255)), 255)).get(), (w, h)).astype(np.float32)[..., None] / 255, .25); side = np.minimum(side, 255); f_ = cv2.GaussianBlur(m, (0, 0), 3.2); gx, gy = cv2.Sobel(f_, cv2.CV_32F, 1, 0) / 8, cv2.Sobel(f_, cv2.CV_32F, 0, 1) / 8; bev = np.clip(-(gx * LIGHT[0] + gy * LIGHT[1]) * -5.2, -1, 1); yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]; face = np.clip(R[:, 2] @ -LIGHT, .4, 1) / .46; lum = (1.05 - .20 * yy) * np.clip(.93 + .07 * face, .85, 1.08)
    fc = np.float32(col) * lum[..., None]; fc = fc + np.maximum(bev, 0)[..., None] * (255 - fc) * .75; fc = fc * (1 - np.maximum(-bev, 0)[..., None] * .42)
    if shine >= 0: xx = np.arange(w, dtype=np.float32)[None] / w; fc = fc + (np.exp(-((xx + yy * .16 - (-.1 + 1.3 * shine)) / .05) ** 2) * 150)[..., None]
    return x0, y0, np.clip(side * (1 - m[..., None]) + np.clip(fc, 0, 255) * m[..., None], 0, 255), M
def paste(f, S, al=1., shadow=.55):
    if S is None or al <= 0: return
    x0, y0, I, M = S; p = 40; M = cv2.copyMakeBorder(M, 0, p, 0, p, cv2.BORDER_CONSTANT); I = cv2.copyMakeBorder(I, 0, p, 0, p, cv2.BORDER_CONSTANT); h, w = M.shape; a, b, c, d = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if c <= a or d <= b: return
    sh = np.clip(cv2.GaussianBlur(np.roll(M, (20, 14), (0, 1)), (0, 0), 13), 0, 1) * shadow; s_ = np.s_[b - y0:d - y0, a - x0:c - x0]; z = f[b:d, a:c].astype(np.float32) * (1 - sh[s_][..., None] * al); m = M[s_][..., None] * al; f[b:d, a:c] = np.clip(z * (1 - m) + I[s_] * m + .5, 0, 255).astype(np.uint8)
class Line3D:
    def __init__(s, text, cap, cy, col, t, wide=1780): q = sum(Y.fit(text.upper(), cap, wide), []); a = np.concatenate(q); s.q = [p + [0, cy - Y.CY] for p in q]; s.c = [W / 2, cy]; s.d = min(cap, float(np.ptp(a[:, 1]))) * .42; s.t, s.col = t, col
    def draw(s, f, t, left):
        n = t - s.t
        if n < 0 or left <= 0: return
        e = eo(n / .34); over = .10 * np.exp(-((n - .20) / .07) ** 2); sway = np.sin((t * .55) * 2 * np.pi * .8); ay = 66 * (1 - e) - 13 + 5 * sway; ax = -13 + 2 * np.cos(t * 2.1) + 24 * (1 - e); k = (.72 + .28 * e) * (1 + over); g = min(1, max(0, 1 - left / .12)); ay -= 60 * g * g; paste(f, solid(s.q, s.c, ax, ay, s.d, s.col, k, (n - .45) / .5 if .45 <= n <= .95 else -1.), min(1, n / .05) * min(1, left / .08))
