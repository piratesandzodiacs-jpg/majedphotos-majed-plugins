"""Kinetic type over the clean garage reel (out/reel-clean.mp4 -> out/reel-kinetic.mp4).

English by default (the garage owner's choice for this reel); `ar` gives the Arabic version, right to left.
Garage look from majed-video/video-ad-editor/references/garage-brand.md: black / gold / white with red
for small details, Cairo, and the garage outro (logo, services, WhatsApp CTA, handle).
The text says what the footage shows: a Ford Mustang GT (GT badge, tri-bar tail lights,
twin hood vents) taken apart, front end opened up, then in the paint booth. The finished car
is not in the footage, so it closes on "the result in part 2".
Timing comes from out/reel-clean.json (written by clean.py), so every word lands on a cut.
Text stays inside the Reels safe area: clear of the top bar, the caption and the side buttons.

python3 kinetic.py [en|ar]                       -> out/reel-kinetic.mp4
python3 kinetic.py [en|ar] preview 0.5 2.0 ...   -> out/kinetic-sheet.jpg
"""
import json, math, os, subprocess, sys
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BRAND = os.path.join(ROOT, 'majed-video/video-ad-editor/brand')
CAIRO = os.path.join(ROOT, 'majed-video/video-ad-editor/motion/fonts/Cairo-VF.ttf')
MONO_F = '/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Medium.ttf'
W, H, FPS = 1080, 1920, 30
BASE = os.path.join(HERE, 'out/reel-clean.mp4')
OUT = os.path.join(HERE, 'out/reel-kinetic.mp4')

# garage palette: black, gold accent (black text on it), white, red only for small details
BG = (11, 11, 12); INK = (245, 245, 245); ACC = (242, 195, 49); CLAY = (168, 38, 31); MUT = (154, 163, 173)
HANDLE = '@repair_painting_cars'
PHONE = '98880043'

TEXT = {
    'en': dict(
        rtl=False,
        burst=('FORD', 'MUSTANG', 'GT', '5.0L V8'),
        chapters=[('01', 'TEARDOWN', 'HOOD UP  ·  WHEEL OFF'),
                  ('02', 'FRONT END', 'BUMPER OFF  ·  REPAIR WORK'),
                  ('03', 'PAINT BOOTH', 'IN THE BOOTH  ·  BEFORE PAINT')],
        finale=('THE RESULT', 'IN PART 2'),
        l1='MOOSA MOHSIN TRD GARAGE', l2='AL MABELA INDUSTRIAL  ·  MUSCAT',
        chips=['CHASSIS REPAIR', 'PAINT & BODY', 'POLISH & WRAP', 'TUNING'],
        cta='WHATSAPP US', sub='CALL OR WHATSAPP  —  WE REPLY'),
    'ar': dict(
        rtl=True,
        burst=('فورد', 'موستنق', 'GT', 'محرك V8 · سعة 5.0'),
        chapters=[('01', 'التفكيك', 'الكبوت مفتوح · التاير مفكوك'),
                  ('02', 'الواجهة', 'الصدام مفكوك · شغل تصليح'),
                  ('03', 'فرن الصبغ', 'داخل الفرن · قبل الصبغ')],
        finale=('النتيجة', 'بالجزء الثاني'),
        l1='كراج موسى محسن TRD', l2='المعبيلة الصناعية · مسقط',
        chips=['ترجيع شواصي', 'صبغ وتصليح', 'تلميع وتغليف', 'تعديل وتيونق'],
        cta='كلّمنا واتساب', sub='اتصال أو واتساب — نرد عليك'),
}
ARGS = sys.argv[1:]
LANG = ARGS.pop(0) if ARGS and ARGS[0] in TEXT else 'en'
T = TEXT[LANG]
RTL = T['rtl']

with open(os.path.join(HERE, 'out/reel-clean.json')) as f:
    TIMING = json.load(f)
C = TIMING['cuts']            # cut times; C[-1] is where the end card starts
BEAT = TIMING['beat']
B0 = TIMING['burst_end']      # fast burst before this, one cut per beat after
END = TIMING['end']
FIRST_BEAT_CUT = next(i for i, c in enumerate(C) if c >= B0 - 1e-3)


def cut(i):
    """Time of the i-th cut counted from the first full-beat cut."""
    return C[FIRST_BEAT_CUT + i]


