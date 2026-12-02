#!/usr/bin/env python3
"""ختام الكراج فوق فيديو متحرك (بدل الخلفية الثابتة): مشهد الشعار + مشهد «Contact us».

  python3 48_endcard.py <endcard.json> <out.mp4>

endcard.json:
{ "size":[1080,1920], "fps":30,
  "logo":"brand/logo.png",
  "scene_a":{"bg":"bg_a.mp4","dur":1.9,"ring":"BODYWORK|PAINT|CHASSIS|DETAILING","follow":["Follow","for","*more"]},
  "scene_b":{"bg":"bg_b.mp4","dur":6.57,"title":["Contact","*us"],"ribbon":["CALL","WHATSAPP"],
             "numbers":["98880043","94980880","24455888"],
             "line1":"SEND A PHOTO OF THE DAMAGE ON WHATSAPP","line2":"WE'LL REPLY WITH A PRICE",
             "address":"AL MAABILAH INDUSTRIAL AREA · ST. 1 · MUSCAT"},
  "dim":0.42 }   ← "times" بكل مشهد = أوقات دخول العناصر (على النبضات)
الخلفية فيديو (يتعتّم ويتغبّش شوي حتى النص ينقرا). كلمة تبدأ بـ* = ذهبي.
"""
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INTER = os.path.join(SKILL, 'motion/fonts/Inter-VF.ttf')
GOLD, WHITE, RED, DARK = (242, 195, 49), (255, 255, 255), (196, 43, 43), (40, 8, 8)


def font(size, weight='Black'):
    f = ImageFont.truetype(INTER, int(size))
    f.set_variation_by_name(weight)
    return f


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def back(x):
    x = min(max(x, 0.0), 1.0)
    return 1 + 2.4 * (x - 1) ** 3 + 1.4 * (x - 1) ** 2


def paste(base, im, cx, cy, a=1.0):
    if a <= 0.01:
        return
    if a < 1:
        im = im.copy()
        im.putalpha(im.getchannel('A').point(lambda v: int(v * a)))
    base.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


def scaled(im, s):
    if abs(s - 1) < 0.01:
        return im
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)


def text_im(txt, f, col, shadow=True):
    l, t, r, b = f.getbbox(txt)
    pad = int(f.size * 0.25)
    im = Image.new('RGBA', (r - l + pad * 2, b - t + pad * 2), (0, 0, 0, 0))
    if shadow:
        ImageDraw.Draw(im).text((pad - l, pad - t + f.size * 0.06), txt, font=f, fill=(*DARK, 220))
        im = im.filter(ImageFilter.GaussianBlur(f.size * 0.04))
    ImageDraw.Draw(im).text((pad - l, pad - t), txt, font=f, fill=(*col, 255))
    return im


def words_im(words, f, gap):
    """كلمات بسطر وحد؛ * = ذهبي. يرجّع صورة كل كلمة ومكانها من النص."""
    pad = int(f.size * 0.25)
    ims = [text_im(w.lstrip('*'), f, GOLD if w.startswith('*') else WHITE) for w in words]
    total = sum(i.width - 2 * pad for i in ims) + gap * (len(ims) - 1)
    x, out = -total / 2, []
    for im in ims:
        out.append((im, x + (im.width - 2 * pad) / 2))
        x += im.width - 2 * pad + gap
    return out


def star(size, col):
    s = size * 4
    im = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    c, r1, r2 = s / 2, s / 2, s * 0.13
    pts = []
    for k in range(8):
        a = math.pi / 4 * k - math.pi / 2
        r = r1 if k % 2 == 0 else r2
        pts.append((c + r * math.cos(a), c + r * math.sin(a)))
    ImageDraw.Draw(im).polygon(pts, fill=(*col, 255))
    return im.resize((size, size), Image.LANCZOS)


# أيقونة «call» من Material Icons (Google · Apache-2.0) — مسار SVG بمربع 24×24
PHONE_PATH = ('M6.62 10.79c1.44 2.83 3.76 5.14 6.59 6.59l2.2-2.2c.27-.27.67-.36 1.02-.24 1.12.37 2.33.57 3.57.57'
              '.55 0 1 .45 1 1V20c0 .55-.45 1-1 1-9.39 0-17-7.61-17-17 0-.55.45-1 1-1h3.5c.55 0 1 .45 1 1 0 1.25.2 '
              '2.45.57 3.57.11.35.03.74-.25 1.02l-2.2 2.2z')


