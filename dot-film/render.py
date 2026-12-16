"""Orange dot film for Moosa Mohsin TRD: 1920x1080 @30fps, 2D motion design, cut on ferrari-phonk.m4a.

Four shots, every move on a beat from beats.json (run beats.py first):
  1  Toggle   0.00-3.17   the dot drops in, becomes the knob of a "Sport Drive" toggle, flips ON on the stab
  2  Hero     3.17-7.16   "Drive" slams in letter by letter, the dot hops letter to letter and ends as the i's dot
  3  Graph    7.16-11.74  the dot climbs a line graph beat by beat, counter runs to +22%
  4  Card     11.74-16.16 the dot wipes on "Moosa Mohsin TRD / Performance garage." and lands as the full stop;
                          "0 compromises" hits on the final drum hit

python3 render.py preview 1.0 2.7 ...   -> out/sheet.jpg (contact sheet of those times)
python3 render.py video                 -> out/orange-dot-film.mp4 (with the track)
"""
import json, math, os, subprocess, sys
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIO = os.path.join(HERE, '../garage-reel/audio/ferrari-phonk.m4a')
W, H, FPS, S = 1920, 1080, 30, 2          # S = supersampling factor
DUR = 16.16
BG = (11, 11, 12); INK = (245, 245, 245); MUT = (120, 124, 130); DIM = (38, 39, 42)
ORANGE = (255, 106, 19)
FD = '/usr/share/fonts/opentype/inter/'
BLACK, BOLD, SEMI, MED = FD + 'InterDisplay-Black.otf', FD + 'InterDisplay-Bold.otf', FD + 'InterDisplay-SemiBold.otf', FD + 'InterDisplay-Medium.otf'

B = json.load(open(os.path.join(HERE, 'beats.json')))
G = B['grid']                              # beat grid, 0.569 s per beat (105.5 BPM)
STAB, DROP, HIT = 2.589, 3.17, 14.303      # intro stab, first kick, final drum hit
T2, T3, T4 = 3.17, 7.163, 11.738           # shot starts (kicks)


# ---------- easing ----------
def cl(x): return min(max(x, 0.0), 1.0)
def eo(x): x = cl(x); return 1 - (1 - x) ** 3
def ei(x): x = cl(x); return x ** 3
def eio(x): x = cl(x); return 3 * x * x - 2 * x ** 3
def back(x, s=1.9): x = cl(x) - 1; return 1 + (s + 1) * x ** 3 + s * x ** 2
def lerp(a, b, x): return a + (b - a) * x
def seg(t, a, b): return cl((t - a) / (b - a)) if b > a else float(t >= a)


def hop(t, t0, t1, p0, p1, h):
    """Parabolic hop from p0 at t0 to p1 at t1, h pixels high."""
    x = seg(t, t0, t1)
    return lerp(p0[0], p1[0], x), lerp(p0[1], p1[1], x) - h * 4 * x * (1 - x)


def squash(t, t_land, amt=0.35, dur=0.22):
    """(sx, sy) for a dot that lands at t_land: flattens then springs back."""
    if t < t_land or t > t_land + dur:
        return 1.0, 1.0
    x = (t - t_land) / dur
    k = amt * math.exp(-4 * x) * math.cos(x * math.pi * 2.2)
    return 1 + k, 1 - k


@lru_cache(maxsize=128)
def font(path, size):
    return ImageFont.truetype(path, max(1, int(size * S)))


def mix(a, b, x):
    x = cl(x)
    return tuple(int(round(lerp(a[i], b[i], x))) for i in range(3))


def tlen(s, path, size):
    return font(path, size).getlength(s) / S


