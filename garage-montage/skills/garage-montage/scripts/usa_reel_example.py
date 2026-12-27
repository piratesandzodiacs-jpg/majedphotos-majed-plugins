"""Worked example (Ford F-150, seven shots): brand logo opener, simple captions, small garage logo. 4K, silent, no colour change.
python3 usa_reel_example.py SCRIPTS_DIR preview | shot K. Needs raw/CLIP.mov, roof.npz (from car_track + roof_track, see garage_plate.py) and seg files joined with ffmpeg concat."""
import sys, os, subprocess, numpy as np, cv2
sys.path.insert(0, sys.argv[1]); import garage_plate as g, logo3d as L3
from PIL import Image, ImageDraw, ImageFont
W, H, FPS = 2160, 3840, 30; FONTS = os.path.join(sys.argv[1], '..', 'assets', 'fonts', 'Anton-Regular.ttf')
YEL, WHI, RED = (0, 204, 255), (245, 245, 245), (40, 30, 230)
# clip, first frame, frames, caption(small, big, word width, centre x, baseline), garage logo?
SH = [('7599', 0, 72, None), ('7600', 4, 66, ('IMPORTED FROM', 'USA', 760, 760, 1330)), ('7602', 4, 69, ('FORD', 'F-150', 1080, 1260, 1010)),
      ('7601', 38, 62, None), ('7601', 268, 57, ('F-150', 'TREMOR', 1300, 1080, 985)), ('7600', 118, 72, ('COMING NEXT', 'INSPECTION', 1500, 1000, 1150)), ('7599', 74, 74, 'garage')]
ease = lambda x: (lambda x: x * x * (3 - 2 * x))(min(max(x, 0.), 1.)); back = lambda x: 1 + 2.5 * (x - 1) ** 3 + 1.5 * (x - 1) ** 2
class Word:
    def __init__(s, text, size, trk):
        f = ImageFont.truetype(FONTS, size); s.asc, s.desc = f.getmetrics(); s.pad = 24; s.trk = trk; d = ImageDraw.Draw(Image.new('L', (8, 8))); s.cap = -f.getbbox('H', anchor='ls')[1]; s.ch = []
        for c in text:
            adv = d.textlength(c, font=f); im = Image.new('L', (int(adv) + 52, s.asc + s.desc + 48), 0); ImageDraw.Draw(im).text((24, 24), c, font=f, fill=255); s.ch.append((cv2.GaussianBlur(np.asarray(im, np.float32) / 255, (0, 0), 1.), adv))
        s.w = sum(a for _, a in s.ch) + trk * (len(s.ch) - 1)
    def layer(s, t, cx, base, tin, tout, stag, gap):
        A = np.zeros((H, W), np.float32); x = cx - s.w / 2; hid = s.cap * 1.12
        for j, (a, adv) in enumerate(s.ch):
            u = (t - tin - j * stag) / .26; v = (t - tout - j * .022) / .17; off = hid if u <= 0 else hid * (1 - back(u)) if u < 1 else 0.
            if v > 0: off += hid * min(1, v) ** 2.2
            if off < hid - 1:
                y0 = int(round(base - s.asc - 24 + off)); x0 = int(round(x - 24)); h, w = a.shape; ya, xa, yb, xb = max(0, y0), max(0, x0), min(H, y0 + h), min(W, x0 + w); A[ya:yb, xa:xb] = np.maximum(A[ya:yb, xa:xb], a[ya - y0:yb - y0, xa - x0:xb - x0])
            x += adv + s.trk
        A[int(base) + 6:] = 0; return A                                    # letters come up out of their own baseline
def fit(text, w):
    sz = 200
    while Word(text, sz + 20, 13).w <= w: sz += 20
    return Word(text, sz, 13)