def end_hit():
    """The biggest hit under the end card (this song: the last bar after its stop), to pulse the number on it."""
    sr, hop = 11025, 128
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(END), '-i', BASE, '-vn', '-ac', '1', '-ar', str(sr),
                          '-f', 'f32le', '-'], capture_output=True).stdout
    y = np.frombuffer(raw, np.float32)
    if len(y) < 4 * hop:
        return None
    e = np.sqrt(np.lib.stride_tricks.sliding_window_view(y, hop)[::hop].astype(np.float64) ** 2).mean(1)
    k = int(np.argmax(e[1:] - e[:-1]))
    return END + (k + 1) * hop / sr


HIT = end_hit()


def eo(x):
    x = min(max(x, 0.0), 1.0); return 1 - (1 - x) ** 3


def eio(x):
    x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)


def comp(c, im, x, y):
    """alpha_composite that tolerates images hanging off the frame edge."""
    x, y = int(x), int(y)
    sx, sy = max(0, -x), max(0, -y)
    if sx or sy:
        im = im.crop((sx, sy, im.width, im.height)); x += sx; y += sy
    if im.width > 0 and im.height > 0 and x < c.width and y < c.height:
        c.alpha_composite(im, (x, y))


def fade(im, a):
    if a >= 1:
        return im
    im = im.copy(); im.putalpha(im.getchannel('A').point(lambda v: int(v * max(0.0, a)))); return im


def shadow(c, im, x, y, blur=10, k=0.55, dy=5):
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); sh.putalpha(im.getchannel('A').point(lambda v: int(v * k)))
    comp(c, sh.filter(ImageFilter.GaussianBlur(blur)), x, y + dy)


# ---------------- text (raqm shaping; right to left for Arabic) ----------------
@lru_cache(maxsize=64)
def cairo(size, weight=900):
    f = ImageFont.truetype(CAIRO, size, layout_engine=ImageFont.Layout.RAQM)
    f.set_variation_by_axes([weight, 0])
    return f


PAD = 10
DIR = dict(direction='rtl', language='ar') if RTL else dict(direction='ltr', language='en')


