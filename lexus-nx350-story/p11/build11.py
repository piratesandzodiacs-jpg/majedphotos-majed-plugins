#!/usr/bin/env python3
"""Lexus NX reel in the style of the second reference: 3D Lexus logo intro, then the song's lyric
words in huge see-through condensed type that pixel-in and sit BEHIND the car, a picture-in-picture
card, quick detail cuts, and a dimmed end card with the garage's Instagram.

usage: build11.py <list.txt> <out.mp4> [--bare]      (--bare = no logo/words/handle, for the realism check)
"""
import json, math, os, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SP = os.path.dirname(HERE)
FONTS = '/home/user/majedphotos-majed-plugins/majed-video/video-ad-editor/motion/fonts'
BANK = '/home/user/majedphotos-majed-plugins/majed-video/video-ad-editor/sfx/bank.npz'
W, H, FPS = 1080, 1920, 30
O = 1.6                       # logo intro length; reference time + O = video time
SONG_SS = 119.15 - O          # reference audio = song.wav from 119.15 s
HANDLE = '@REPAIR_PAINTING_CARS'

# shots: (first frame, end frame, source id, source start s)
SHOTS = [(0, 128, 'hero', 0.0), (128, 267, '6399', 0.30), (267, 307, '6449', 0.20), (307, 360, '6448', 0.20),
         (360, 406, '6290', 0.10), (406, 463, '6354', 0.05), (463, 492, 'badge', 1.50), (492, 536, '6358', 0.20),
         (536, 577, '6450', 0.30), (577, 741, '7004', 4.27)]
PIP = (220, 267, '6289', 0.20, (778, 1383), (532, 958))     # inset card over shot 2
DIM = 621                                                    # end card starts (reference 19.1 s)
TOTAL = 741

# lyric words: text, appear time (video s), fit box, matte set (1 = hero, 2 = 6399)
WORDS = [('DON’T', 1.90, (150, 120, 930, 410), 1), ('LEAVE', 2.60, (60, 1180, 640, 1430), 1),
         ('ME', 3.00, (700, 1180, 1010, 1430), 1), ('LOCKED', 3.40, (80, 1500, 1000, 1790), 1),
         ('IN YOUR', 4.60, (40, 280, 1040, 600), 2), ('HEART', 5.60, (120, 1520, 960, 1820), 2)]
TXT_ALPHA, REVEAL, BLOCK = 0.55, 0.5, 24


def ffread(path, ss, n, size=(W, H), extra=''):
    vf = f'fps={FPS},scale={size[0]}:{size[1]}:flags=lanczos' + extra
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f'{ss:.3f}', '-i', path, '-vf', vf, '-frames:v', str(n),
                          '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
    sz = size[0] * size[1] * 3
    out = []
    while len(out) < n:
        b = p.stdout.read(sz)
        if len(b) < sz:
            break
        out.append(np.frombuffer(b, np.uint8).reshape(size[1], size[0], 3))
    p.wait()
    return out


def fit_frames(fs, n):
    """exactly n frames; if the clip is short, play it back and forth (only ever under the dimmed end card)."""
    if len(fs) >= n:
        return fs[:n]
    seq, k, d = [], 0, 1
    while len(seq) < n:
        seq.append(fs[k])
        if not 0 <= k + d < len(fs):
            d = -d
        k += d
    return seq