_w = {}
def caption(f, t, T, cp):
    small, big, w, cx, base = cp; 
    if cp not in _w: _w[cp] = fit(big, w), Word(small, 124, 12)
    B, S = _w[cp]; bar = base - B.cap - 62; sb = bar - 44; out = T - .06 - .17 - (len(B.ch) - 1) * .022
    Ab = B.layer(t, cx, base, .04, out, .035, 0); As = S.layer(t, cx, sb, .30, out - .10, .012, 0); bo = ease((t - .30) / .22) * (1 - ease((t - out + .10) / .16)); bw = int(round(120 * bo)); Ar = np.zeros((H, W), np.float32)
    if bw: Ar[bar - 9:bar + 9, cx - bw:cx + bw] = 1
    r0, r1 = max(0, sb - S.cap - 90), base + 130; I = f[r0:r1].astype(np.float32); Ab, As, Ar = Ab[r0:r1], As[r0:r1], Ar[r0:r1]; sh = cv2.GaussianBlur(np.maximum(np.maximum(Ab, As), Ar), (0, 0), 14); hp = np.clip(I - cv2.GaussianBlur(I, (0, 0), 1.4), -6, 6) * .6; I *= (1 - .24 * np.clip(sh * 1.6, 0, 1))[..., None]
    for A, col in ((Ab, YEL), (As, WHI), (Ar, RED)): I = I * (1 - A[..., None]) + (np.float32(col) + hp) * A[..., None]
    f[r0:r1] = np.clip(I + .5, 0, 255).astype(np.uint8)
_g = cv2.imread(os.path.join(sys.argv[1], '..', 'assets', 'garage-logo.png'), -1).astype(np.float32) / 255; LG = L3.prep(_g, side=(.42, .42, .46), bevel=.5); eo = lambda x: 1 - (1 - min(max(x, 0), 1)) ** 4
def garage(f, u, cx=1080, cyr=3060):
    if u < 0: return
    L3.F = 3800.; e = eo(u / .45); yaw = .32 * np.sin(2 * np.pi * u / 2.6) + (1 - e) * 1.5; wd = 800 * (.82 + .18 * e); cy = cyr + 60 * (1 - e); gl = -1.1 + 2.2 * (u - .7) / .7 if .7 <= u <= 1.4 else 9.
    w, h = 1300, 800; x0, y0 = cx - w // 2, int(cyr) - h // 2; im, a = L3.render(LG, w, h, w / 2, cy - y0, wd, yaw, .05 * np.sin(2 * np.pi * u / 3.3), depth=.035, gloss=gl); a = cv2.GaussianBlur(a, (0, 0), .9)
    sh = cv2.GaussianBlur(np.roll(a, 20, 0), (0, 0), 16) * .5; im = cv2.GaussianBlur(im, (0, 0), 1.) + g.NOISE[:h, 60 + int(u * 30) % 50:60 + int(u * 30) % 50 + w, None] * 1.0
    R = f[y0:y0 + h, x0:x0 + w].astype(np.float32) * (1 - sh[..., None]); f[y0:y0 + h, x0:x0 + w] = np.clip(R * (1 - a[..., None]) + im * a[..., None] + .5, 0, 255).astype(np.uint8)
z = np.load('roof.npz'); LX = 790
def draw(k, j, f, lg):
    s, a, n, cp = SH[k]; t = j / FPS
    if k == 0: lg.draw(f, j)
    elif cp == 'garage': garage(f, t - .30)
    elif cp: caption(f, t, n / FPS, cp)
c0 = g.Clip('raw/7599.mov'); lg = g.Logo(c0, z['Q'], 'ford', (z['x'], z['y']), LX, 860, [.08, .62, 1.80, 2.16], 0)
if sys.argv[2] == 'preview':
    T = []
    for k, (s, a, n, cp) in enumerate(SH):
        c = g.Clip(f'raw/{s}.mov'); pick = {0: [0, 8, 12, 24, 40, 58, 62], 6: [12, 24, 60]}.get(k, [int(n * .25), int(n * .6), n - 6] if cp else [3, 35, n - 2])
        for i, f in c.read(start=a, count=n):
            if i - a in pick: f = f.copy(); draw(k, i - a, f, lg); m = cv2.resize(f, (324, 576), interpolation=cv2.INTER_AREA); cv2.putText(m, f'{k} f{i - a}', (6, 24), 0, .7, (0, 255, 0), 2); T.append(m)
    while len(T) % 8: T.append(T[0] * 0)
    cv2.imwrite('prev.jpg', np.vstack([np.hstack(T[i:i + 8]) for i in range(0, len(T), 8)]))
else:
    k = int(sys.argv[3]); s, a, n, cp = SH[k]; c = g.Clip(f'raw/{s}.mov')
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', '30', '-i', '-', '-an', '-vf', 'scale=out_color_matrix=bt709:in_range=pc:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-threads', '4', '-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', f'seg{k}.mp4'], stdin=subprocess.PIPE); m = 0
    for i, f in c.read(start=a, count=n): f = f.copy(); draw(k, i - a, f, lg); enc.stdin.write(f.tobytes()); m += 1
    enc.stdin.close(); print('shot', k, m, 'of', n, 'rc', enc.wait())