@lru_cache(maxsize=1024)
def line_img(text, size, weight, color):
    """One shaped run; baseline at PAD + ascent, so runs of the same font share a baseline."""
    f = cairo(size, weight); asc, desc = f.getmetrics()
    w = int(math.ceil(f.getlength(text, **DIR)))
    im = Image.new('RGBA', (w + 2 * PAD, asc + desc + 2 * PAD), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((PAD, PAD), text, font=f, fill=color, **DIR)
    return im


def text_w(text, size, weight):
    return line_img(text, size, weight, INK).width - 2 * PAD


def fit(text, size, weight, maxw):
    """Largest size <= `size` at which the line fits in `maxw` px."""
    while size > 24 and text_w(text, size, weight) > maxw:
        size -= 4
    return size


def top_for(baseline, size, weight):
    return baseline - PAD - cairo(size, weight).getmetrics()[0]


def x_left(x, w, align):
    return x - w if align == 'r' else (x - w / 2 if align == 'c' else x)


def rise_len(text, dur=0.26, st=0.07):
    return dur + st * (len(text.split(' ')) - 1)


def rise(c, text, x, base, size, weight, t, t0, color=INK, out=None, align='l', dur=0.26, st=0.07):
    """Words rise one by one in reading order from behind a baseline mask; from `out` they rise away."""
    if t < t0 or (out is not None and t >= out + rise_len(text, dur, st)):
        return
    words = [w for w in text.split(' ') if w]
    gap = cairo(size, weight).getlength(' ') or size * 0.25
    ws = [text_w(w, size, weight) for w in words]
    total = sum(ws) + gap * (len(words) - 1)
    lh = line_img(words[0], size, weight, color).height
    layer = Image.new('RGBA', (int(total) + 2 * PAD, lh), (0, 0, 0, 0))
    pos = total + PAD if RTL else PAD   # RTL: first word at the right edge
    for i, (wd, ww) in enumerate(zip(words, ws)):
        p = eo((t - t0 - i * st) / dur)
        dy = (1 - p) * lh
        if out is not None:
            dy -= eio((t - out - i * st) / dur) * lh
        wx = pos - ww - PAD if RTL else pos - PAD
        if p > 0 and dy > -lh:
            comp(layer, line_img(wd, size, weight, color), wx, dy)  # layer edges are the mask
        pos += -(ww + gap) if RTL else ww + gap
    X = x_left(x, total, align) - PAD
    Y = top_for(base, size, weight)
    shadow(c, layer, X, Y)
    comp(c, layer, X, Y)


def wipe(c, text, x, base, size, weight, t, t0, color=MUT, out=None, align='l', dur=0.35):
    """Reveal in reading direction; fades out from `out`."""
    if t < t0 or (out is not None and t >= out + 0.15):
        return
    im = line_img(text, size, weight, color)
    p = eo((t - t0) / dur)
    m = Image.new('L', im.size, 0)
    span = (int(im.width * (1 - p)), 0, im.width, im.height) if RTL else (0, 0, int(im.width * p), im.height)
    ImageDraw.Draw(m).rectangle(span, fill=255)
    im = im.copy(); im.putalpha(Image.fromarray(np.minimum(np.asarray(im.getchannel('A')), np.asarray(m))))
    if out is not None and t >= out:
        im = fade(im, 1 - (t - out) / 0.15)
    X = x_left(x, im.width - 2 * PAD, align) - PAD
    Y = top_for(base, size, weight)
    shadow(c, im, X, Y, 8, 0.5, 3)
    comp(c, im, X, Y)


def slam(c, text, cx, base, size, weight, t, t0, color=INK, out=None):
    """Whole line punches in on the beat (scale 1.3 -> 1), centred."""
    if t < t0 or (out is not None and t >= out):
        return
    im = line_img(text, size, weight, color)
    s = 1.3 - 0.3 * eo((t - t0) / 0.2)
    im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BICUBIC)
    a = min(1.0, (t - t0) / 0.06)
    if out is not None and t > out - 0.1:
        a *= max(0.0, (out - t) / 0.1)
    im = fade(im, a)
    asc = cairo(size, weight).getmetrics()[0]
    X = cx - im.width / 2
    Y = base - (PAD + asc) * s
    shadow(c, im, X, Y, 14, 0.6, 8)
    comp(c, im, X, Y)


def gold_box(c, text, x, top, size, weight, t, t0, fg=BG, bg=ACC, pad=(26, 8), out=None, align='l', font=None,
             pulse=None):
    """Gold box wipes in (reading direction), text rises inside; from `out` it wipes on away (0.16 s).
    `pulse`: a time at which the box kicks up in size and settles back (on a musical hit)."""
    if t < t0 or (out is not None and t >= out + 0.16):
        return
    if font == 'mono':
        f = ImageFont.truetype(MONO_F, size); tw = int(f.getlength(text)); asc, desc = f.getmetrics()
        th = asc + desc
    else:
        f = cairo(size, weight); tw = text_w(text, size, weight); th = int(size * 1.15)
    bw, bh = tw + 2 * pad[0], th + 2 * pad[1]
    X = int(x_left(x, bw, align))
    p = eo((t - t0) / 0.18); q = eo((t - out) / 0.16) if out is not None and t >= out else 0
    if RTL:   # grows leftwards, then leaves leftwards
        a, z = bw - int(bw * p), bw - int(bw * q)
    else:     # grows rightwards, then leaves rightwards
        a, z = int(bw * q), int(bw * p)
    if z <= a:
        return
    layer = Image.new('RGBA', (bw, bh), bg + (255,))
    tp = eo((t - t0 - 0.06) / 0.22)
    d = ImageDraw.Draw(layer)
    yy = pad[1] + int((1 - tp) * bh * 0.7)
    if font == 'mono':
        d.text((pad[0], yy), text, font=f, fill=fg)
    else:  # Cairo has tall metrics: baseline at 80% of the text band centres the glyph body
        d.text((pad[0], yy + int(th * 0.80)), text, font=f, fill=fg, anchor='ls', **DIR)
    m = Image.new('L', (bw, bh), 0); ImageDraw.Draw(m).rectangle((a, 0, z, bh), fill=255)
    layer.putalpha(m)
    if pulse is not None and t >= pulse:
        k = 1 + 0.14 * math.exp(-(t - pulse) / 0.12)
        if k > 1.004:
            glow = Image.new('RGBA', (bw + 80, bh + 80), (0, 0, 0, 0))
            ImageDraw.Draw(glow).rounded_rectangle((40, 40, bw + 40, bh + 40), radius=12,
                                                   fill=ACC + (int(160 * (k - 1) / 0.14),))
            comp(c, glow.filter(ImageFilter.GaussianBlur(22)), X - 40, top - 40)
            layer = layer.resize((int(bw * k), int(bh * k)), Image.BICUBIC)
            comp(c, layer, X - (layer.width - bw) / 2, top - (layer.height - bh) / 2)
            return bw
    comp(c, layer, X, top)
    return bw