# ---------- drawing (logical 1920x1080 coords, drawn at S x) ----------
class Canvas:
    def __init__(self):
        self.im = Image.new('RGB', (W * S, H * S), BG)
        self.d = ImageDraw.Draw(self.im)

    def dot(self, x, y, r, col=ORANGE, sx=1.0, sy=1.0, ground=True):
        """Ellipse; when ground, squash keeps the bottom on the same line."""
        rx, ry = r * sx, r * sy
        cy = y + (r - ry) if ground else y
        self.d.ellipse([(x - rx) * S, (cy - ry) * S, (x + rx) * S, (cy + ry) * S], fill=col)

    def ring(self, x, y, r, w, col):
        self.d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], outline=col, width=max(1, int(w * S)))

    def rrect(self, x0, y0, x1, y1, rad, fill=None, outline=None, w=0):
        self.d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=rad * S, fill=fill, outline=outline,
                                 width=int(w * S))

    def line(self, pts, col, w):
        self.d.line([(x * S, y * S) for x, y in pts], fill=col, width=int(w * S), joint='curve')
        for x, y in (pts[0], pts[-1]):
            self.dot(x, y, w / 2, col, ground=False)

    def text(self, x, y, s, path, size, col, anchor='ls', alpha=1.0, track=0):
        if alpha <= 0:
            return
        col = mix(BG, col, alpha)
        f = font(path, size)
        if not track:
            self.d.text((x * S, y * S), s, font=f, fill=col, anchor=anchor)
            return
        total = sum(f.getlength(ch) for ch in s) / S + track * (len(s) - 1)
        cx = x - total / 2 if anchor[0] == 'm' else x
        for ch in s:
            self.d.text((cx * S, y * S), ch, font=f, fill=col, anchor='l' + anchor[1])
            cx += f.getlength(ch) / S + track

    def out(self):
        return self.im.resize((W, H), Image.LANCZOS)


# ======================= SHOT 1: TOGGLE =======================
def shot1(c, t):
    R = 34
    cx, cy = 960, 500
    PW, PH = 236, 104
    kl, kr = cx - (PW / 2 - PH / 2), cx + (PW / 2 - PH / 2)
    sx = sy = 1.0
    if t < G[0]:                           # falls in, lands on the first beat
        x, y = cx, lerp(-60, cy, ei(seg(t, 0, G[0])))
    elif t < G[1]:                         # bounces on beats 2 and 3
        x, y = hop(t, G[0], G[1], (cx, cy), (cx, cy), 150); sx, sy = squash(t, G[0], 0.45)
    elif t < G[2]:
        x, y = hop(t, G[1], G[2], (cx, cy), (cx, cy), 55); sx, sy = squash(t, G[1], 0.3)
    else:                                  # slides into the knob-off spot while the pill draws round it
        x, y = lerp(cx, kl, eio(seg(t, G[2], G[3]))), cy
        sx, sy = squash(t, G[2], 0.2)
        x = lerp(x, kr, back(seg(t, STAB, STAB + 0.22), 1.4))   # flips ON on the stab
    k = 1 - 0.05 * eio(seg(t, 2.85, 3.0))  # the toggle tightens before the drop
    if t >= G[2]:
        pw = lerp(2 * R, PW, eo(seg(t, G[2], G[3])))
        oc = mix(INK, ORANGE, seg(t, STAB, STAB + 0.12))
        glow = seg(t, STAB, STAB + 0.06) * (1 - seg(t, STAB + 0.06, 3.0))
        if glow > 0:
            g = 18 * glow
            c.rrect(cx - pw / 2 * k - g, cy - PH / 2 * k - g, cx + pw / 2 * k + g, cy + PH / 2 * k + g,
                    PH / 2 * k + g, outline=mix(BG, ORANGE, 0.35 * glow), w=4)
        c.rrect(cx - pw / 2 * k, cy - PH / 2 * k, cx + pw / 2 * k, cy + PH / 2 * k, PH / 2 * k, outline=oc, w=6)
        x = cx + (x - cx) * k
    la = eo(seg(t, G[3], G[3] + 0.3))
    lc = mix(MUT, INK, seg(t, STAB, STAB + 0.1))
    c.text(cx, 640 + 14 * (1 - la), 'SPORT DRIVE', SEMI, 34, lc, anchor='ms', alpha=la, track=9)
    sa = seg(t, STAB, STAB + 0.07)
    c.text(cx, 690, 'ON', SEMI, 24, ORANGE, anchor='ms', alpha=sa, track=6)
    c.text(cx, 690, 'OFF', SEMI, 24, MUT, anchor='ms', alpha=la * (1 - sa), track=6)
    z = ei(seg(t, 2.98, DROP))             # zoom-through: the knob fills the frame on the drop
    if z > 0:
        c.dot(x, y, lerp(R, 1300, z), ground=False)
    else:
        c.dot(x, y, R, sx=sx, sy=sy)