def badge_frames(path, ss, n):
    """close-up of the grille emblem from the 4K original, following the emblem as the phone moves."""
    small = ffread(path, ss, n)
    g0 = cv2.cvtColor(small[0], cv2.COLOR_BGR2GRAY)
    cx, cy = 524, 976
    tpl = g0[cy - 60:cy + 60, cx - 80:cx + 80]
    pts = []
    for f in small:
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        x0, y0 = cx - 200, cy - 200
        r = cv2.matchTemplate(g[y0:y0 + 400, x0:x0 + 400], tpl, cv2.TM_CCOEFF_NORMED)
        _, _, _, mx = cv2.minMaxLoc(r)
        pts.append((x0 + mx[0] + 80, y0 + mx[1] + 60))
    pts = np.array(pts, np.float32)
    k = np.ones(7) / 7
    pad = np.pad(pts, ((3, 3), (0, 0)), mode='edge')
    pts = np.stack([np.convolve(pad[:, j], k, 'valid') for j in range(2)], 1)
    big = ffread(path, ss, n, size=(2160, 3840))
    Z = 2.4
    cw, ch = W * 2 / Z, H * 2 / Z
    out = []
    for f, (px, py) in zip(big, pts):
        x0 = float(np.clip(px * 2 - cw / 2, 0, 2160 - cw))
        y0 = float(np.clip(py * 2 - ch * 0.48, 0, 3840 - ch))
        M = np.float32([[W / cw, 0, -x0 * W / cw], [0, H / ch, -y0 * H / ch]])
        out.append(cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_AREA))
    return out


def grade(f):
    x = f.astype(np.float32)
    x[..., 2] *= 1.015
    x[..., 0] *= 0.985
    hi = np.clip((x - 200) / 55, 0, 1)
    return np.clip(x - hi * hi * 8 + 0.5, 0, 255).astype(np.uint8)


# ---------- type ----------
def word_mask(text, box):
    x0, y0, x1, y1 = box
    f = ImageFont.truetype(os.path.join(FONTS, 'Anton-Regular.ttf'), 400)
    tmp = Image.new('L', (3000, 700), 0)
    ImageDraw.Draw(tmp).text((50, 50), text, font=f, fill=255)
    bb = tmp.getbbox()
    g = tmp.crop(bb)
    s = min((x1 - x0) / g.width, (y1 - y0) / g.height)
    g = g.resize((max(1, round(g.width * s)), max(1, round(g.height * s))), Image.LANCZOS)
    m = np.zeros((H, W), np.float32)
    ox = x0 + ((x1 - x0) - g.width) // 2
    oy = y0 + ((y1 - y0) - g.height) // 2
    m[oy:oy + g.height, ox:ox + g.width] = np.asarray(g, np.float32) / 255
    return m, (ox, oy, ox + g.width, oy + g.height)


