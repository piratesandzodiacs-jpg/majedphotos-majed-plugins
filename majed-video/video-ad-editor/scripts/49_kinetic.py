#!/usr/bin/env python3
"""ستايل «ريفيو الكراج» فوق مونتاج: كلام قصة يطلع كلمة كلمة + أسماء السيارات + شعارات + دخول مغبّش لكل لقطة.

  python3 49_kinetic.py <montage.mp4> <spec.json> <out.mp4>

spec.json:
{ "cuts":[2.23,3.67,…],            ← القطعات (كل لقطة تدخل مغبّشة 0.1 ث وتتقدّم ببطء)
  "flash":[2.23,11.37],             ← ومضة بيضا عند هالقطعات
  "push":0.06,                      ← تقدّم الكاميرا بكل لقطة (6%)
  "captions":[{"t0":0.05,"t1":2.2,"x":0.06,"y":0.085,"lines":[["It","came","in"],["like","*this"]]}, …],
  "labels":[{"t0":11.4,"t1":13.7,"x":0.5,"y":0.30,"brand":"Porsche","model":"Cayenne S","sub":"958 generation"}, …],
  "badges":[{"t0":11.5,"t1":13.7,"img":"brand/cars/porsche.png","x":0.5,"y":0.17,"size":0.34}] }
كلمة بـ* = ذهبي كبير · بـ! = أحمر كبير. الكلمة تطلع أول بخط serif أبيض ثم تقلب للخط العريض بارتداد (مثل الريفيو).
"""
import json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INTER = os.path.join(SKILL, 'motion/fonts/Inter-VF.ttf')
SERIF = next((p for p in ['/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf',
                          '/Library/Fonts/Georgia Bold.ttf', '/System/Library/Fonts/Supplemental/Georgia Bold.ttf',
                          'C:/Windows/Fonts/georgiab.ttf'] if os.path.exists(p)), None)
GOLD, WHITE, RED = (242, 195, 49), (255, 255, 255), (214, 48, 48)


def inter(size, w='Black'):
    f = ImageFont.truetype(INTER, int(size))
    f.set_variation_by_name(w)
    return f


def serif(size):
    return ImageFont.truetype(SERIF, int(size)) if SERIF else inter(size, 'Regular')


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def back(x):
    x = min(max(x, 0.0), 1.0)
    return 1 + 2.6 * (x - 1) ** 3 + 1.6 * (x - 1) ** 2


def word_img(txt, f, col, shadow=0.55):
    l, t, r, b = f.getbbox(txt)
    pad = int(f.size * 0.3)
    im = Image.new('RGBA', (r - l + pad * 2, b - t + pad * 2), (0, 0, 0, 0))
    if shadow:
        ImageDraw.Draw(im).text((pad - l, pad - t + f.size * 0.05), txt, font=f, fill=(0, 0, 0, int(255 * shadow)))
        im = im.filter(ImageFilter.GaussianBlur(f.size * 0.06))
    ImageDraw.Draw(im).text((pad - l, pad - t), txt, font=f, fill=(*col, 255))
    return im, pad, (r - l), (b - t)


def paste_at(base, im, x, y, a=1.0, sc=1.0, blur=0.0, anchor=(0, 0)):
    if a <= 0.01:
        return
    if abs(sc - 1) > 0.01:
        im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.BILINEAR)
    if blur > 0.4:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    if a < 1:
        im = im.copy()
        im.putalpha(im.getchannel('A').point(lambda v: int(v * a)))
    base.alpha_composite(im, (int(x - anchor[0] * im.width), int(y - anchor[1] * im.height)))