# ======================= SHOT 2: HERO WORD =======================
WORD = 'Drıve'                        # dotless i: the orange dot is the i's dot
HS, BASE = 300, 690
_f = font(BLACK, HS)
_x0 = 960 - _f.getlength(WORD) / S / 2
XS = [_x0 + _f.getlength(WORD[:i]) / S for i in range(5)]
WS = [_f.getlength(ch) / S for ch in WORD]
TOPS = [BASE + _f.getbbox(ch, anchor='ls')[1] / S for ch in WORD]
_ti = _f.getbbox('i', anchor='ls')[1] / S  # top of a real i's dot
TR = 25
TITTLE = (XS[2] + WS[2] / 2, BASE + _ti + TR)
LAND = [DROP, G[6], G[7], G[8], G[9]]      # one letter per beat, starting on the drop
BACK_I = 6.026                             # long hop back to the i, on the kick
LEAVE = 6.85


def shot2(c, t):
    out = eio(seg(t, LEAVE, T3))
    punch = 1 + 0.035 * math.exp(-9 * max(0, t - 6.594)) * (t >= 6.594)
    for i, ch in enumerate(WORD):
        if t < LAND[i]:
            continue
        p = eo(seg(t, LAND[i], LAND[i] + 0.16))
        sc = lerp(1.35, 1.0, p) * punch
        dy = -40 * (1 - p)
        if i + 1 < 5 and t >= LAND[i + 1]:  # jolts when the dot pushes off it
            dy += 6 * math.exp(-14 * (t - LAND[i + 1]))
        cxl = 960 + (XS[i] + WS[i] / 2 - 960) * punch
        y = BASE + dy - 120 * out
        c.d.text((cxl * S, y * S), ch, font=font(BLACK, HS * sc), fill=mix(BG, INK, p * (1 - out)), anchor='ms')
    r = 28
    tops = [(XS[i] + WS[i] / 2, TOPS[i] - r) for i in range(5)]
    tops[2] = (TITTLE[0], TITTLE[1] - TR + r)
    x, y = tops[0]; sx, sy = squash(t, LAND[0], 0.45)
    for i in range(1, 5):
        if t >= LAND[i - 1]:
            x, y = hop(t, LAND[i - 1] + 0.12, LAND[i], tops[i - 1], tops[i], 90)
            sx, sy = squash(t, LAND[i - 1])
    if t >= LAND[4]:
        x, y = tops[4]; sx, sy = squash(t, LAND[4])
    rr = r
    if t >= BACK_I - 0.45:
        x, y = hop(t, BACK_I - 0.45, BACK_I, tops[4], (TITTLE[0], TITTLE[1]), 170)
        rr = lerp(r, TR, seg(t, BACK_I - 0.45, BACK_I))
        sx, sy = squash(t, BACK_I, 0.4)
    if t >= LEAVE:                         # drops to the graph origin, landing on the 7.16 kick
        q = seg(t, LEAVE, T3)
        x = lerp(TITTLE[0], GRAPH_O[0], eio(q))
        y = lerp(TITTLE[1] - 120 * out, GRAPH_O[1], ei(q))
        rr = lerp(TR, 22, q)
    c.dot(x, y, rr, sx=sx, sy=sy)


# ======================= SHOT 3: GRAPH =======================
GX0, GX1, GY0, GY1 = 330, 1560, 860, 380
GT = [T3] + G[13:20]                       # origin + 7 beats
GV = [0, 1.5, 3.5, 6, 9, 12.5, 17, 22]
GP = [(lerp(GX0, GX1, i / 7), GY0 - v / 22 * (GY0 - GY1)) for i, v in enumerate(GV)]
GRAPH_O = GP[0]
EXIT = 11.45


