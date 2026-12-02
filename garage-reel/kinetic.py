"""Kinetic type over the clean garage reel (out/reel-clean.mp4 -> out/reel-kinetic.mp4).

The text says what the footage shows: a Ford Mustang GT (S650, 5.0L V8 - GT badge,
tri-bar tail lights, twin hood vents) stripped down, front end opened up, then in
the paint booth. The finished car is not in the footage, so it closes on "PART 2".
Timing comes from out/reel-clean.json (written by clean.py), so every word lands on a cut.
Text stays inside the Instagram Reels safe area (clear of the top bar, the caption and the side buttons).

python3 kinetic.py                       -> out/reel-kinetic.mp4
python3 kinetic.py preview 0.5 2.0 ...   -> out/kinetic-sheet.jpg
"""
import json, math, os, subprocess, sys
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
BASE = os.path.join(HERE, 'out/reel-clean.mp4')
OUT = os.path.join(HERE, 'out/reel-kinetic.mp4')
BLACK_F = '/usr/share/fonts/opentype/inter/InterDisplay-Black.otf'
XB_F = '/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf'
MONO_F = '/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Medium.ttf'
RED = (215, 25, 45); WHITE = (255, 255, 255); GREY = (200, 200, 200)

with open(os.path.join(HERE, 'out/reel-clean.json')) as f:
    TIMING = json.load(f)
C = TIMING['cuts']            # cut times; C[-1] is where the black end card starts
BEAT = TIMING['beat']
B0 = TIMING['burst_end']      # fast burst before this, one cut per beat after
END = TIMING['end']
FIRST_BEAT_CUT = next(i for i, c in enumerate(C) if c >= B0 - 1e-3)


def cut(i):
    """Time of the i-th cut counted from the first full-beat cut (negative = inside the burst)."""
    return C[FIRST_BEAT_CUT + i]


def eo(x):
    x = min(max(x, 0.0), 1.0); return 1 - (1 - x) ** 3


def eio(x):
    x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)


@lru_cache(maxsize=32)
def font(p, s): return ImageFont.truetype(p, s)


@lru_cache(maxsize=512)
def glyph(ch, path, size, color):
    f = font(path, size)
    asc, desc = f.getmetrics()
    im = Image.new('RGBA', (int(math.ceil(f.getlength(ch))) + 8, asc + desc + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4, 4), ch, font=f, fill=color)
    return im


def text_w(text, path, size, track=0):
    f = font(path, size)
    return sum(f.getlength(c) for c in text) + track * (len(text) - 1)


def stagger_for(text):
    return min(0.03, 0.16 / max(1, len(text)))


def rise_len(text, dur=0.24):
    """How long a rise-out takes, so it can be finished before the next cut."""
    return dur + stagger_for(text) * len(text)


def rise(c, text, x, y, path, size, t, t0, color=WHITE, track=0, dur=0.24, out=None, align='l'):
    """Letters rise one by one from behind a baseline mask; from `out` they rise away the same way."""
    st = stagger_for(text)
    if t < t0 or (out is not None and t >= out + rise_len(text, dur)):
        return
    if align == 'c':
        x = int(x - text_w(text, path, size, track) / 2)
    f = font(path, size); asc, desc = f.getmetrics(); lh = asc + desc
    layer = Image.new('RGBA', (int(text_w(text, path, size, track)) + 20, lh + 8), (0, 0, 0, 0))
    cx = 0.0
    for i, ch in enumerate(text):
        p = eo((t - t0 - i * st) / dur)
        dy = (1 - p) * lh
        if out is not None:
            dy -= eio((t - out - i * st) / dur) * lh
        if p > 0:
            layer.alpha_composite(glyph(ch, path, size, color), (int(cx), int(dy)))
        cx += f.getlength(ch) + track
    # soft shadow so white letters hold on bright floors
    sh = Image.new('RGBA', layer.size, (0, 0, 0, 0)); sh.putalpha(layer.getchannel('A').point(lambda v: int(v * 0.5)))
    c.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)), (x - 4, y + 4))
    c.alpha_composite(layer, (x - 4, y - 4))


def slam(c, text, cx, cy, path, size, t, t0, color=WHITE, track=0, out=None):
    """Whole word punches in on the beat (scale 1.3 -> 1, quick fade in), with a soft shadow."""
    if t < t0 or (out is not None and t >= out):
        return
    f = font(path, size); asc, desc = f.getmetrics()
    im = Image.new('RGBA', (int(text_w(text, path, size, track)) + 40, asc + desc + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im); x = 20
    for ch in text:
        d.text((x, 20), ch, font=f, fill=color); x += f.getlength(ch) + track
    p = eo((t - t0) / 0.2); s = 1.3 - 0.3 * p
    im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BICUBIC)
    a = min(1.0, (t - t0) / 0.06)
    if out is not None and t > out - 0.1:
        a *= max(0.0, (out - t) / 0.1)
    al = im.getchannel('A').point(lambda v: int(v * a))
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); sh.putalpha(al.point(lambda v: int(v * 0.6)))
    c.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)), (int(cx - im.width / 2), int(cy - im.height / 2) + 8))
    im.putalpha(al)
    c.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