class Caption:
    """كلام القصة: كلمة كلمة، الكلمة المهمة كبيرة ذهبية/حمرا، أسطر فوق بعض."""

    def __init__(self, c, W, H):
        self.t0, self.t1 = c['t0'], c['t1']
        base = W * c.get('size', 0.062)
        self.words, y, k = [], H * c['y'], 0
        for line in c['lines']:
            x, items, lh = W * c['x'], [], 0
            for w in line:
                key = w[0] in '*!'
                col = GOLD if w.startswith('*') else RED if w.startswith('!') else WHITE
                txt = w.lstrip('*!')
                sz = base * (c.get('big', 1.75) if key else 1.0)
                fin, pad, tw, th = word_img(txt, inter(sz), col)
                ser = word_img(txt, serif(sz * 0.92), WHITE)[0]
                items.append({'fin': fin, 'ser': ser, 'pad': pad, 'x': x, 'tw': tw, 'th': th, 'k': k, 'sz': sz})
                x += tw + base * 0.22
                lh = max(lh, th)
                k += 1
            for it in items:
                it['y'] = y + lh - it['th']
                self.words.append(it)
            y += lh + base * 0.18
        self.stagger = c.get('stagger', 0.16)

    def draw(self, o, t):
        if not (self.t0 <= t < self.t1):
            return
        out_k = 1 - ease((t - (self.t1 - 0.2)) / 0.2)
        for w in self.words:
            p = (t - self.t0 - w['k'] * self.stagger) / 0.3
            if p <= 0:
                continue
            a = min(1.0, p * 4) * out_k
            cx, cy = w['x'] + w['tw'] / 2, w['y'] + w['th'] / 2
            if p < 0.33:                      # أول: serif أبيض يطلع من غباش
                q = p / 0.33
                paste_at(o, w['ser'], cx, cy, a, 1.25 - 0.15 * q, (1 - q) * w['sz'] * 0.08, (0.5, 0.5))
            else:                             # يقلب للخط العريض بارتداد
                q = (p - 0.33) / 0.67
                paste_at(o, w['fin'], cx, cy, a, 1.12 - 0.12 * back(q), (1 - out_k) * w['sz'] * 0.1, (0.5, 0.5))


class Label:
    """اسم السيارة: الماركة صغيرة ذهبية ← الموديل كبير (serif ← عريض) ← سطر صغير كلمة كلمة."""

    def __init__(self, c, W, H):
        self.t0, self.t1 = c['t0'], c['t1']
        self.cx, self.y = W * c['x'], H * c['y']
        ms = W * c.get('size', 0.105)
        self.model = word_img(c['model'], inter(ms), WHITE)
        self.model_s = word_img(c['model'], serif(ms * 0.9), WHITE)
        self.brand = word_img(c['brand'], inter(ms * 0.34, 'ExtraBold'), GOLD)
        self.sub = [word_img(w, inter(ms * 0.27, 'Bold'), WHITE) for w in c.get('sub', '').split()]
        self.ms = ms

    def draw(self, o, t):
        if not (self.t0 <= t < self.t1):
            return
        lt = t - self.t0
        out_k = 1 - ease((t - (self.t1 - 0.2)) / 0.2)
        fin, pad, tw, th = self.model
        x0 = self.cx - tw / 2
        p = ease(lt / 0.2)
        bim, bpad, bw, bh = self.brand
        paste_at(o, bim, x0 + tw - bw - bpad, self.y - bh - bpad - self.ms * 0.1 - (1 - p) * 10, p * out_k)
        p = (lt - 0.12) / 0.35
        if p > 0:
            if p < 0.35:
                q = p / 0.35
                paste_at(o, self.model_s[0], self.cx, self.y + th / 2, min(1, q * 3) * out_k, 1.3 - 0.2 * q,
                         (1 - q) * self.ms * 0.06, (0.5, 0.5))
            else:
                q = (p - 0.35) / 0.65
                paste_at(o, fin, self.cx, self.y + th / 2, out_k, 1.1 - 0.1 * back(q), 0, (0.5, 0.5))
        x = x0
        for k, (im, sp, sw, _) in enumerate(self.sub):
            p = ease((lt - 0.55 - k * 0.12) / 0.2)
            if p > 0:
                paste_at(o, im, x - sp, self.y + th + self.ms * 0.12 - sp + (1 - p) * 8, p * out_k)
            x += sw + self.ms * 0.08