def svg_points(path, scale):
    """يحوّل مسار SVG بسيط (M L H V C Z، نسبي أو مطلق) لنقاط مضلع."""
    import re
    toks = re.findall(r'[MmLlHhVvCcZz]|-?\d*\.?\d+(?:e-?\d+)?', path)
    pts, i, cmd, x, y = [], 0, None, 0.0, 0.0
    num = lambda: float(toks[i])
    while i < len(toks):
        if re.match(r'[A-Za-z]', toks[i]):
            cmd = toks[i]; i += 1
            if cmd in 'Zz':
                continue
        if cmd in 'Mm':
            dx, dy = float(toks[i]), float(toks[i + 1]); i += 2
            x, y = (x + dx, y + dy) if cmd == 'm' else (dx, dy)
            pts.append((x, y)); cmd = 'l' if cmd == 'm' else 'L'
        elif cmd in 'Ll':
            dx, dy = float(toks[i]), float(toks[i + 1]); i += 2
            x, y = (x + dx, y + dy) if cmd == 'l' else (dx, dy)
            pts.append((x, y))
        elif cmd in 'Hh':
            v = float(toks[i]); i += 1
            x = x + v if cmd == 'h' else v
            pts.append((x, y))
        elif cmd in 'Vv':
            v = float(toks[i]); i += 1
            y = y + v if cmd == 'v' else v
            pts.append((x, y))
        elif cmd in 'Cc':
            c = [float(t) for t in toks[i:i + 6]]; i += 6
            if cmd == 'c':
                c = [c[0] + x, c[1] + y, c[2] + x, c[3] + y, c[4] + x, c[5] + y]
            for k in range(1, 9):
                t = k / 8
                bx = (1 - t) ** 3 * x + 3 * (1 - t) ** 2 * t * c[0] + 3 * (1 - t) * t * t * c[2] + t ** 3 * c[4]
                by = (1 - t) ** 3 * y + 3 * (1 - t) ** 2 * t * c[1] + 3 * (1 - t) * t * t * c[3] + t ** 3 * c[5]
                pts.append((bx, by))
            x, y = c[4], c[5]
        else:
            i += 1
    return [(px * scale, py * scale) for px, py in pts]


def phone_glyph(size, col):
    """سماعة تلفون (أيقونة call)."""
    s = size * 4
    im = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    k = s / 24 * 1.12
    off = (s - 24 * k) / 2
    pts = [(x + off, y + off) for x, y in svg_points(PHONE_PATH, k)]
    ImageDraw.Draw(im).polygon(pts, fill=(*col, 255))
    return im.resize((size, size), Image.LANCZOS)


def pin_glyph(size, col):
    s = size * 4
    im = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = s * 0.3
    d.ellipse([s / 2 - r, s * 0.08, s / 2 + r, s * 0.08 + 2 * r], fill=(*col, 255))
    d.polygon([(s / 2 - r * 0.86, s * 0.08 + r * 1.5), (s / 2 + r * 0.86, s * 0.08 + r * 1.5), (s / 2, s * 0.95)], fill=(*col, 255))
    d.ellipse([s / 2 - r * 0.4, s * 0.08 + r * 0.6, s / 2 + r * 0.4, s * 0.08 + r * 1.4], fill=(0, 0, 0, 0))
    return im.resize((size, size), Image.LANCZOS)