def shot3(c, t):
    fade = 1 - eio(seg(t, EXIT, T4))
    ax = eo(seg(t, T3, T3 + 0.35))
    for k in range(1, 5):
        yy = GY0 - k * (GY0 - GY1) / 4
        c.line([(GX0, yy), (lerp(GX0, GX1 + 40, ax), yy)], mix(BG, DIM, fade), 2)
    c.line([(GX0, GY0), (lerp(GX0, GX1 + 40, ax), GY0)], mix(BG, MUT, fade), 3)
    i = max(k for k in range(len(GT)) if t >= GT[k])
    if i < len(GT) - 1:
        q = eio(seg(t, GT[i], GT[i] + 0.3))
        x, y = lerp(GP[i][0], GP[i + 1][0], q), lerp(GP[i][1], GP[i + 1][1], q)
        v = lerp(GV[i], GV[i + 1], q)
        sx, sy = squash(t, GT[i], 0.25, 0.18)
    else:
        (x, y), v = GP[-1], 22
        sx, sy = squash(t, GT[-1], 0.3)
    c.line(GP[:i + 1] + [(x, y)], mix(BG, INK, fade), 6)
    for k in range(1, i + 1):
        c.dot(GP[k][0], GP[k][1], 9, mix(BG, INK, fade), ground=False)
    done = t >= GT[-1]
    sc = 1 + 0.12 * math.exp(-8 * max(0, t - GT[-1])) * done
    ca = eo(seg(t, T3, T3 + 0.3)) * fade
    c.d.text((GX0 * S, 270 * S), '+%d%%' % round(v), font=font(BLACK, 170 * sc),
             fill=mix(BG, ORANGE if done else INK, ca), anchor='ls')
    c.text(GX0 + 4, 318, 'PERFORMANCE', SEMI, 28, MUT, anchor='ls', alpha=ca, track=8)
    r = 22
    if t >= EXIT:                          # leaves for the end card
        x, y = hop(t, EXIT, T4, GP[-1], (960, 540), 140)
        r = lerp(22, 30, seg(t, EXIT, T4)); sx = sy = 1.0
    c.dot(x, y, r, sx=sx, sy=sy)


# ======================= SHOT 4: END CARD =======================
L1, L2, L3 = 'Moosa Mohsin TRD', 'Performance garage', 'compromises'
Y1, Y2, Y3 = 470, 575, 745


def wipe_text(c, x0, y, s, path, size, col, upto):
    """Text revealed left to right up to x = upto (the dot's position)."""
    if upto <= x0:
        return
    f = font(path, size)
    w = f.getlength(s) / S
    layer = Image.new('L', (int(w * S) + 16, int(size * 1.4 * S)), 0)
    ImageDraw.Draw(layer).text((0, size * 1.1 * S), s, font=f, fill=255, anchor='ls')
    cut = int((upto - x0) * S)
    if cut < layer.width:
        layer.paste(0, (max(0, cut), 0, layer.width, layer.height))
    c.im.paste(col, (int(x0 * S), int((y - size * 1.1) * S)), layer)