def bar(c, x, y, length, t, t0, dur, color=CLAY, width=5, out=None):
    """Line grows in reading direction from `x` over `dur`; from `out` it retracts the same way."""
    if t < t0 or (out is not None and t >= out + 0.2):
        return
    p = eo((t - t0) / dur) if dur > 0 else 1
    q = eo((t - out) / 0.2) if out is not None and t >= out else 0
    a, z = (x - int(length * p), x - int(length * q)) if RTL else (x + int(length * q), x + int(length * p))
    if z > a:
        ImageDraw.Draw(c).rectangle((a, y, z, y + width), fill=color)


def tag(c, text, t, t0, out):
    """Account handle on a dark pill: top right for Arabic, top left for English."""
    if not (t0 <= t < out):
        return
    f = ImageFont.truetype(MONO_F, 26); w = int(f.getlength(text)); y = 250
    x = 1000 - w if RTL else 80
    n = min(len(text), int((t - t0) / 0.016) + 1)
    a = int(150 * eo((t - t0) / 0.25))
    ImageDraw.Draw(c).rounded_rectangle((x - 18, y - 9, x + w + 18, y + 41), radius=25, fill=(0, 0, 0, a))
    ImageDraw.Draw(c).text((x, y), text[:n], font=f, fill=INK)


@lru_cache(maxsize=2)
def shade():
    """Soft dark gradient over the lower part so white type reads on bright shop floors."""
    yy = np.arange(H, dtype=np.float32)[:, None]
    a = np.clip((yy - 820) / 700, 0, 1) ** 1.2 * 190 * np.ones((1, W), np.float32)
    im = Image.new('RGBA', (W, H), BG + (255,)); im.putalpha(Image.fromarray(a.astype(np.uint8)))
    return im


@lru_cache(maxsize=2)
def logo(width):
    im = Image.open(os.path.join(BRAND, 'logo-wide.png')).convert('RGBA')
    return im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)