def icon_box(size, glyph_col, box_col):
    s = size
    im = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, s - 1, s - 1], radius=s * 0.26, fill=(*box_col, 255))
    g = phone_glyph(int(s * 0.62), glyph_col)
    im.alpha_composite(g, ((s - g.width) // 2, (s - g.height) // 2))
    return im


def number_box(num, W, H):
    bw, bh = int(W * 0.66), int(H * 0.058)
    im = Image.new('RGBA', (bw + 20, bh + 22), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([12, 14, bw + 12, bh + 14], radius=bh * 0.14, fill=(110, 18, 18, 255))      # ظل 3D
    d.rounded_rectangle([0, 0, bw, bh], radius=bh * 0.14, fill=(*GOLD, 255))
    ic = int(bh * 0.7)
    sq = Image.new('RGBA', (ic, ic), (0, 0, 0, 0))
    ImageDraw.Draw(sq).rounded_rectangle([0, 0, ic - 1, ic - 1], radius=ic * 0.2, fill=(30, 22, 10, 255))
    g = phone_glyph(int(ic * 0.66), GOLD)
    sq.alpha_composite(g, ((ic - g.width) // 2, (ic - g.height) // 2))
    im.alpha_composite(sq, (int(bh * 0.18), (bh - ic) // 2))
    f = font(bh * 0.62, 'Black')
    l, t, r, b = f.getbbox(num)
    tx = ic + bh * 0.18 + (bw - ic - bh * 0.18 - (r - l)) / 2 - l
    d.text((tx, (bh - (b - t)) / 2 - t), num, font=f, fill=(18, 12, 6, 255))
    return im


def ribbon_strip(words, W, H):
    """شريط أحمر بنص يتكرر (CALL ✦ WHATSAPP ✦ …) — يتحرك ويميل."""
    h = int(H * 0.043)
    f = font(h * 0.62, 'Black')
    unit = []
    for w in words:
        l, t, r, b = f.getbbox(w)
        tw = Image.new('RGBA', (r - l + int(h * 0.5), h), (0, 0, 0, 0))
        ImageDraw.Draw(tw).text((int(h * 0.25) - l, (h - (b - t)) / 2 - t), w, font=f, fill=(*WHITE, 255))
        unit.append(tw)
        st_ = star(int(h * 0.42), WHITE)
        sw = Image.new('RGBA', (int(h * 0.6), h), (0, 0, 0, 0))
        sw.alpha_composite(st_, ((sw.width - st_.width) // 2, (h - st_.height) // 2))
        unit.append(sw)
    uw = sum(i.width for i in unit)
    strip = Image.new('RGBA', (uw * 6, h), (*RED, 255))
    x = 0
    for _ in range(6):
        for i in unit:
            strip.alpha_composite(i, (x, 0))
            x += i.width
    return strip, uw


def ring_items(words, W):
    f = font(W * 0.048, 'Black')
    items = []
    for w in words:
        for ch in w:
            items.append((text_im(ch, f, GOLD, shadow=False), f.getlength(ch) * 1.18))
        items.append((star(int(W * 0.03), GOLD), W * 0.08))
    return items


def bg_frames(path, W, H):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, '-vf', f'scale={W}:{H}', '-f', 'rawvideo',
                          '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    n = W * H * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3)
    p.wait()


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    C = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    W, H = C.get('size', [1080, 1920])
    fps = C.get('fps', 30)
    here = os.path.dirname(os.path.abspath(sys.argv[1]))
    rel = lambda p_: p_ if os.path.isabs(p_) else (os.path.join(SKILL, p_) if os.path.exists(os.path.join(SKILL, p_)) else os.path.join(here, p_))
    A, B = C['scene_a'], C['scene_b']
    dim = float(C.get('dim', 0.42))
    logo = Image.open(rel(C['logo'])).convert('RGBA')
    logo = logo.crop(logo.getbbox())

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rr = np.hypot((xx - W / 2) / (W / 2), (yy - H * 0.47) / (H / 2))
    vig = np.clip(1 - 0.75 * np.clip(rr - 0.25, 0, 1) ** 1.3, 0.15, 1)[..., None].astype(np.float32)
    glow = ((np.exp(-((xx - W / 2) ** 2 + (yy - H * 0.47) ** 2) / (2 * (W * 0.38) ** 2)) * 0.55)[..., None]
            * np.array([120, 36, 16], np.float32) / 255).astype(np.float32)
    del yy, xx, rr
    R = W * 0.43
    logoA = scaled(logo, W * 0.86 / logo.width)
    halo = Image.new('L', (int(W * 1.1), int(W * 1.1)), 0)
    ImageDraw.Draw(halo).ellipse([W * 0.2, W * 0.2, W * 0.9, W * 0.9], fill=255)
    halo = halo.filter(ImageFilter.GaussianBlur(W * 0.12))
    haloA = Image.new('RGBA', halo.size, (255, 170, 90, 255))
    haloA.putalpha(halo.point(lambda v: int(v * 0.55)))
    ring = ring_items(A.get('ring', 'BODYWORK|PAINT|CHASSIS|DETAILING').split('|'), W)
    ring_scale = 2 * math.pi * R / sum(a for _, a in ring)        # يمط المسافات حتى تقفل الدائرة
    fol = words_im(A.get('follow', ['Follow', 'for', '*more']), font(W * 0.085, 'Black'), int(W * 0.022))

    logoB = scaled(logo, W * 0.4 / logo.width)
    phone = icon_box(int(W * 0.16), (20, 14, 6), GOLD)
    title = words_im(B.get('title', ['Contact', '*us']), font(W * 0.12, 'Black'), int(W * 0.028))
    strip, unit_w = ribbon_strip(B.get('ribbon', ['CALL', 'WHATSAPP']), W, H)
    nums = [number_box(n, W, H) for n in B.get('numbers', [])]
    l1 = text_im(B.get('line1', ''), font(W * 0.034, 'ExtraBold'), WHITE)
    l2 = text_im(B.get('line2', ''), font(W * 0.036, 'Black'), GOLD)
    addr = text_im(B.get('address', ''), font(W * 0.027, 'Bold'), WHITE)
    pin = pin_glyph(int(W * 0.036), (220, 60, 60))
    # أوقات دخول كل عنصر (ثواني من بداية المشهد) — على نبضات الموسيقى لو حطيتها بـ"times"
    TA = {'ring': 0.08, 'follow': [0.42, 0.52, 0.62], **A.get('times', {})}
    TB = {'phone': 0.1, 'title': [0.22, 0.34], 'ribbon': 0.35, 'numbers': [0.6, 0.78, 0.96], 'lines': [1.25, 1.4],
          'address': 1.6, **B.get('times', {})}
    flash_col = Image.new('RGBA', (W, H), (255, 244, 230, 255))
    black = Image.new('RGBA', (W, H), (0, 0, 0, 255))

    def bg_treat(img, k_glow):
        f = np.asarray(Image.fromarray(img).filter(ImageFilter.GaussianBlur(W * 0.004)), np.float32) / 255
        f = f * dim * vig + glow * k_glow
        return Image.fromarray((np.clip(f, 0, 1) * 255).astype(np.uint8)).convert('RGBA')

    def scene_a(img, lt, D):
        o = bg_treat(img, 1.0)
        cx, cy = W / 2, H * 0.47
        out_k = 1 - ease((lt - (D - 0.22)) / 0.2)
        paste(o, haloA, cx, cy, ease(lt / 0.4) * out_k * (0.85 + 0.15 * math.sin(lt * 6)))
        ra = ease((lt - TA['ring']) / 0.35) * out_k
        if ra > 0.01:                       # النص الدائري يلف حول الشعار
            ang = math.radians(-90) + lt * math.radians(48)
            for im, adv in ring:
                step = adv * ring_scale / R
                a_ = ang + step / 2
                r_im = im.rotate(-math.degrees(a_) - 90, resample=Image.BICUBIC, expand=True)
                paste(o, r_im, cx + R * math.cos(a_), cy + R * math.sin(a_), ra)
                ang += step
        s = 0.55 + 0.45 * back(lt / 0.45)
        lg = scaled(logoA, s)
        if lt < 0.3:
            lg = lg.filter(ImageFilter.GaussianBlur((0.3 - lt) * 40))
        paste(o, lg, cx, cy - W * 0.02, min(1, lt / 0.18) * out_k)
        for k, (im, dx) in enumerate(fol):          # Follow for more — كلمة كلمة
            p = (lt - TA['follow'][min(k, len(TA['follow']) - 1)]) / 0.25
            if p > 0:
                paste(o, scaled(im, 1.45 - 0.45 * back(p)), cx + dx, H * 0.69, min(1, p * 3) * out_k)
        fl = max(0.0, 1 - lt / 0.22) * 0.9 + max(0.0, (lt - (D - 0.12)) / 0.12) * 0.9   # ومضة دخول/خروج
        if fl > 0.01:
            o = Image.blend(o, flash_col, min(1, fl))
        return o

    def scene_b(img, lt, D):
        o = bg_treat(img, 0.6)
        p = ease(lt / 0.35)
        paste(o, scaled(logoB, 0.8 + 0.2 * p), W / 2, H * 0.165 - (1 - p) * H * 0.04, p)
        if lt > TB['phone']:                 # أيقونة التلفون + نبض
            if lt > TB['phone'] + 0.3:
                for k in range(2):
                    ph = (lt - TB['phone'] - 0.3 + k * 0.5) % 1.0
                    rr_ = W * (0.1 + 0.12 * ph)
                    rg = Image.new('RGBA', (int(rr_ * 2 + 8),) * 2, (0, 0, 0, 0))
                    ImageDraw.Draw(rg).ellipse([4, 4, rr_ * 2 + 4, rr_ * 2 + 4], outline=(*GOLD, int(200 * (1 - ph))),
                                               width=max(2, int(W * 0.006)))
                    paste(o, rg, W / 2, H * 0.28, min(1, (lt - TB['phone'] - 0.3) * 3))
            paste(o, scaled(phone, max(0.05, back((lt - TB['phone']) / 0.35))), W / 2, H * 0.28, min(1, (lt - TB['phone']) * 4))
        for k, (im, dx) in enumerate(title):         # Contact us
            p = (lt - TB['title'][min(k, len(TB['title']) - 1)]) / 0.28
            if p > 0:
                paste(o, scaled(im, 1.4 - 0.4 * back(p)), W / 2 + dx, H * 0.38, min(1, p * 3))
        p = ease((lt - TB['ribbon']) / 0.35)          # الشريط الأحمر يدخل ويتحرك
        if p > 0:
            off = int((lt * W * 0.22) % unit_w)
            seg = strip.crop((off, 0, off + int(W * 1.3), strip.height)).rotate(3, resample=Image.BICUBIC, expand=True)
            paste(o, seg, W / 2 - (1 - p) * W * 1.3, H * 0.452, 1)
        for k, nb in enumerate(nums):                 # الأرقام تنزلق وحدة ورا الثانية
            p = (lt - TB['numbers'][min(k, len(TB['numbers']) - 1)]) / 0.4
            if p > 0:
                e = back(p)
                paste(o, nb, W * 0.52 + (1 - e) * W * 0.9, H * (0.516 + 0.07 * k) + math.sin(lt * 2.2 + k) * H * 0.002,
                      min(1, p * 2.5))
        for k, (im, y) in enumerate([(l1, 0.706), (l2, 0.732)]):
            p = ease((lt - TB['lines'][k]) / 0.35)
            if p > 0:
                paste(o, im, W / 2, H * y + (1 - p) * H * 0.02, p)
        p = ease((lt - TB['address']) / 0.35)
        if p > 0:
            paste(o, pin, W / 2 - addr.width / 2 + pin.width * 0.2, H * 0.773, p)
            paste(o, addr, W / 2 + pin.width * 0.5, H * 0.773 + (1 - p) * H * 0.015, p)
        fl = max(0.0, 1 - lt / 0.18) * 0.85
        if fl > 0.01:
            o = Image.blend(o, flash_col, fl)
        fo = ease((lt - (D - 0.35)) / 0.35)
        if fo > 0:
            o = Image.blend(o, black, fo)
        return o

    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                            '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-crf', '16', '-preset', 'medium',
                            '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    n = 0
    for scene, fn in ((A, scene_a), (B, scene_b)):
        D = float(scene['dur'])
        last = None
        gen = bg_frames(rel(scene['bg']), W, H)
        for k in range(round(D * fps)):
            img = next(gen, None)
            img = last if img is None else img
            last = img
            enc.stdin.write(np.asarray(fn(img, k / fps, D).convert('RGB')).tobytes())
            n += 1
    enc.stdin.close()
    enc.wait()
    print(f'✅ {out} · {n / fps:.2f} ث')


if __name__ == '__main__':
    main()
