"""Clean, edge-exact cut-outs of the BMW, Chevrolet and Jeep logos (for the logo-reveal videos).

python3 cut_logos.py bmw|chevy|jeep <src image> <out.png> [preview.jpg]

bmw   white background -> the round badge is a circle: fit its outer rim, draw an anti-aliased disc.
chevy tiny fake-checkerboard JPEG -> the bowtie is 12 straight sides; corners read off a gridded zoom.
jeep  fake checkerboard, letters ringed by a black outline -> alpha read from how dark each edge
      pixel is (sub-pixel edges), counters of e / p / (R) opened back up.
Edge colours are refilled from inside so no background bleeds in.
"""
import sys, math
import numpy as np, cv2

kind, src, out = sys.argv[1:4]
prev = sys.argv[4] if len(sys.argv) > 4 else None
img = cv2.cvtColor(cv2.imread(src), cv2.COLOR_BGR2RGB).astype(np.float32)


def refill_edges(rgb, alpha, k=5):
    """Replace colours in the soft edge band by colours from just inside the shape."""
    solid = (alpha > 250).astype(np.uint8)
    core = cv2.erode(solid, np.ones((k, k), np.uint8))
    band = ((alpha > 0) & (core == 0)).astype(np.uint8)
    rgb8 = np.clip(rgb, 0, 255).astype(np.uint8)
    src_ = rgb8.copy(); src_[core == 0] = 0
    fill = cv2.inpaint(cv2.cvtColor(rgb8, cv2.COLOR_RGB2BGR), band, 4, cv2.INPAINT_TELEA)
    return np.where(band[..., None] > 0, cv2.cvtColor(fill, cv2.COLOR_BGR2RGB), rgb8)


def save(rgb8, alpha, pad=4):
    ys, xs = np.nonzero(alpha > 0)
    y0, y1 = max(0, ys.min() - pad), ys.max() + 1 + pad
    x0, x1 = max(0, xs.min() - pad), xs.max() + 1 + pad
    rgba = np.dstack([rgb8, alpha])[y0:y1, x0:x1]
    cv2.imwrite(out, cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA))
    print("saved", out, rgba.shape)
    if prev:
        tiles = []
        for col in ((18, 18, 22), (225, 228, 232), (40, 90, 160)):
            bg = np.full(rgba.shape[:2] + (3,), col, np.float32)
            a = rgba[..., 3:4] / 255.0
            tiles.append((rgba[..., :3] * a + bg * (1 - a)).astype(np.uint8))
        cv2.imwrite(prev, cv2.cvtColor(np.hstack(tiles), cv2.COLOR_RGB2BGR))


