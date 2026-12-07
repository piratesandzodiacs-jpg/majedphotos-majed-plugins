"""Paint-booth photos reel in the garage poster look (grey poster, red slanted bands, HUD work sheet),
cut on the beat of ferrari-phonk, closing on the contact page with the 3D garage sticker.
Reuses the look from logo_drop.py.

python3 paint_poster.py --photos P1 P2 P3 [--preview 1.0 3.0 ...]   -> out/paint-poster/reel.mp4
On-screen text says only what the photos show: masking, primer, the paint booth.
"""
import argparse, math, os, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw
import logo_drop as L
from logo_drop import (W, H, FPS, T, BEAT, INK, MID, RED, PHONES, ar_text, latin, band_poly, red_band_layer,
                       grey_bg, poster_fades, draw_sticker, rect_quad, eo, eio)

WORK = os.path.join(L.HERE, 'out/paint-poster')
MUSIC = os.path.join(L.HERE, 'audio/ferrari-phonk.m4a')
INTRO_END = 4
SHOTS = [  # beats, title, work line, how the camera moves
    (4, 10, 'تغطية وتجهيز', 'عزل الأجزاء قبل الصبغ', 'out'),
    (10, 16, 'طبقة البرايمر', 'الأساس قبل اللون', 'in'),
    (16, 23, 'داخل فرن الصبغ', 'تجهيز الجسم للصبغ', 'pan'),
]
CONTACT = 23
END = 32
DUR = T(END) + 0.2


def load(p):
    return cv2.cvtColor(cv2.imread(p), cv2.COLOR_BGR2RGB).astype(np.float32)


