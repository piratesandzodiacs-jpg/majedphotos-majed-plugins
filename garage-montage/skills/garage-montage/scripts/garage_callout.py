"""The owner's thin callout (from his PPF reference): a white dot in a red ring on the part, a fine line that rises from it and runs level, small
white lettering typed on that line. Flat, no box, no arrow head, one fact per shot.
  C = Callout("REAR QUARTER PANEL"); C.draw(frame, point, offset, n, out)     offset: from the dot to the elbow; n: frames since it starts"""
import numpy as np, cv2, garage_year as Y
W, H = 2160, 3840; RED = np.float32((34, 26, 232)); WHITE = np.float32((253, 252, 250)); eo = lambda x: 1 - (1 - min(1, max(0, x))) ** 3
class Callout:
    def __init__(s, text, cap=88):
        s.cap = cap; L = Y.word(text.upper(), cap, slant=0.); a = np.concatenate(sum(L, [])); o = np.float64([a[:, 0].min(), a[:, 1].max()]); s.L = [[p - o for p in l] for l in L]; s.w = float(np.ptp(a[:, 0]))
    def draw(s, o, P, off, n, out=1.):
        if n < 0 or out <= 0: return o
        P = np.float64(P); E = P + off; d = 1 if off[0] >= 0 else -1; run = s.w + 70; E[0] = min(max(E[0], 70 + (run if d < 0 else 0)), W - 70 - (run if d > 0 else 0)); E[1] = min(max(E[1], s.cap + 90), H - 90); F = E + [d * run, 0]
        lo = np.minimum(np.minimum(P, F), E) - [90, s.cap + 90]; hi = np.maximum(np.maximum(P, F), E) + 90; x0, y0, x1, y1 = max(0, int(lo[0])), max(0, int(lo[1])), min(W, int(hi[0])), min(H, int(hi[1]))
        if x1 - x0 < 9 or y1 - y0 < 9: return o
        Wm = np.zeros((y1 - y0, x1 - x0), np.uint8); R = Wm.copy(); f = lambda v: tuple(int(round(z * 16)) for z in v - np.float64([x0, y0]))
        k = min(1, n / 6); cv2.circle(Wm, f(P), int(20 * eo(k) * 16), 255, -1, cv2.LINE_AA, 4); cv2.circle(R, f(P), int(40 * eo(k) * 16), 255, 8, cv2.LINE_AA, 4)
        j = (n - 6) % 34
        if n >= 6: Q = np.zeros_like(R); cv2.circle(Q, f(P), int((42 + 60 * eo(j / 30)) * 16), int(210 * max(0, 1 - j / 30)), 6, cv2.LINE_AA, 4); R = np.maximum(R, Q)
        g = eo((n - 5) / 11)
        if g > 0: cv2.line(Wm, f(P + (E - P) * min(1, 26 / max(1, np.linalg.norm(E - P)))), f(P + (E - P) * max(g, .05)), 255, 7, cv2.LINE_AA, 4)
        h = eo((n - 15) / 9)
        if h > 0: cv2.line(Wm, f(E), f(E + (F - E) * h), 255, 7, cv2.LINE_AA, 4)
        m = int(max(0, (n - 18) * .9))
        if m: tx = E[0] + 35 if d > 0 else F[0] + 35; base = np.float64([tx - x0, E[1] - 30 - y0]); cv2.fillPoly(Wm, [np.round((p + base) * 16).astype(np.int32) for l in s.L[:m] for p in l], 255, cv2.LINE_AA, 4)
        z = o[y0:y1, x0:x1].astype(np.float32); a = Wm.astype(np.float32) / 255 * out; r = R.astype(np.float32) / 255 * out; u = np.maximum(a, r); z *= 1 - np.clip(cv2.GaussianBlur(np.roll(u, (6, 5), (0, 1)), (0, 0), 9) * 1.5, 0, .62)[..., None]
        z = z * (1 - a[..., None]) + WHITE * a[..., None]; z = z * (1 - r[..., None]) + RED * r[..., None]; o[y0:y1, x0:x1] = np.clip(z + .5, 0, 255).astype(np.uint8); return o