def red_box(c, text, x, y, path, size, t, t0, fg=WHITE, bg=RED, pad=(22, 10), out=None, align='l'):
    """Box wipes in left->right and the text rises inside it; from `out` it wipes away to the right (0.16 s)."""
    if t < t0 or (out is not None and t >= out + 0.16):
        return
    f = font(path, size); asc, desc = f.getmetrics()
    bw, bh = int(f.getlength(text)) + 2 * pad[0], asc + desc + 2 * pad[1] - int(desc * 0.6)
    if align == 'c':
        x = int(x - bw / 2)
    p = eo((t - t0) / 0.18); q = eo((t - out) / 0.16) if out is not None and t >= out else 0
    x0, x1 = x + int(bw * q), x + int(bw * p)
    if x1 <= x0:
        return
    layer = Image.new('RGBA', (bw, bh), bg + (255,))
    tp = eo((t - t0 - 0.06) / 0.22)
    ImageDraw.Draw(layer).text((pad[0], pad[1] + int((1 - tp) * bh * 0.7) - int(desc * 0.3)), text, font=f, fill=fg)
    m = Image.new('L', (bw, bh), 0); ImageDraw.Draw(m).rectangle((x0 - x, 0, x1 - x, bh), fill=255)
    layer.putalpha(m)
    c.alpha_composite(layer, (x, y))


def bar(c, x, y, length, t, t0, dur, color=RED, width=4, out=None):
    """Progress line drawing left->right over `dur`; from `out` it retracts to the right."""
    if t < t0 or (out is not None and t >= out + 0.2):
        return
    p = eo((t - t0) / dur) if dur > 0 else 1
    q = eo((t - out) / 0.2) if out is not None and t >= out else 0
    a, z = x + int(length * q), x + int(length * p)
    if z > a:
        ImageDraw.Draw(c).rectangle((a, y, z, y + width), fill=color)


def mono(c, text, x, y, size, t, t0, color=GREY, out=None, align='l'):
    """Typewriter in (red block cursor while typing); from `out` it deletes itself just as fast."""
    if t < t0:
        return
    rate = 0.016
    n = min(len(text), int((t - t0) / rate) + 1)
    if out is not None and t >= out:
        n = min(n, len(text) - int((t - out) / (rate * 0.6)))
        if n <= 0:
            return
    f = font(MONO_F, size)
    if align == 'c':
        x = int(x - f.getlength(text) / 2)
    d = ImageDraw.Draw(c); s = text[:n]
    d.text((x, y), s, font=f, fill=color)
    if n < len(text):
        cw = f.getlength(s); d.rectangle((x + cw + 2, y + 4, x + cw + size * 0.6, y + size + 2), fill=RED)


def tag(c, text, x, y, t, t0, out):
    """Small handle-style tag on a dark pill (like the account tag on the reference reel)."""
    if not (t0 <= t < out):
        return
    f = font(MONO_F, 26); w = int(f.getlength(text))
    a = int(150 * eo((t - t0) / 0.25))
    pill = Image.new('RGBA', (w + 36, 50), (0, 0, 0, 0))
    ImageDraw.Draw(pill).rounded_rectangle((0, 0, w + 35, 49), radius=25, fill=(0, 0, 0, a))
    c.alpha_composite(pill, (x - 18, y - 9))
    mono(c, text, x, y, 26, t, t0, WHITE)


@lru_cache(maxsize=2)
def shade():
    """Soft dark gradient over the lower half so white type reads on bright shop floors."""
    yy = np.arange(H, dtype=np.float32)[:, None]
    a = np.clip((yy - 820) / 700, 0, 1) ** 1.2 * 190 * np.ones((1, W), np.float32)
    im = Image.new('RGBA', (W, H), (0, 0, 0, 255)); im.putalpha(Image.fromarray(a.astype(np.uint8)))
    return im


# Chapters: (first cut, last cut, number, word, what the shots show)
CHAPTERS = [
    (0, 4, '01', 'TEARDOWN', 'HOOD UP  //  WHEEL OFF  //  STRIPPED'),
    (4, 9, '02', 'FRONT END', 'BUMPER OFF  //  BODY & PANEL WORK'),
    (9, 14, '03', 'PAINT BOOTH', 'IN THE BOOTH  //  READY FOR PAINT'),
]
X = 80                 # left margin
TOP_Y = 1210           # chapter block top (block ends ~1480; Reels caption zone starts ~1500)