class Badge:
    def __init__(self, c, W, H):
        self.t0, self.t1 = c['t0'], c['t1']
        path = c['img'] if os.path.isabs(c['img']) else os.path.join(SKILL, c['img'])
        im = Image.open(path).convert('RGBA')
        im = im.crop(im.getbbox())
        s = W * c.get('size', 0.34) / max(im.width, im.height * 0.8)
        im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
        sh = Image.new('RGBA', (im.width + 60, im.height + 60), (0, 0, 0, 0))
        a = Image.new('L', sh.size, 0)
        a.paste(im.getchannel('A'), (30, 40))
        sh.putalpha(a.point(lambda v: int(v * 0.5)).filter(ImageFilter.GaussianBlur(10)))
        sh.alpha_composite(im, (30, 30))
        self.im, self.x, self.y = sh, W * c['x'], H * c['y']

    def draw(self, o, t):
        if not (self.t0 <= t < self.t1):
            return
        lt = t - self.t0
        out_k = 1 - ease((t - (self.t1 - 0.2)) / 0.2)
        paste_at(o, self.im, self.x, self.y, min(1, lt / 0.12) * out_k, max(0.05, 0.3 + 0.7 * back(lt / 0.4)),
                 max(0.0, 0.15 - lt) * 60, (0.5, 0.5))


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    src, spec, dst = sys.argv[1:4]
    S = json.load(open(spec))
    pr = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                    'stream=width,height,r_frame_rate', '-of', 'json', src],
                                   capture_output=True, text=True).stdout)['streams'][0]
    W, H = pr['width'], pr['height']
    n_, d_ = pr['r_frame_rate'].split('/')
    fps = float(n_) / float(d_)
    cuts = sorted(S.get('cuts', []))
    bounds = [0.0] + cuts
    flash, push = S.get('flash', []), float(S.get('push', 0.06))
    items = ([Caption(c, W, H) for c in S.get('captions', [])] + [Badge(c, W, H) for c in S.get('badges', [])] +
             [Label(c, W, H) for c in S.get('labels', [])])
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    shade = (1 - 0.45 * np.clip((yy - 0.62) / 0.38, 0, 1) ** 1.4 - 0.25 * np.clip((0.18 - yy) / 0.18, 0, 1)).astype(np.float32)
    white = Image.new('RGB', (W, H), (250, 246, 240))

    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                            '-r', f'{fps}', '-i', '-', '-c:v', 'libx264', '-crf', '16', '-preset', 'medium',
                            '-pix_fmt', 'yuv420p', dst], stdin=subprocess.PIPE)
    n = 0
    while True:
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3:
            break
        t = n / fps
        i = max(j for j in range(len(bounds)) if bounds[j] <= t + 1e-6)
        s0 = bounds[i]
        L = (bounds[i + 1] - s0) if i + 1 < len(bounds) else 2.5
        lt = t - s0
        img = Image.fromarray(np.frombuffer(b, np.uint8).reshape(H, W, 3))
        z = 1 + push * min(1.0, lt / max(0.3, L))          # تقدّم بطيء بكل لقطة
        if z > 1.001:
            cx, cy = W / 2, H / 2
            img = img.transform((W, H), Image.AFFINE, (1 / z, 0, cx - cx / z, 0, 1 / z, cy - cy / z), resample=Image.BILINEAR)
        img = Image.fromarray(np.clip(np.asarray(img, np.float32) * shade, 0, 255).astype(np.uint8))
        if i > 0 and lt < 0.12:                             # دخول مغبّش
            k = 1 - lt / 0.12
            img = Image.blend(img, img.resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(6 * k)).resize((W, H)), min(1, k * 1.2))
        fl = max([max(0.0, 1 - abs(t - c) / 0.1) for c in flash] + [0.0])
        if fl > 0.01:
            img = Image.blend(img, white, fl * 0.85)
        o = img.convert('RGBA')
        for it in items:
            it.draw(o, t)
        enc.stdin.write(np.asarray(o.convert('RGB')).tobytes())
        n += 1
    p.wait()
    enc.stdin.close()
    enc.wait()
    print(f'✅ {dst} · {n / fps:.2f} ث')


if __name__ == '__main__':
    main()