def mosaic(m, b):
    h, w = m.shape
    sm = cv2.resize(m, (w // b, h // b), interpolation=cv2.INTER_AREA)
    return cv2.resize(sm, (w, h), interpolation=cv2.INTER_NEAREST)


class Word:
    def __init__(self, text, t0, box, mset, seed):
        self.t0, self.mset = t0, mset
        self.m, self.bb = word_mask(text, box)
        self.mos = mosaic(self.m, BLOCK)
        rng = np.random.RandomState(seed)
        gw, gh = W // BLOCK, H // BLOCK
        xs = (np.arange(gw)[None, :] * BLOCK - self.bb[0]) / max(1, self.bb[2] - self.bb[0])
        self.r = cv2.resize((0.7 * rng.rand(gh, gw) + 0.3 * np.clip(xs, 0, 1)).astype(np.float32), (W, H),
                            interpolation=cv2.INTER_NEAREST)

    def alpha(self, t):
        p = (t - self.t0) / REVEAL
        if p <= 0:
            return None
        if p >= 1.6:
            return self.m
        vis = np.clip((p * 1.3 - self.r) / 0.2, 0, 1)
        s = np.clip((p - 0.55) / 0.45, 0, 1)
        return vis * (self.mos * (1 - s) + self.m * s)


# ---------- Instagram handle ----------
def ig_layer(cx, cy, size, handle_size, handle_xy, align, a_icon=1.0, a_text=1.0):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s, lw = size, max(2, round(size * 0.085))
    if a_icon > 0:
        col = (255, 255, 255, round(255 * a_icon))
        d.rounded_rectangle([cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2], radius=s * 0.28, outline=col, width=lw)
        r = s * 0.23
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=lw)
        rd = s * 0.06
        d.ellipse([cx + s * 0.25 - rd, cy - s * 0.25 - rd, cx + s * 0.25 + rd, cy - s * 0.25 + rd], fill=col)
    if a_text > 0:
        f = ImageFont.truetype(os.path.join(FONTS, 'Anton-Regular.ttf'), handle_size)
        tw = d.textlength(HANDLE, font=f) + 1.5 * (len(HANDLE) - 1)
        x, y = handle_xy
        x = x - tw if align == 'right' else (x - tw / 2 if align == 'center' else x)
        for ch in HANDLE:                       # small letter spacing like the reference
            d.text((x, y), ch, font=f, fill=(255, 255, 255, round(235 * a_text)))
            x += d.textlength(ch, font=f) + 1.5
    a = np.asarray(im, np.float32) / 255
    return a[..., 3]


def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


# ---------- audio ----------
def make_audio(song, out_wav, bare):
    dur = TOTAL / FPS
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{SONG_SS:.3f}', '-t', f'{dur:.3f}', '-i', song,
                    '-ar', '48000', '-ac', '2', '-f', 'f32le', out_wav + '.raw'], check=True)
    mus = np.fromfile(out_wav + '.raw', np.float32).reshape(-1, 2).astype(np.float64)
    os.remove(out_wav + '.raw')
    SR, N = 48000, len(mus)
    sfx = np.zeros((N, 2))
    if not bare:
        z = np.load(BANK)
        ix = json.loads(bytes(z['_index']).decode())
        B = {k: [z[x['n']].astype(np.float64) / 32767 for x in v] for k, v in ix.items()}
        rng = np.random.RandomState(7004)

        def add(s, tm, g):
            i = max(0, int(tm * SR))
            j = min(N, i + len(s))
            sfx[i:j] += s[:j - i, None] * g

        def whoosh(d):
            m = int(d * SR)
            x = rng.randn(m)
            y = np.empty(m)
            zz = 0.
            a = np.linspace(0.02, 0.30, m)
            for i in range(m):
                zz += a[i] * (x[i] - zz)
                y[i] = zz
            y /= np.abs(y).max()
            return y * np.sin(np.pi * np.arange(m) / m) ** 1.4

        t0, t1 = 0.15, 1.0
        add(B['air'][0 % len(B['air'])], t0, 0.30)
        add(whoosh(0.95), t0, 0.40)
        add(B['swish'][3 % len(B['swish'])], t0 + 0.45, 0.40)
        add(B['impact'][1 % len(B['impact'])], t1 - 0.01, 0.65)
        add(B['hit'][1 % len(B['hit'])], t1, 0.35)
        add(B['ding'][1 % len(B['ding'])], t1 + 0.08, 0.28)
        add(B['swish'][8 % len(B['swish'])], 1.44, 0.25)
        pk = np.abs(sfx).max()
        sfx = np.tanh(sfx / pk * 1.3) / np.tanh(1.3) * 0.75
    mix = mus * 0.82 + sfx * 0.6
    tt = np.arange(N) / SR
    mix *= np.clip((dur - tt) / 1.0, 0, 1)[:, None]
    peak = np.abs(mix).max()
    if peak > 0.89:
        mix *= 0.89 / peak
    import wave
    o = wave.open(out_wav, 'wb')
    o.setnchannels(2); o.setsampwidth(2); o.setframerate(SR)
    o.writeframes((mix * 32767).astype('<i2').tobytes())
    o.close()