def view(img, s, cx, cy):
    h, w = img.shape[:2]; k = max(W / w, H / h) * s
    hw, hh = W / (2 * k), H / (2 * k); cx = min(max(cx, hw), w - hw); cy = min(max(cy, hh), h - hh)
    M = np.float32([[k, 0, W / 2 - k * cx], [0, k, H / 2 - k * cy]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def beat_pulse(t):
    """A small punch on every beat."""
    ph = ((t - L.BEAT0) / BEAT) % 1.0
    return 0.012 * math.exp(-ph * 9)


def main(a):
    os.makedirs(WORK, exist_ok=True)
    P = [load(p) for p in a.photos]

    def photo(i, t):
        b0, b1, _, _, mode = SHOTS[i]; img = P[i]; h, w = img.shape[:2]
        u = (t - T(b0)) / (T(b1) - T(b0)); pz = 1 + beat_pulse(t)
        if mode == 'out':
            e = eo(u); f = view(img, (1.30 - 0.30 * e) * pz, w * (0.55 - 0.05 * e), h * (0.52 - 0.02 * e))
        elif mode == 'in':
            e = eio(u); f = view(img, (1.0 + 0.16 * e) * pz, w * (0.50 + 0.03 * e), h * 0.50)
            k = (t - T(b0 + 1)) / (3 * BEAT)   # light sweep over the grey primer only
            if 0 <= k <= 1:
                y, x = np.mgrid[0:H, 0:W].astype(np.float32); c = -0.3 + 1.6 * k
                band = np.exp(-0.5 * (((x / W) * 0.8 + (y / H) * 0.45 - c) / 0.07) ** 2)
                g = f.mean(2); sat = f.max(2) - f.min(2)
                m = np.clip((30 - sat) / 20, 0, 1) * np.clip((g - 90) / 60, 0, 1)
                f = f + band[..., None] * m[..., None] * 70
        else:
            e = eio(u); k = H / h * pz; hw = W / (2 * k)
            f = view(img, pz, hw + (w - 2 * hw) * (0.04 + 0.92 * e), h * 0.5)
        return Image.fromarray(np.clip(f, 0, 255).astype(np.uint8)).convert('RGBA')

    static = {}

    def overlay(i):
        if i in static:
            return static[i]
        _, _, title, work, _ = SHOTS[i]
        lay = Image.new('RGBA', (W, H)); lay.alpha_composite(poster_fades()); d = ImageDraw.Draw(lay)
        latin(d, (1000, 246), '%02d / %02d' % (i + 1, len(SHOTS)), 30, MID, anchor='ra', path=L.MONO)
        ar_text(d, (1004, 270), title, 112 if len(title) < 11 else 100, 'Black', INK, anchor='ra')
        ar_text(d, (1004, 440), work, 46, 'Bold', RED, anchor='ra')
        d.rectangle((880, 520, 1000, 526), fill=RED); d.rectangle((840, 520, 872, 526), fill=MID)
        bx0, by0, bx1, by1 = 70, 1560, 640, 1748; Lc = 26
        for (x, y, sx, sy) in [(bx0, by0, 1, 1), (bx1, by0, -1, 1), (bx1, by1, -1, -1), (bx0, by1, 1, -1)]:
            d.line([(x, y), (x + sx * Lc, y)], fill=INK, width=3); d.line([(x, y), (x, y + sy * Lc)], fill=INK, width=3)
        ar_text(d, (bx1 - 24, by0 + 14), 'ورقة الشغل', 30, 'Black', INK, anchor='ra')
        for j, (k_, v_) in enumerate([('القسم', 'الصبغ'), ('الشغل', work), ('المكان', 'المعبيلة الصناعية')]):
            y = by0 + 64 + j * 38
            ar_text(d, (bx1 - 24, y), k_, 26, 'SemiBold', MID, anchor='ra')
            ar_text(d, (bx0 + 24, y), v_, 26, 'Bold', INK, anchor='la')
            d.line([(bx0 + 24, y + 35), (bx1 - 24, y + 35)], fill=(0, 0, 0, 40), width=1)
        static[i] = lay
        return lay

    side = red_band_layer([(band_poly(-120, 170), 0.92), (band_poly(110, 30), 0.85)])
    cuts = [T(INTRO_END)] + [T(s[1]) for s in SHOTS]

    def wipe(img, t):
        for c in cuts:
            u = (t - (c - 0.15)) / 0.3
            if 0 <= u <= 1:
                x = -700 + u * (W + 1400)
                img.alpha_composite(red_band_layer([(band_poly(x, 520), 1.0), (band_poly(x - 330, 60), 0.85),
                                                    (band_poly(x + 330, 24), 0.85)]))
        return img

    def intro(t):
        img = grey_bg().copy()
        s1 = (1 - eo(t / 0.7)) * 2200; s2 = (1 - eo((t - 0.12) / 0.7)) * -2200
        img.alpha_composite(red_band_layer([(band_poly(-90, 230, shift=s1), 1.0), (band_poly(160, 56, shift=s2), 0.9),
                                            (band_poly(250, 12, shift=s2), 0.8)]))
        tx = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(tx)
        a1 = int(255 * eo((t - 0.25) / 0.4))
        latin(d, (1000, 250), 'MOOSA MOHSIN TRD GARAGE', 28, MID + (a1,), anchor='ra', path=L.MONO)
        a2 = int(255 * eo((t - 0.45) / 0.4)); dy = int(30 * (1 - eo((t - 0.45) / 0.4)))
        ar_text(d, (1004, 290 + dy), 'قسم الصبغ', 128, 'Black', INK, anchor='ra', alpha=a2)
        a3 = int(255 * eo((t - 0.7) / 0.4))
        ar_text(d, (1004, 478), 'التجهيز قبل اللون', 50, 'Bold', RED, anchor='ra', alpha=a3)
        d.rectangle((880, 548, 1000, 554), fill=RED + (a3,)); d.rectangle((840, 548, 872, 554), fill=MID + (a3,))
        ar_text(d, (1004, 640), 'تغطية · برايمر · فرن الصبغ', 44, 'Bold', INK, anchor='ra',
                alpha=int(255 * eo((t - 1.0) / 0.4)))
        img.alpha_composite(tx, (0, 500))
        return img

    def page_base(u):
        img = grey_bg().copy()
        img.alpha_composite(red_band_layer([(band_poly(-110, 150, shift=(1 - eo(u / 0.6)) * 2200), 1.0),
                                            (band_poly(60, 26, shift=(1 - eo((u - 0.1) / 0.6)) * -2200), 0.9)]))
        return img

    def contact(t, u):  # same page as the brand reel
        base = page_base(u)
        img = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(img)
        k0 = min(1.0, u / 0.45)
        sq = 1 + 0.35 * (1 - eo(k0)) - 0.04 * math.sin(math.pi * min(1.0, max(0.0, (u - 0.45) / 0.18)))
        gl = 0.5 * math.sin(math.pi * min(1.0, max(0.0, (u - 0.9) / 0.9)))
        draw_sticker(img, W / 2 + 40, 290, 500 * sq, ang_y=gl, ang_z=-0.05 - 0.18 * (1 - eo(k0)),
                     blur=4 * (1 - eo(k0)), alpha=min(1.0, k0 * 4))
        a = int(255 * eo((u - 0.2) / 0.4))
        ar_text(d, (W // 2 + 40, 440), 'تواصل معنا', 104, 'Black', INK, anchor='ma', alpha=a)
        ar_text(d, (W // 2 + 40, 590), 'اتصال · واتساب', 38, 'Bold', RED, anchor='ma', alpha=a)
        cx = W // 2 + 40
        for i, num in enumerate(PHONES):
            p = eo((u - 0.4 - i * BEAT / 2) / 0.4)
            if p <= 0:
                continue
            y = 670 + i * 112 + int(30 * (1 - p)); al = int(255 * p)
            card = Image.new('RGBA', (W, H)); cd = ImageDraw.Draw(card)
            cd.rounded_rectangle((cx - 330, y, cx + 330, y + 92), 20, fill=(255, 255, 255, int(225 * p)))
            cd.rounded_rectangle((cx + 300, y + 18, cx + 312, y + 74), 6, fill=RED + (al,))
            img.alpha_composite(card)
            latin(d, (cx, y + 46), num, 64, INK + (al,), anchor='mm')
        a = int(255 * eo((u - 1.3) / 0.4))
        ar_text(d, (cx, 1020), 'صوّر الضرر وارسله واتساب', 40, 'Black', INK, anchor='ma', alpha=a)
        ar_text(d, (cx, 1078), 'ونرد عليك بالتسعير', 32, 'SemiBold', MID, anchor='ma', alpha=a)
        a = int(255 * eo((u - 1.7) / 0.4))
        d.line([(cx - 330, 1192), (cx - 150, 1192)], fill=RED + (a,), width=4)
        d.line([(cx + 150, 1192), (cx + 330, 1192)], fill=RED + (a,), width=4)
        ar_text(d, (cx, 1160), 'أوقات العمل', 50, 'Black', INK, anchor='ma', alpha=a)
        for i, (k_, v_) in enumerate([('الفترة الصباحية', '7:30 ص – 1:00 م'), ('الفترة المسائية', '3:30 م – 8:00 م')]):
            p = eo((u - 1.9 - i * BEAT / 2) / 0.4)
            if p <= 0:
                continue
            y = 1252 + i * 100; al = int(255 * p)
            card = Image.new('RGBA', (W, H))
            ImageDraw.Draw(card).rounded_rectangle((cx - 330, y, cx + 330, y + 80), 18, fill=(255, 255, 255, int(225 * p)))
            img.alpha_composite(card)
            ar_text(d, (cx + 300, y + 18), k_, 32, 'SemiBold', MID, anchor='ra', alpha=al)
            ar_text(d, (cx - 300, y + 12), v_, 40, 'Black', INK, anchor='la', alpha=al)
        p = eo((u - 2.5) / 0.4)
        if p > 0:
            al = int(255 * p)
            ar_text(d, (cx + 330, 1478), 'السبت – الخميس', 36, 'Bold', INK, anchor='ra', alpha=al)
            pill = Image.new('RGBA', (W, H))
            ImageDraw.Draw(pill).rounded_rectangle((cx - 330, 1466, cx - 30, 1536), 35, fill=RED + (al,))
            img.alpha_composite(pill)
            ar_text(d, (cx - 180, 1474), 'الجمعة: إجازة', 36, 'Black', (255, 255, 255), anchor='ma', alpha=al)
        p = eo((u - 2.9) / 0.4)
        if p > 0:
            ar_text(d, (cx, 1610), 'المعبيلة الصناعية · شارع 1 · مسقط', 38, 'Bold', INK, anchor='ma', alpha=int(255 * p))
        base.alpha_composite(img, (0, 90))
        return base

    def frame_at(fi):
        t = fi / FPS
        if t < T(INTRO_END):
            img = intro(t)
        elif t >= T(CONTACT):
            img = contact(t, t - T(CONTACT))
        else:
            i = max(j for j, s in enumerate(SHOTS) if t >= T(s[0]))
            img = photo(i, t)
            img.alpha_composite(side)
            img.alpha_composite(overlay(i))
        return wipe(img, t).convert('RGB')

    if a.preview:
        ims = [frame_at(int(round(float(x) * FPS))).resize((360, 640)) for x in a.preview]
        cols = min(len(ims), 6); rows = (len(ims) + cols - 1) // cols
        sheet = Image.new('RGB', (cols * 360, rows * 640))
        for i, im in enumerate(ims):
            sheet.paste(im, ((i % cols) * 360, (i // cols) * 640))
        sheet.save(os.path.join(WORK, 'sheet.jpg')); print(os.path.join(WORK, 'sheet.jpg')); return

    total = int(round(DUR * FPS)); silent = os.path.join(WORK, 'reel-silent.mp4')
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                            '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '16', '-preset', 'medium',
                            '-pix_fmt', 'yuv420p', '-movflags', '+faststart', silent], stdin=subprocess.PIPE)
    for fi in range(total):
        enc.stdin.write(np.asarray(frame_at(fi)).tobytes())
    enc.stdin.close(); enc.wait()
    out = os.path.join(WORK, 'reel.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', MUSIC, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                    '-af', 'afade=t=out:st=%g:d=0.6' % (DUR - 0.6), '-c:a', 'aac', '-b:a', '256k', '-shortest', out], check=True)
    print(out, total, 'frames', round(DUR, 2), 's')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--photos', nargs=3, required=True); ap.add_argument('--preview', nargs='*')
    main(ap.parse_args())
