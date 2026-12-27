"""Search where each caption's big word can rest beside the car and start hidden behind it.
Directions: up (rises from behind a top edge), down (drops from behind a bottom edge),
left/right (slides out from behind a side edge). Masks at 540x960 (half of 1080x1920)."""
import numpy as np


def search(mbs, widths, cap_of, y_lo=330, y_hi=1690):
    """mbs: mean car masks (one per shot under the caption). widths: big-word pixel width per fit width.
    cap_of(fitw) -> cap height px. Returns best dict or None."""
    best = None
    for fitw in widths:
        ww, cap = widths[fitw], cap_of(fitw)
        for d in ('up', 'down', 'left', 'right'):
            for cx in range(int(40 + ww / 2), int(1040 - ww / 2) + 1, 40):
                for base in range(int(y_lo + cap), y_hi, 8):
                    x0, x1, y0, y1 = cx - ww / 2, cx + ww / 2, base - cap, base
                    if d == 'up':
                        sx0, sx1, sy0, sy1 = x0, x1, y0 + cap * 1.25, y1 + cap * 1.25
                    elif d == 'down':
                        sx0, sx1, sy0, sy1 = x0, x1, y0 - cap * 1.25, y1 - cap * 1.25
                    elif d == 'left':          # comes from the left, out of a car edge on the left
                        sx0, sx1, sy0, sy1 = x0 - ww * 0.6, x1 - ww * 0.6, y0, y1
                    else:
                        sx0, sx1, sy0, sy1 = x0 + ww * 0.6, x1 + ww * 0.6, y0, y1
                    if sy0 < 0 or sy1 > 1920 or sx0 < -ww * 0.2 or sx1 > 1080 + ww * 0.2:
                        continue
                    r = lambda a, b: (max(0, int(a / 2)), min(960, int(b / 2)))
                    c = lambda a, b: (max(0, int(a / 2)), min(540, int(b / 2)))
                    vis, hid = 1.0, 1.0
                    for mb in mbs:
                        (ra, rb), (ca, cb) = r(y0, y1), c(x0, x1)
                        vis = min(vis, 1 - mb[ra:rb, ca:cb].mean())
                        (ra, rb), (ca, cb) = r(sy0, sy1), c(sx0, sx1)
                        # off-frame part of a side slide counts as hidden (frame edge)
                        inside = mb[ra:rb, ca:cb].sum() if rb > ra and cb > ca else 0
                        area = max(1, (sy1 - sy0) / 2 * (sx1 - sx0) / 2)
                        off = area - (rb - ra) * (cb - ca)
                        hid = min(hid, (inside + 0.3 * off) / area)
                    if vis < 0.62 or hid < 0.55:
                        continue
                    score = fitw / 860 * 1.0 + hid * 0.6 + vis * 0.4 + (0.15 if d == 'up' else 0)
                    if best is None or score > best['score']:
                        best = dict(score=score, d=d, fitw=fitw, cx=cx, base=base, vis=vis, hid=hid)
    return best