def shot4(c, t):
    fade = 1 - eio(seg(t, 15.45, 15.95))
    w1, w2 = tlen(L1, BOLD, 110), tlen(L2, MED, 64)
    a1, a2 = 960 - w1 / 2, 960 - (w2 + 22) / 2
    per = (a2 + w2 + 13, Y2 - 9.5)         # where the full stop sits
    e1 = a1 + w1 + 24
    hy1, hy2 = Y1 - 38, Y2 - 22
    sx = sy = 1.0
    if t < G[21]:                          # lands centre, then hops to the start of line 1
        x, y, r = 960, 540, 30; sx, sy = squash(t, T4, 0.4)
        if t > G[20] + 0.2:
            x, y = hop(t, G[20] + 0.2, G[21], (960, 540), (a1 - 20, hy1), 70)
            r = lerp(30, 22, seg(t, G[20] + 0.2, G[21]))
    elif t < G[22]:                        # wipes line 1 on
        x, y, r = lerp(a1 - 20, e1, eio(seg(t, G[21], G[22]))), hy1, 22
    elif t < G[22] + 0.16:                 # swings down to line 2
        q = eio(seg(t, G[22], G[22] + 0.16))
        x, y, r = lerp(e1, a2 - 16, q), lerp(hy1, hy2, q), lerp(22, 16, q)
    elif t < G[23]:                        # wipes line 2 on and drops into the full stop
        x = lerp(a2 - 16, per[0], eio(seg(t, G[22] + 0.16, G[23])))
        y = lerp(hy2, per[1], ei(seg(t, G[23] - 0.14, G[23])))
        r = lerp(16, 9.5, seg(t, G[23] - 0.14, G[23]))
    else:
        (x, y), r = per, 9.5
        sx, sy = squash(t, G[23], 0.4)
    l1 = e1 + 10 if t >= G[22] else (x if t >= G[21] else 0)
    l2 = per[0] if t >= G[23] else (x if t >= G[22] + 0.16 else 0)
    wipe_text(c, a1, Y1, L1, BOLD, 110, mix(BG, INK, fade), l1)
    wipe_text(c, a2, Y2, L2, MED, 64, mix(BG, MUT, fade), l2)
    if t >= HIT:                           # final hit: ring burst + "0 compromises"
        p = seg(t, HIT, HIT + 0.5)
        c.ring(per[0], per[1], lerp(10, 300, eo(p)), lerp(8, 1, p), mix(BG, ORANGE, 1 - p))
        q = eo(seg(t, HIT, HIT + 0.18))
        z0, zc = tlen('0 ', BLACK, 120), tlen(L3, BLACK, 120)
        x0 = 960 - (z0 + zc) / 2
        c.d.text(((x0 + tlen('0', BLACK, 120) / 2) * S, Y3 * S), '0', font=font(BLACK, 120 * lerp(1.5, 1, q)),
                 fill=mix(BG, ORANGE, q * fade), anchor='ms')
        c.d.text(((x0 + z0 + zc / 2) * S, Y3 * S), L3, font=font(BLACK, 120 * lerp(1.12, 1, q)),
                 fill=mix(BG, INK, q * fade), anchor='ms')
    c.dot(x, y, r, col=mix(BG, ORANGE, 1 - eio(seg(t, 15.75, 16.1))), sx=sx, sy=sy)


def render(t):
    c = Canvas()
    (shot1 if t < T2 else shot2 if t < T3 else shot3 if t < T4 else shot4)(c, t)
    return c.out()


if __name__ == '__main__':
    os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
    if sys.argv[1] == 'preview':
        ts = [float(a) for a in sys.argv[2:]]
        tw, th, cols = 640, 360, 4
        rows = (len(ts) + cols - 1) // cols
        sheet = Image.new('RGB', (cols * tw, rows * (th + 30)), (40, 40, 40))
        d = ImageDraw.Draw(sheet)
        for k, tt in enumerate(ts):
            x, y = (k % cols) * tw, (k // cols) * (th + 30)
            sheet.paste(render(tt).resize((tw, th), Image.LANCZOS), (x, y + 30))
            d.text((x + 8, y + 6), '%.2fs' % tt, fill=(230, 230, 230))
        sheet.save(os.path.join(HERE, 'out/sheet.jpg'), quality=88)
    else:
        silent = os.path.join(HERE, 'out/silent.mp4')
        p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                              '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '16',
                              '-pix_fmt', 'yuv420p', silent], stdin=subprocess.PIPE)
        for i in range(int(round(DUR * FPS))):
            p.stdin.write(render(i / FPS).tobytes())
        p.stdin.close(); p.wait()
        out = os.path.join(HERE, 'out/orange-dot-film.mp4')
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', silent, '-i', AUDIO, '-map', '0:v', '-map', '1:a',
                        '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-shortest', '-movflags', '+faststart', out],
                       check=True)
        print(out)