def checker_bg(L, sat, smin, smax, tol=7):
    """Background mask of a fake transparency checkerboard (grid fitted from the image border)."""
    H, W = L.shape
    def fit(sig):
        best = (-1, 0, 0)
        for s in np.arange(smin, smax, 0.01):
            for o in np.arange(0, 2 * s, 0.25):
                pat = np.where(((np.arange(len(sig)) - o) // s) % 2 == 0, 1, -1)
                sc = (pat * (sig - sig.mean())).sum()
                if sc > best[0]: best = (sc, s, o)
        return best[1:]
    e = max(3, int(smin * 0.8))
    sx, ox = fit(L[0:e].mean(0)); sy, oy = fit(L[:, 0:e].mean(1))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    par = ((np.floor((xx - ox) / sx) + np.floor((yy - oy) / sy)) % 2).astype(int)
    edge = np.zeros((H, W), bool); edge[:e] = edge[-e:] = True; edge[:, :e] = edge[:, -e:] = True
    tones = [np.median(L[edge & (par == p)]) for p in (0, 1)]
    exp = np.where(par == 0, tones[0], tones[1])
    fx = ((xx - ox) / sx) % 1; fy = ((yy - oy) / sy) % 1
    nearb = (np.minimum(fx, 1 - fx) * sx < 1.3) | (np.minimum(fy, 1 - fy) * sy < 1.3)
    lo, hi = min(tones), max(tones)
    bg = (sat < 12) & ((np.abs(L - exp) < tol) | (nearb & (L > lo - 6) & (L < hi + 6)))
    print(f"checker {sx:.2f}x{sy:.2f} tones {tones}")
    return bg, exp


# ------------------------------------------------------------------ BMW
if kind == "bmw":
    S = 3
    big = cv2.resize(img, None, fx=S, fy=S, interpolation=cv2.INTER_LANCZOS4)
    H, W = big.shape[:2]
    L = big.mean(2); sat = big.max(2) - big.min(2)
    ink = ((L < 236) | (sat > 14)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(ink, 8)
    comp = lab == (1 + np.argmax(st[1:, 4]))
    ys, xs = np.nonzero(comp)
    c0 = np.array([(xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2])
    r0 = (xs.max() - xs.min()) / 2
    pts = []
    for th in np.linspace(0, 2 * np.pi, 1440, endpoint=False):
        rs = np.arange(r0 * 0.85, r0 * 1.08, 0.25)
        px = c0[0] + rs * np.cos(th); py = c0[1] + rs * np.sin(th)
        ok = (px >= 0) & (px < W - 1) & (py >= 0) & (py < H - 1)
        prof = np.full(len(rs), 255.0)
        prof[ok] = cv2.remap(L, px[ok].astype(np.float32)[None], py[ok].astype(np.float32)[None], cv2.INTER_LINEAR)[0]
        # first crossing (going outwards) of the rim's half level into the white background
        inside = prof < 236
        k = np.nonzero(inside)[0]
        if len(k) == 0: continue
        # walk out from the last solid run that starts near r0*0.85
        j = 0
        while j < len(rs) - 1 and inside[j]: j += 1
        if j == 0 or j >= len(rs) - 1: continue
        a, b = prof[j - 1], prof[j]
        f = (236 - a) / (b - a + 1e-6)
        r = rs[j - 1] + f * (rs[j] - rs[j - 1])
        pts.append((c0[0] + r * np.cos(th), c0[1] + r * np.sin(th)))
    p = np.array(pts)
    for _ in range(5):
        A = np.c_[2 * p, np.ones(len(p))]; bb = (p ** 2).sum(1)
        cx, cy, cc = np.linalg.lstsq(A, bb, rcond=None)[0]; R = math.sqrt(cc + cx * cx + cy * cy)
        d = np.abs(np.hypot(p[:, 0] - cx, p[:, 1] - cy) - R)
        p = p[d < max(1.0, 2.5 * np.median(d))]
    print(f"BMW rim centre ({cx:.2f},{cy:.2f}) R {R:.2f} (x{S}) resid {np.median(d):.2f}")
    R -= 1.0                                     # sit just inside the rim: no white halo
    K = 4
    a = np.zeros((H * K, W * K), np.uint8)
    cv2.circle(a, (int(round(cx * K * 16)), int(round(cy * K * 16))), int(round(R * K * 16)), 255, -1, cv2.LINE_8, shift=4)
    alpha = cv2.resize(a, (W, H), interpolation=cv2.INTER_AREA)
    save(refill_edges(big, alpha, 7), alpha)

# ------------------------------------------------------------------ Chevrolet
elif kind == "chevy":
    # The source is only 235x132 and JPEG-damaged, so colour keying cannot find the silver bevel
    # against the light checker. The bowtie is 12 straight sides: corners read off an 8x zoom with a
    # pixel grid (pixel-edge coordinates of the 235x132 source).
    S = 6
    H0, W0 = img.shape[:2]
    corners = np.array([(81.0, 27.5), (152.5, 28.0), (152.5, 43.4), (228.8, 43.2), (208.0, 84.8),
                        (152.5, 84.8), (152.5, 99.8), (80.5, 99.8), (80.5, 84.8), (5.0, 84.8),
                        (23.7, 43.5), (81.0, 43.5)])
    big = np.clip(cv2.resize(img, None, fx=S, fy=S, interpolation=cv2.INTER_LANCZOS4), 0, 255)
    bl = cv2.GaussianBlur(big, (0, 0), 2.2); big = np.clip(big * 1.6 - bl * 0.6, 0, 255)
    K = 4
    pts = corners * S
    a = np.zeros((H0 * S * K, W0 * S * K), np.uint8)
    cv2.fillPoly(a, [np.round(pts * K * 8).astype(np.int32)], 255, cv2.LINE_8, shift=3)
    a = cv2.erode(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * K + 1, 2 * K + 1)))  # 1 px inset
    alpha = cv2.resize(a, (W0 * S, H0 * S), interpolation=cv2.INTER_AREA)
    save(refill_edges(big, alpha, 9), alpha)
    if prev:
        ov = cv2.resize(cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_RGB2BGR), None, fx=S, fy=S, interpolation=cv2.INTER_NEAREST)
        cv2.polylines(ov, [np.round(pts).astype(np.int32)], True, (255, 0, 255), 1, cv2.LINE_AA)
        cv2.imwrite(prev.replace(".jpg", "_fit.png"), ov)

# ------------------------------------------------------------------ Jeep
elif kind == "jeep":
    S = 3
    big = np.clip(cv2.resize(img, None, fx=S, fy=S, interpolation=cv2.INTER_CUBIC), 0, 255)
    H, W = big.shape[:2]
    L = big.mean(2); sat = big.max(2) - big.min(2)
    OUT_L, BG_L = 30.0, 249.0
    dark = (L < 140).astype(np.uint8)
    nond = 1 - dark
    n, lab, st, _ = cv2.connectedComponentsWithStats(nond, 4)
    bglike = (L > 236) & (sat < 10)
    bgcomp = np.zeros(n, bool)
    border = np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])
    bgcomp[border] = True
    for i in range(1, n):
        if bgcomp[i]: continue
        mm = lab == i
        if bglike[mm].mean() > 0.85: bgcomp[i] = True      # a counter (hole) showing the checker
    bgcomp[0] = False
    background = bgcomp[lab] & (nond > 0)
    shape = ~background
    # sub-pixel alpha: in a thin band around the outline, alpha from darkness
    sb = shape.astype(np.uint8)
    band = (cv2.dilate(sb, np.ones((5, 5), np.uint8)) - cv2.erode(sb, np.ones((5, 5), np.uint8))) > 0
    soft = np.clip((BG_L - L) / (BG_L - OUT_L) * 1.15, 0, 1)
    alpha = np.where(band, np.maximum(soft, cv2.erode(sb, np.ones((5, 5), np.uint8))), shape).astype(np.float32)
    alpha = np.where(background & ~band, 0, alpha)
    alpha = (alpha * 255).astype(np.uint8)
    rgb = big.copy()
    edge = band & (alpha < 250)
    rgb[edge] = np.array([24, 24, 26], np.float32)          # outline ink, no checker bleed
    save(np.clip(rgb, 0, 255).astype(np.uint8), alpha)