def overlay(t):
    c = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    if t < END:
        c.alpha_composite(shade())

    # ---- burst: the car's name slams on the fast cuts ----
    if t < B0 + 0.3:
        slam(c, 'FORD', 540, 1150, BLACK_F, 120, t, C[1], track=22, out=C[3])
        slam(c, 'MUSTANG', 540, 1150, BLACK_F, 140, t, C[3], track=6, out=B0)
        red_box(c, 'GT', 540, 1262, BLACK_F, 112, t, C[4], align='c', out=B0 - 0.16)
        mono(c, 'S650  //  5.0L V8', 540, 1420, 30, t, C[5], WHITE, out=B0 - 0.12, align='c')

    # ---- chapters, bottom-left; each one is fully gone by the next chapter's first cut ----
    for a, z, num, word, sub in CHAPTERS:
        s0, s1 = cut(a), cut(z)
        if not (s0 <= t < s1):
            continue
        size = 118 if len(word) <= 9 else 104
        out = s1 - rise_len(word) - 0.02
        red_box(c, num, X, TOP_Y, MONO_F, 40, t, s0, pad=(14, 6), out=out)
        mono(c, sub, X + 106, TOP_Y + 12, 28, t, s0 + 0.08, GREY, out=out)
        rise(c, word, X, TOP_Y + 72, BLACK_F, size, t, s0 + 0.04, WHITE, track=2, out=out)
        bar(c, X, TOP_Y + 245, 820, t, s0 + 0.1, s1 - s0 - 0.5, RED, 4, out=out)

    # ---- finale over the tail lights: the job isn't finished in the footage, so tease part 2 ----
    f0 = cut(14)
    if f0 <= t < END:
        slam(c, 'PART 2', 540, 1180, BLACK_F, 210, t, f0, track=4, out=END)
        red_box(c, 'COMING SOON', 540, 1320, XB_F, 64, t, cut(15), align='c', out=END - 0.16)

    # account-style tag, top-left, under the Reels top bar
    tag(c, 'MOOSA MOHSIN TRD', X, 250, t, B0, END)

    # ---- end card on black: name, then details one beat apart ----
    if t >= END:
        e = END
        # the song ends ~2.6 s into the card, so everything is in by 2.4 s (beats, then half beats)
        rise(c, 'MOOSA', 540, 520, BLACK_F, 210, t, e + 0.04, WHITE, track=4, align='c')
        rise(c, 'MOHSIN', 540, 740, BLACK_F, 210, t, e + BEAT, WHITE, track=4, align='c')
        red_box(c, 'TRD', 540, 985, BLACK_F, 120, t, e + 2 * BEAT, align='c')
        mono(c, 'PAINT & BODY  //  MUSCAT, OMAN', 540, 1190, 32, t, e + 2.5 * BEAT, WHITE, align='c')
        bar(c, 240, 1252, 600, t, e + 2.5 * BEAT + 0.1, 0.4, RED, 3)
        mono(c, 'SAT - THU', 540, 1290, 28, t, e + 3 * BEAT, GREY, align='c')
        mono(c, '7:30 AM - 1:00 PM  |  3:30 PM - 8:00 PM', 540, 1335, 28, t, e + 3 * BEAT + 0.1, GREY, align='c')
        mono(c, 'AL MABELA INDUSTRIAL, STREET 1', 540, 1380, 28, t, e + 3.5 * BEAT, GREY, align='c')
    return c


def frames(path):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         stdout=subprocess.PIPE)
    n = W * H * 3
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        yield Image.frombuffer('RGB', (W, H), buf, 'raw', 'RGB', 0, 1)
    p.wait()


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'preview':
        ts = [float(x) for x in sys.argv[2:]]
        want = {int(round(x * FPS)): x for x in ts}
        th = []
        for i, fr in enumerate(frames(BASE)):
            if i in want:
                im = fr.convert('RGBA'); im.alpha_composite(overlay(want[i]))
                im = im.convert('RGB').resize((360, 640))
                ImageDraw.Draw(im).text((6, 6), '%.2f' % want[i], fill='yellow', font=font(MONO_F, 20))
                th.append(im)
        cols = min(6, len(th)); rows = math.ceil(len(th) / cols)
        sheet = Image.new('RGB', (cols * 360, rows * 640), 'gray')
        for k, im in enumerate(th):
            sheet.paste(im, ((k % cols) * 360, (k // cols) * 640))
        sheet.save(os.path.join(HERE, 'out/kinetic-sheet.jpg'), quality=85)
        return
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                           '-r', str(FPS), '-i', '-', '-i', BASE, '-map', '0:v', '-map', '1:a', '-c:v', 'libx264',
                           '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-c:a', 'copy',
                           '-movflags', '+faststart', OUT], stdin=subprocess.PIPE)
    for i, fr in enumerate(frames(BASE)):
        im = fr.convert('RGBA'); im.alpha_composite(overlay(i / FPS))
        ff.stdin.write(im.convert('RGB').tobytes())
    ff.stdin.close(); ff.wait()
    print('done', OUT)


if __name__ == '__main__':
    main()