def main():
    lst, out = sys.argv[1], sys.argv[2]
    bare = '--bare' in sys.argv
    src = dict(l.strip().split(' ', 1) for l in open(lst) if l.strip())
    mat = np.load(os.path.join(HERE, 'mattes.npz'))
    words = [Word(t, t0, b, ms, 11 + i) for i, (t, t0, b, ms) in enumerate(WORDS)]

    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}',
                            '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '15',
                            '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709',
                            '-color_trc', 'bt709', out + '.v.mp4'], stdin=subprocess.PIPE)
    pa, pb, pid, pss, (pw, ph), (pcx, pcy) = PIP
    pip = [cv2.resize(f, (pw, ph), interpolation=cv2.INTER_AREA) for f in ffread(src[pid], pss, pb - pa)]
    shadow = np.zeros((H, W), np.float32)
    cv2.rectangle(shadow, (pcx - pw // 2 + 6, pcy - ph // 2 + 14), (pcx + pw // 2 + 6, pcy + ph // 2 + 14), 1, -1)
    shadow = cv2.GaussianBlur(shadow, (0, 0), 18)
    wm1 = ig_layer(975, 461, 40, 21, (1035, 500), 'right')
    wm2 = ig_layer(98, 1175, 40, 21, (60, 1214), 'left')
    wm1, wm2 = cv2.GaussianBlur(wm1, (0, 0), 0.9), cv2.GaussianBlur(wm2, (0, 0), 0.9)   # phone-soft like the footage
    log = {'cuts': [s[0] / FPS for s in SHOTS] + [TOTAL / FPS], 'words': [[w[0], w[1]] for w in WORDS]}

    for si, (a, b, sid, ss) in enumerate(SHOTS):
        n = b - a
        if sid == 'hero':
            fs = ffread(os.path.join(HERE, 'cheroc.mp4' if bare else 'lg/logohero.mp4'), 0, n)
        elif sid == 'badge':
            fs = badge_frames(src['7004'], ss, n)
        else:
            fs = fit_frames(ffread(src[sid], ss, n), n)
        assert len(fs) == n, (sid, len(fs), n)
        for k, f in enumerate(fs):
            i = a + k
            t = i / FPS
            img = grade(f).astype(np.float32)
            # lyric words behind the car
            if not bare and i < 267:
                ms = 1 if i < 128 else 2
                cm = mat['m1'][i] if ms == 1 else mat['m2'][i - 128]
                cm = cv2.resize(cm, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255
                acc = np.zeros((H, W), np.float32)
                for w in words:
                    if w.mset == ms:
                        al = w.alpha(t)
                        if al is not None:
                            acc = np.maximum(acc, al)
                acc *= TXT_ALPHA * (1 - cm)
                img = img * (1 - acc[..., None]) + 255 * acc[..., None]
            # picture-in-picture card
            if pa <= i < pb:
                u = smooth((i - pa + 1) / 6)
                sc = 0.9 + 0.1 * u
                cw, chh = int(pw * sc), int(ph * sc)
                card = cv2.resize(grade(pip[i - pa]), (cw, chh), interpolation=cv2.INTER_AREA).astype(np.float32)
                img *= (1 - 0.45 * u * shadow)[..., None]
                x0, y0 = pcx - cw // 2, pcy - chh // 2
                roi = img[y0:y0 + chh, x0:x0 + cw]
                roi[:] = roi * (1 - u) + card * u
            # small handle (reference: top right, then left middle)
            if not bare and i < DIM:
                if 9 <= i < 309:
                    wa = smooth((i - 9) / 8) * (1 - smooth((i - 300) / 8))
                    img = img * (1 - 0.9 * wa * wm1[..., None]) + 255 * 0.9 * wa * wm1[..., None]
                elif 312 <= i:
                    wa = smooth((i - 312) / 8)
                    img = img * (1 - 0.9 * wa * wm2[..., None]) + 255 * 0.9 * wa * wm2[..., None]
            # end card: dim + big handle
            if i >= DIM:
                img *= 1 - 0.68 * smooth((i - DIM + 1) / 5)
                if not bare:
                    big = ig_layer(540, 925, 112, 40, (540, 1000), 'center',
                                   a_icon=smooth((i - DIM - 2) / 6), a_text=smooth((i - DIM - 8) / 6))
                    img = img * (1 - big[..., None]) + 255 * big[..., None]
            enc.stdin.write(np.clip(img + 0.5, 0, 255).astype(np.uint8).tobytes())
        print(f'shot {si + 1:2d} {sid:5s} frames {a}-{b}', flush=True)
    enc.stdin.close()
    enc.wait()

    make_audio(os.path.join(SP, 'mu/song.wav'), out + '.wav', bare)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', out + '.v.mp4', '-i', out + '.wav', '-map', '0:v', '-map', '1:a',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-t', f'{TOTAL / FPS:.4f}', '-movflags', '+faststart',
                    out], check=True)
    json.dump(log, open(out + '.json', 'w'), ensure_ascii=False, indent=1)
    print('done', out, TOTAL / FPS)


if __name__ == '__main__':
    main()