def chip(c, text, cx, top, t, t0):
    """Service capsule: dark fill, gold outline, white text; pops in."""
    if t < t0:
        return
    size, weight = 36, 650
    tw = text_w(text, size, weight); bw, bh = tw + 60, 70
    s = 0.85 + 0.15 * eo((t - t0) / 0.2); a = min(1.0, (t - t0) / 0.12)
    im = Image.new('RGBA', (bw, bh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((1, 1, bw - 2, bh - 2), radius=bh // 2, fill=(26, 26, 28, 255), outline=ACC, width=2)
    d.text((bw / 2, int(bh * 0.73)), text, font=cairo(size, weight), fill=INK, anchor='ms', **DIR)
    im = fade(im.resize((int(bw * s), int(bh * s)), Image.BICUBIC), a)
    comp(c, im, cx - im.width / 2, top + (bh - im.height) / 2)


# chapter block: right-aligned at XR for Arabic, left-aligned at XL for English.
# Side buttons start ~x 960 below y 1130; the Reels caption starts ~y 1580.
XR, XL = 940, 80
TOP_Y = 1200
CH_CUTS = [(0, 4), (4, 9), (9, 14)]   # chapters by cut index; the finale runs from cut 14 to the end card


def overlay(t):
    c = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    if t < END:
        c.alpha_composite(shade())

    # ---- burst: the car's name slams on the fast cuts ----
    make, model, badge, spec = T['burst']
    if t < B0 + 0.3:
        slam(c, make, 540, 1200, fit(make, 150, 1000, 860), 1000, t, C[1], out=C[3])
        slam(c, model, 540, 1200, fit(model, 170, 1000, 860), 1000, t, C[3], out=B0)
        gold_box(c, badge, 540, 1282, 96, 1000, t, C[4], align='c', out=B0 - 0.16)
        wipe(c, spec, 540, 1478, 38, 700, t, C[5], INK, out=B0 - 0.15, align='c', dur=0.25)

    # ---- chapters; each one is fully gone by the next chapter's first cut ----
    for (a, z), (num, word, sub) in zip(CH_CUTS, T['chapters']):
        s0, s1 = cut(a), cut(z)
        if not (s0 <= t < s1):
            continue
        out = s1 - rise_len(word) - 0.03
        x0, al = (XR, 'r') if RTL else (XL, 'l')
        bw = gold_box(c, num, x0, TOP_Y, 36, 900, t, s0, pad=(14, 6), out=out, align=al, font='mono') or 74
        sx = x0 - bw - 18 if RTL else x0 + bw + 18
        wipe(c, sub, sx, TOP_Y + 44, 32, 650, t, s0 + 0.08, MUT, out=out, align=al)
        rise(c, word, x0, TOP_Y + 205, fit(word, 128, 1000, 860), 1000, t, s0 + 0.04, INK, out=out, align=al)
        bar(c, x0, TOP_Y + 268, 860, t, s0 + 0.1, s1 - s0 - 0.5, CLAY, 5, out=out)

    # ---- finale over the tail lights: the job isn't finished in the footage ----
    big, small = T['finale']
    f0 = cut(14)
    if f0 <= t < END:
        slam(c, big, 540, 1200, fit(big, 190, 1000, 900), 1000, t, f0, out=END)
        gold_box(c, small, 540, 1292, 64, 900, t, cut(15), align='c', out=END - 0.16)

    # ---- end card (garage outro) over blurred shop footage: logo, name, services, WhatsApp ----
    if t >= END:
        e, B = END, BEAT
        c.alpha_composite(end_dim())
        lg = logo(600); s = 1.12 - 0.12 * eo((t - e) / 0.35)
        im = fade(lg.resize((int(lg.width * s), int(lg.height * s)), Image.LANCZOS), min(1.0, (t - e) / 0.2))
        comp(c, im, 540 - im.width / 2, 480 - im.height / 2)
        rise(c, T['l1'], 540, 750, fit(T['l1'], 62, 800, 940), 800, t, e + 0.5 * B, INK, align='c')
        wipe(c, T['l2'], 540, 818, fit(T['l2'], 40, 600, 940), 600, t, e + 0.8 * B, MUT, align='c')
        for i, txt in enumerate(T['chips']):          # 2 x 2 capsules in reading order
            row, col = divmod(i, 2)
            first_side = 1 if RTL else -1
            cx = 540 + (first_side if col == 0 else -first_side) * 185
            chip(c, txt, cx, 868 + row * 88, t, e + (1.0 + 0.25 * i) * B)
        rise(c, T['cta'], 540, 1180, fit(T['cta'], 108, 1000, 940), 1000, t, e + 2.25 * B, INK, align='c')
        gold_box(c, PHONE, 540, 1222, 86, 1000, t, e + 2.75 * B, align='c', pad=(46, 10))
        wipe(c, T['sub'], 540, 1412, fit(T['sub'], 40, 600, 940), 600, t, e + 3.25 * B, INK, align='c')
    return c


@lru_cache(maxsize=1)
def end_dim():
    """Darkens the blurred shop behind the end card: heavier in the middle where the type sits."""
    yy = np.arange(H, dtype=np.float32)[:, None]
    a = 150 + 70 * np.exp(-((yy - 950) / 520) ** 2) * np.ones((1, W), np.float32)
    im = Image.new('RGBA', (W, H), BG + (255,)); im.putalpha(Image.fromarray(a.astype(np.uint8)))
    return im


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
    if ARGS and ARGS[0] == 'preview':
        ts = [float(x) for x in ARGS[1:]]
        want = {int(round(x * FPS)): x for x in ts}
        th = []
        for i, fr in enumerate(frames(BASE)):
            if i in want:
                im = fr.convert('RGBA'); im.alpha_composite(overlay(want[i]))
                im = im.convert('RGB').resize((360, 640))
                ImageDraw.Draw(im).text((6, 6), '%.2f' % want[i], fill='yellow', font=ImageFont.truetype(MONO_F, 20))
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
