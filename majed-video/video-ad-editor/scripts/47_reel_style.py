#!/usr/bin/env python3
"""ستايل من ريل — يقرا أسلوب ريل عجبك (لون، إيقاع، انتقالات، ختام) ويحفظه بالبنك ويطبّقه على فيديوك.

  python3 47_reel_style.py breakdown <reel.mp4> <work> [--per-sec 10]  ⛔ أول خطوة: شريط لكل ثانية + timeline.md
  python3 47_reel_style.py analyze <reel.mp4> <work>             → <work>/reel-style/{sheet.jpg,draft.json}
  python3 47_reel_style.py save <draft.json> <id>                → reel-styles/<id>.json (بنك الستايلات)
  python3 47_reel_style.py list
  python3 47_reel_style.py assemble <plan.json> <montage.mp4>     (لقطات + انتقالات عدسة/خطوط/سحبة ← --plan للـapply)
  python3 47_reel_style.py apply <id|a+b|file.json> <in.mp4> <out.mp4>
        [--strength 0.8] [--cuts auto|none|2.9,5.2] [--handle @x] [--wa 98880043] [--no-end] [--no-mark]
        [--badge logo.png@<وقت القطعة>[@540,330,420]] …         (شعار ماركة بطلعة التوهّج، يتكرر)
        [--smoke 0,8.3] [--end-at 16.3]                         (دخان يمسح الكادر · بداية الختام)
        [--natural]                                             (ألوان الفيديو الأصلية — الحركة والنقلات بس)
        [--title "PAINT|*& BODYWORK@t0@t1[@y][@size]"] …        (عنوان إنجليزي كبير متحرك · * = سطر ذهبي)
  python3 47_reel_style.py preview <id> <in.mp4> <out.jpg> [--at 1,4,8] [نفس خيارات apply]

يأخذ الأسلوب بس: لا يقص من الريل الأصلي ولا يستخدم شعاراته ولا موسيقاه.
"""
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANK = os.path.join(SKILL, 'reel-styles')
FONT_AR = os.path.join(SKILL, 'motion/fonts/Tajawal-Bold.ttf')
RAQM = features.check('raqm')

FWD = np.array([[0.299, 0.587, 0.114], [-0.168736, -0.331264, 0.5], [0.5, -0.418688, -0.081312]], np.float32)
INV = np.linalg.inv(FWD).astype(np.float32)


# ---------- أدوات ----------
def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, **kw)


def probe(path):
    j = json.loads(sh(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                       'stream=width,height,r_frame_rate:format=duration', '-of', 'json', path]).stdout)
    s = j['streams'][0]
    n, d = s['r_frame_rate'].split('/')
    return int(s['width']), int(s['height']), float(n) / float(d), float(j['format']['duration'])


def has_audio(path):
    return bool(sh(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index',
                    '-of', 'csv=p=0', path]).stdout.strip())


def frames(path, w, h, fps=None):
    vf = f'fps={fps},scale={w}:{h}' if fps else f'scale={w}:{h}'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         stdout=subprocess.PIPE)
    n = w * h * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    p.wait()


def scene_cuts(path, thr=0.25):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-an', '-vf',
                        f"select='gt(scene,{thr})',metadata=print:file=-", '-f', 'null', '-'],
                       capture_output=True, text=True)
    out = [float(l.split('pts_time:')[1].split()[0]) for l in r.stdout.splitlines() if 'pts_time:' in l]
    merged = []
    for t in out:  # قطعتين أقرب من 0.2 ث = انتقال وحد
        if not merged or t - merged[-1] > 0.2:
            merged.append(round(t, 3))
    return merged


def hexc(c):
    return '#%02X%02X%02X' % tuple(int(max(0, min(255, v))) for v in c)


def ycc_stats(imgs):
    px = np.concatenate([i.reshape(-1, 3) for i in imgs]).astype(np.float32) / 255
    y = px @ FWD.T
    return y.mean(0).tolist(), y.std(0).tolist()


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


# ---------- analyze ----------
def analyze(reel, work):
    out = os.path.join(work, 'reel-style')
    os.makedirs(out, exist_ok=True)
    W, H, fps, dur = probe(reel)
    cuts = scene_cuts(reel)
    # الختام: آخر لقطة لو طويلة (≥2.5 ث) وأغمق من الباقي = كرت ختام
    small = list(frames(reel, 90, 160, fps=4))
    ts = [i / 4 for i in range(len(small))]
    luma = [float((f.astype(np.float32) @ FWD[0]).mean()) for f in small]
    end_at = None
    if cuts and dur - cuts[-1] >= 2.5:
        tail = [l for t, l in zip(ts, luma) if t >= cuts[-1]]
        body = [l for t, l in zip(ts, luma) if t < cuts[-1]]
        if tail and body and np.median(tail) < 0.8 * np.median(body):
            end_at = cuts[-1]
    body_end = end_at or dur
    body_imgs = [f for t, f in zip(ts, small) if t < body_end]
    mu, sd = ycc_stats(body_imgs)

    # لوحة الألوان (k-means بسيط)
    px = np.concatenate([f.reshape(-1, 3) for f in body_imgs]).astype(np.float32)
    rng = np.random.default_rng(0)
    C = px[rng.choice(len(px), 6, replace=False)]
    for _ in range(20):
        lab = ((px[:, None] - C[None]) ** 2).sum(-1).argmin(1)
        C = np.array([px[lab == k].mean(0) if (lab == k).any() else C[k] for k in range(6)])
    cnt = np.bincount(lab, minlength=6)
    palette = [{'hex': hexc(C[k]), 'share': round(float(cnt[k] / len(px)), 2)} for k in np.argsort(-cnt)]

    # الإيقاع
    body_cuts = [c for c in cuts if c < body_end]
    edges = [0.0] + body_cuts + [body_end]
    shots = [round(b - a, 2) for a, b in zip(edges, edges[1:]) if b - a > 0.05]
    best = (0, None)
    if len(body_cuts) >= 4:
        for bpm in range(60, 181):
            beat = 60 / bpm
            ph = body_cuts[0] % beat
            hit = sum(1 for c in body_cuts if min((c - ph) % beat, beat - (c - ph) % beat) < 0.07)
            if hit > best[0] or (hit == best[0] and best[1] and abs(bpm - 100) < abs(best[1] - 100)):
                best = (hit, bpm)
    bpm = best[1] if best[0] >= 0.7 * max(1, len(body_cuts)) else None

    # الانتقالات: حدّة الصورة حول كل قطعة (تغبيش = انتقال بلور) وإضاءة مفاجئة (فلاش)
    sharp, bright = [], []
    for f in frames(reel, 180, 320, fps=10):
        g = f.astype(np.float32).mean(2)
        sharp.append(float(np.abs(np.diff(g, axis=0)).mean() + np.abs(np.diff(g, axis=1)).mean()))
        bright.append(float(g.mean()))
    med_s, med_b = float(np.median(sharp)), float(np.median(bright))
    blur_n = flash_n = 0
    for c in body_cuts:
        win = range(max(0, int(c * 10) - 3), min(len(sharp), int(c * 10) + 4))
        if any(sharp[i] < 0.6 * med_s for i in win):
            blur_n += 1
        if any(bright[i] > 1.25 * med_b for i in win):
            flash_n += 1
    trans = 'blur' if blur_n >= len(body_cuts) / 3 else 'flash' if flash_n >= len(body_cuts) / 3 else 'cut'

    # ورقة 15 فريم
    sheet = os.path.join(out, 'sheet.jpg')
    sh(['ffmpeg', '-v', 'error', '-y', '-i', reel, '-vf', f'fps=15/{dur:.3f},scale=360:-1,tile=5x3',
        '-frames:v', '1', sheet])
    sheet_times = [round((i + 0.5) * dur / 15, 1) for i in range(15)]
    avg = round(float(np.mean(shots)), 2) if shots else None

    draft = {
        'id': '', 'title': '', 'desc': '',
        'measured': {'size': [W, H], 'fps': round(fps, 2), 'dur': round(dur, 2), 'cuts': cuts,
                     'shots': shots, 'avg_shot': avg, 'bpm_guess': bpm, 'end_at': end_at,
                     'blur_cuts': blur_n, 'flash_cuts': flash_n, 'sheet': sheet, 'sheet_times': sheet_times},
        'grade': {'ycc_mean': [round(v, 4) for v in mu], 'ycc_std': [round(v, 4) for v in sd], 'strength': 0.8},
        'palette': palette,
        'post': {'vignette': 0.2, 'grain': 0.015},
        'pace': {'avg_shot': avg or 1.5, 'bpm': bpm,
                 'montage_flags': f'--shot {avg or 1.5}' + (f' --bpm {bpm}' if bpm else '')},
        'transition': {'kind': trans, 'len': 0.3, 'radius': 28},
        'watermark': {'on': True, 'pos': [0.90, 0.24], 'icon': 'instagram', 'size': 0.045},
        'badge': {'kind': 'glow-pop', 'in': 0.35, 'out': 0.25, 'halo': 0.55},
        'end': {'kind': 'dim-icon', 'len': round(dur - end_at, 1) if end_at else 0, 'dim': 0.55, 'y': 0.82},
        'signatures': ['← اقرأ sheet.jpg واكتب هني اللي يميّز الريل بكلمات'],
    }
    path = os.path.join(out, 'draft.json')
    json.dump(draft, open(path, 'w'), ensure_ascii=False, indent=2)
    print(f'📐 {W}×{H} · {dur:.1f} ث · {len(cuts)} قطعة · متوسط اللقطة {avg} ث'
          + (f' · إيقاع ≈ {bpm} BPM' if bpm else ''))
    print('🎨 ' + ' '.join(f'{p["hex"]}({p["share"]:.0%})' for p in palette))
    print(f'🔀 الانتقال: {trans} (بلور عند {blur_n} · فلاش عند {flash_n} من {len(body_cuts)})'
          + (f' · ختام من {end_at} ث' if end_at else ''))
    print(f'🖼  {sheet}\n📝 {path}  ← كمّل id/title/desc/signatures بعد ما تقرا الورقة، ثم save')


# ---------- breakdown: تفريغ الريل ثانية بثانية ----------
def breakdown(reel, work, per_sec=10):
    """كل ثانية بالريل: شريط فريمات بوقتها + قياس (قطعات، حركة الكاميرا، غباش، ومضة) + جدول يتعبّى بالوصف."""
    import cv2
    out = os.path.join(work, 'breakdown')
    os.makedirs(out, exist_ok=True)
    W, H, fps, dur = probe(reel)
    cuts = scene_cuts(reel, 0.22)
    aw = 270
    ah = int(aw * H / W) // 2 * 2
    fr = list(frames(reel, aw, ah))                       # كل فريم (للقياس)
    n = len(fr)
    ts = [i / fps for i in range(n)]
    gray = [cv2.cvtColor(f, cv2.COLOR_RGB2GRAY) for f in fr]
    sharp = [float(cv2.Laplacian(g, cv2.CV_32F).var()) for g in gray]
    bright = [float(g.mean()) for g in gray]
    ms, mb = float(np.median(sharp)), float(np.median(bright))
    mot = [(0.0, 0.0, 0.0, 0.0)]                          # (zoom لوغ, دوران°, tx%, ty%) بين كل فريمين
    for i in range(1, n):
        if any(abs(ts[i] - c) < 1.5 / fps for c in cuts):
            mot.append((0.0, 0.0, 0.0, 0.0)); continue
        p = cv2.goodFeaturesToTrack(gray[i - 1], 200, 0.01, 6)
        if p is None or len(p) < 8:
            mot.append((0.0, 0.0, 0.0, 0.0)); continue
        q, st_, _ = cv2.calcOpticalFlowPyrLK(gray[i - 1], gray[i], p, None)
        ok = st_.ravel() == 1
        M_, inl = cv2.estimateAffinePartial2D(p[ok], q[ok], ransacReprojThreshold=2.0) if ok.sum() >= 8 else (None, None)
        if M_ is None or inl is None or inl.sum() < 0.35 * ok.sum():
            mot.append((0.0, 0.0, 0.0, 0.0)); continue
        s = math.hypot(M_[0, 0], M_[1, 0])
        rot = math.degrees(math.atan2(M_[1, 0], M_[0, 0]))
        if abs(math.log(max(s, 1e-3))) > 0.06 or abs(rot) > 3 or abs(M_[0, 2]) > aw * 0.15:   # قراءة غير منطقية (انتقال/غباش)
            mot.append((0.0, 0.0, 0.0, 0.0)); continue
        mot.append((math.log(s), rot, M_[0, 2] / aw * 100, M_[1, 2] / ah * 100))
    # انتقال تدريجي (دخان، مزج، تلاشي): الفريم ما يشبه اللي قبله بـ0.2 ث — وما هو قطع حاد
    tiny = [cv2.resize(g, (27, 48)).astype(np.float32).ravel() for g in gray]
    lag = max(2, int(round(fps * 0.2)))
    soft = []
    for i in range(lag, n):
        a_, b_ = tiny[i] - tiny[i].mean(), tiny[i - lag] - tiny[i - lag].mean()
        cor = float(a_ @ b_ / (np.linalg.norm(a_) * np.linalg.norm(b_) + 1e-6))
        if cor < 0.72 and not any(ts[i - lag] - 0.05 <= c <= ts[i] + 0.05 for c in cuts):
            soft.append(ts[i])
    roll_b = [float(np.median(bright[max(0, i - int(fps)):i + int(fps)])) for i in range(n)]
    rows = []
    nsec = int(math.ceil(dur - 1e-3))
    for s in range(nsec):
        idx = [i for i in range(n) if s <= ts[i] < s + 1]
        if not idx:
            continue
        z = sum(mot[i][0] for i in idx) * 100
        rot = sum(mot[i][1] for i in idx)
        tx = sum(mot[i][2] for i in idx)
        ty = sum(mot[i][3] for i in idx)
        cam = []
        if z > 3: cam.append(f'زوم داخل {z:.0f}%')
        if z < -3: cam.append(f'زوم خارج {-z:.0f}%')
        if abs(tx) > 8: cam.append(f'بان {"يمين" if tx < 0 else "يسار"} {abs(tx):.0f}%')
        if abs(ty) > 8: cam.append(f'تلت {"فوق" if ty > 0 else "تحت"} {abs(ty):.0f}%')
        if abs(rot) > 2: cam.append(f'ميلان {rot:+.0f}°')
        fx = []
        bl = [ts[i] for i in idx if sharp[i] < 0.45 * ms]
        if bl: fx.append(f'غباش {bl[0]:.2f}–{bl[-1]:.2f}')
        fl = [ts[i] for i in idx if bright[i] > 1.25 * roll_b[i] and bright[i] - roll_b[i] > 18]
        if fl: fx.append(f'ومضة {fl[0]:.2f}')
        dk = [ts[i] for i in idx if bright[i] < 0.7 * roll_b[i]]
        if dk: fx.append(f'تعتيم {dk[0]:.2f}')
        if bright[idx[0]] < 0.6 * mb and bright[idx[-1]] < 0.6 * mb: fx.append('كادر معتم (ختام؟)')
        sf = [x for x in soft if s <= x < s + 1]
        if sf: fx.append(f'انتقال تدريجي {sf[0]:.2f}–{sf[-1]:.2f}')
        cs = [c for c in cuts if s <= c < s + 1]
        # الشريط: per_sec فريم بوقتها
        pick = [idx[min(len(idx) - 1, int(k * len(idx) / per_sec))] for k in range(per_sec)]
        tiles = []
        for i in pick:
            im = Image.fromarray(fr[i]).copy()
            d = ImageDraw.Draw(im)
            d.rectangle([0, 0, 58, 20], fill=(0, 0, 0))
            d.text((4, 3), f'{ts[i]:.2f}', fill=(255, 220, 0))
            if any(abs(ts[i] - c) < 0.5 / fps + 1e-3 for c in cs):
                d.rectangle([0, 0, aw - 1, ah - 1], outline=(255, 40, 40), width=4)   # فريم القطعة
            tiles.append(im)
        strip = Image.new('RGB', (aw * len(tiles), ah))
        for k, im in enumerate(tiles):
            strip.paste(im, (k * aw, 0))
        sp = os.path.join(out, f'sec_{s:02d}.jpg')
        strip.save(sp, quality=82)
        rows.append({'sec': s, 'cuts': [round(c, 2) for c in cs], 'camera': cam or ['ثابتة'], 'fx': fx, 'strip': sp, 'what': ''})
    json.dump({'reel': reel, 'dur': round(dur, 2), 'fps': round(fps, 2), 'cuts': cuts, 'seconds': rows},
              open(os.path.join(out, 'timeline.json'), 'w'), ensure_ascii=False, indent=1)
    md = [f'# تفريغ الريل ثانية بثانية — {os.path.basename(reel)} · {dur:.1f} ث · {len(cuts)} قطعة', '',
          '| ث | قطعات | الكاميرا | مؤثرات | شنو يصير (اكتبه بعد ما تشوف الشريط) |', '|---|---|---|---|---|']
    for r in rows:
        md.append(f"| {r['sec']}–{r['sec'] + 1} | {', '.join(map(str, r['cuts'])) or '—'} | {' · '.join(r['camera'])} | {' · '.join(r['fx']) or '—'} | |")
    open(os.path.join(out, 'timeline.md'), 'w').write('\n'.join(md) + '\n')
    print(f'✅ {len(rows)} ثانية · {len(cuts)} قطعة ← {out}/sec_XX.jpg + timeline.md')
    print('   ⛔ افتح كل شريط (sec_00 … ) واكتب «شنو يصير» لكل ثانية قبل ما تخطط — القطعة = إطار أحمر')


# ---------- البنك ----------
def save(draft_path, sid):
    d = json.load(open(draft_path))
    d['id'] = sid
    d['title'] = d.get('title') or sid
    os.makedirs(BANK, exist_ok=True)
    keep = {k: v for k, v in d.items() if k != 'measured'}
    keep['measured'] = {k: d['measured'][k] for k in ('dur', 'avg_shot', 'bpm_guess', 'cuts') if k in d.get('measured', {})}
    p = os.path.join(BANK, sid + '.json')
    json.dump(keep, open(p, 'w'), ensure_ascii=False, indent=2)
    print(f'✅ انحفظ «{keep["title"]}» ← {p}')


def list_bank():
    if not os.path.isdir(BANK):
        return print('البنك فاضي.')
    for f in sorted(os.listdir(BANK)):
        if f.endswith('.json'):
            d = json.load(open(os.path.join(BANK, f)))
            print(f'{d["id"]:<18} {d.get("title", "")} — {d.get("desc", "")}')


def load_style(spec):
    if spec.endswith('.json') and os.path.exists(spec):
        return json.load(open(spec))
    ss = []
    for p in spec.split('+'):
        f = os.path.join(BANK, p + '.json')
        if not os.path.exists(f):
            sys.exit(f'⛔ ما لقيت ستايل «{p}» بالبنك. شوف: python3 47_reel_style.py list')
        ss.append(json.load(open(f)))
    if len(ss) == 1:
        return ss[0]
    a, b = ss[0], ss[1]   # دمج: اللون والملمس من A، والحركة والإيقاع والختام من B
    m = json.loads(json.dumps(b))
    m['grade'], m['post'], m['palette'] = a['grade'], a['post'], a.get('palette', [])
    m['id'] = spec
    m['title'] = f'{a.get("title", a["id"])} + {b.get("title", b["id"])}'
    return m


# ---------- الرسم ----------
def font(size):
    return ImageFont.truetype(FONT_AR, size, layout_engine=ImageFont.Layout.RAQM if RAQM else ImageFont.Layout.BASIC)


def ig_glyph(s, gradient=False):
    """أيقونة انستقرام بسيطة (مربع مدوّر + دائرة + نقطة) — تنرسم بالكود."""
    m = Image.new('L', (s, s), 0)
    d = ImageDraw.Draw(m)
    w = max(2, round(s * 0.09))
    d.rounded_rectangle([w / 2, w / 2, s - w / 2, s - w / 2], radius=s * 0.28, outline=255, width=w)
    r = s * 0.22
    d.ellipse([s / 2 - r, s / 2 - r, s / 2 + r, s / 2 + r], outline=255, width=w)
    pr = s * 0.065
    d.ellipse([s * 0.74 - pr, s * 0.26 - pr, s * 0.74 + pr, s * 0.26 + pr], fill=255)
    if gradient:
        yy, xx = np.mgrid[0:s, 0:s] / max(1, s - 1)
        k = np.clip((xx + (1 - yy)) / 2, 0, 1)
        stops = np.array([[254, 218, 117], [250, 126, 30], [214, 41, 118], [150, 47, 191], [79, 91, 213]], np.float32)
        idx = k * (len(stops) - 1)
        lo = np.floor(idx).astype(int).clip(0, len(stops) - 2)
        f = (idx - lo)[..., None]
        g = stops[lo] * (1 - f) + stops[lo + 1] * f
        img = Image.fromarray(g.astype(np.uint8)).convert('RGBA')
    else:
        img = Image.new('RGBA', (s, s), (255, 255, 255, 255))
    img.putalpha(m)
    return img


def text_img(txt, size, color=(255, 255, 255, 235)):
    f = font(size)
    l, t, r, b = f.getbbox(txt)
    pad = size // 2
    sz = (r - l + pad * 2, b - t + pad * 2)
    shadow = Image.new('RGBA', sz, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).text((pad - l, pad - t + max(1, size // 14)), txt, font=f, fill=(0, 0, 0, 120))
    im = shadow.filter(ImageFilter.GaussianBlur(max(1, size // 10)))
    ImageDraw.Draw(im).text((pad - l, pad - t), txt, font=f, fill=color)
    return im


def paste(base, ov, cx, cy, alpha=1.0):
    if alpha <= 0.01:
        return
    if alpha < 1:
        ov = ov.copy()
        ov.putalpha(ov.getchannel('A').point(lambda v: int(v * alpha)))
    base.alpha_composite(ov, (int(cx - ov.width / 2), int(cy - ov.height / 2)))


def badge_layers(logo_path, size):
    """شعار + هالة بيضاء ناعمة وراه + ظل خفيف — مثل شعارات الماركات بالريل."""
    lg = Image.open(logo_path).convert('RGBA')
    lg.thumbnail((size, size), Image.LANCZOS)
    pad = size // 2
    cs = (lg.width + pad * 2, lg.height + pad * 2)
    halo = Image.new('L', cs, 0)
    ImageDraw.Draw(halo).ellipse([pad * 0.6, pad * 0.6, cs[0] - pad * 0.6, cs[1] - pad * 0.6], fill=255)
    hal = Image.new('RGBA', cs, (255, 248, 238, 255))
    hal.putalpha(halo.filter(ImageFilter.GaussianBlur(pad * 0.55)))
    a = Image.new('L', cs, 0)
    a.paste(lg.getchannel('A'), (pad + 4, pad + 8))
    shd = Image.new('RGBA', cs, (40, 25, 10, 255))
    shd.putalpha(a.point(lambda v: int(v * 0.55)).filter(ImageFilter.GaussianBlur(6)))
    body = Image.new('RGBA', cs, (0, 0, 0, 0))
    body.alpha_composite(shd)
    body.alpha_composite(lg, (pad, pad))
    return hal, body


# ---------- apply ----------
def build_grade(st, sample, k):
    """نقل الألوان: متوسط وانتشار كل قناة (Y/Cb/Cr) من مقاطعك ← قيم الريل، بقوة k."""
    mu_in, sd_in = ycc_stats(sample)
    mu_ref, sd_ref = st['grade']['ycc_mean'], st['grade']['ycc_std']
    s = np.clip(np.array(sd_ref) / np.maximum(np.array(sd_in), 1e-3), 0.6, 1.7)
    shift = np.array(mu_ref) - s * np.array(mu_in)
    M = INV @ np.diag(1 + k * (s - 1)).astype(np.float32) @ FWD
    o = INV @ (k * shift).astype(np.float32)
    return M.astype(np.float32), o.astype(np.float32)


def hex2f(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def grad_lut(stops):
    """خريطة «إضاءة ← لون» من ألوان الريل: الأسود يصير أغمق لون بالريل، والأبيض أفتح لون فيه."""
    cols = sorted((hex2f(h) for h in stops), key=lambda c: float(c @ FWD[0]))
    ys = np.array([float(c @ FWD[0]) for c in cols])
    xs = (ys - ys[0]) / max(1e-3, ys[-1] - ys[0])
    v = np.linspace(0, 1, 256)
    return np.stack([np.interp(v, xs, [c[i] for c in cols]) for i in range(3)], 1).astype(np.float32)


def fbm(h, w, seed, octaves=5):
    """ضباب/دخان عشوائي ناعم (طبقات نويز)."""
    rng = np.random.default_rng(seed)
    out, amp, tot = np.zeros((h, w), np.float32), 1.0, 0.0
    for o in range(octaves):
        s = 3 * 2 ** o
        n = rng.random((s + 1, max(2, int(s * w / h) + 1)))
        out += np.asarray(Image.fromarray((n * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255 * amp
        tot += amp
        amp *= 0.55
    return out / tot


def zoom_frame(img, z, W, H, deg=0.0):
    """زوم (وميلان الأفق بالدرجات) حول نص الكادر."""
    if abs(z - 1) < 1e-3 and abs(deg) < 1e-3:
        return img
    cx, cy = W / 2, H / 2
    s, th = 1 / z, math.radians(deg)
    a, b, d, e = s * math.cos(th), s * math.sin(th), -s * math.sin(th), s * math.cos(th)
    return img.transform((W, H), Image.AFFINE, (a, b, cx - a * cx - b * cy, d, e, cy - d * cx - e * cy),
                         resample=Image.BILINEAR)


def read_frame_at(src, t, W, H):
    raw = sh(['ffmpeg', '-v', 'error', '-ss', f'{max(0, t):.3f}', '-i', src, '-frames:v', '1', '-f', 'rawvideo',
              '-pix_fmt', 'rgb24', '-']).stdout
    return np.frombuffer(raw, np.uint8).reshape(H, W, 3)


def make_ghost(src, x, W, H, fps):
    """«السيارة تطلع من السيارة»: سيارة اللقطة الجاية مقصوصة (rembg) بحافة مضيئة تنرسم، تكبر لين تملا الكادر."""
    import cv2
    from rembg import remove, new_session
    img = read_frame_at(src, x['t'] + 2 / fps, W, H)
    m = np.asarray(remove(Image.fromarray(img), session=new_session('u2net'), only_mask=True), np.uint8)
    m = (m > 128).astype(np.uint8)
    n, lab, stats, cen = cv2.connectedComponentsWithStats(m)
    if n > 1:   # أكبر قطعة (أو الأقرب لنقطة pick) = السيارة
        pick = x.get('pick')
        k = (min(range(1, n), key=lambda i: math.hypot(cen[i][0] - pick[0], cen[i][1] - pick[1])) if pick
             else max(range(1, n), key=lambda i: stats[i, cv2.CC_STAT_AREA]))
        m = (lab == k).astype(np.uint8)
    ys, xs = np.nonzero(m)
    c = (float(xs.mean()), float(ys.mean()))
    th = max(3, int(6 * W / 1080))
    edge = (cv2.dilate(m, np.ones((th, th), np.uint8)) - cv2.erode(m, np.ones((th, th), np.uint8))).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    ang = ((np.arctan2(yy - c[1], xx - c[0]) + math.pi) / (2 * math.pi)).astype(np.float32)   # 0 = يسار، يدور
    fill = img.astype(np.float32)
    fill = fill + (hex2f('#FFF1E2') * 255 - fill) * float(x.get('wash', 0.4))
    return {'t0': x['t'] - x.get('len', 0.5), 't1': x['t'], 'mask': m.astype(np.float32), 'edge': edge, 'ang': ang,
            'fill': fill, 'c': c, 'from': x.get('from', [W / 2, H / 2]), 's0': float(x.get('s0', 0.3))}


def draw_ghost(out, g, t, W, H):
    q = (t - g['t0']) / (g['t1'] - g['t0'])
    em = g['edge'] * (g['ang'] <= min(1.0, q * 1.4))
    glow = np.asarray(Image.fromarray((np.clip(em, 0, 1) * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(7 * W / 1080)), np.float32) / 255
    a_fill = g['mask'] * 0.88 * min(1.0, q * 3)
    a_line = np.clip(em + glow * 1.6, 0, 1)
    a = np.clip(a_fill + a_line, 0, 1)
    rgb = (g['fill'] * a_fill[..., None] + 255 * a_line[..., None]) / np.maximum(a, 1e-3)[..., None]
    lay = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), a * 255]).astype(np.uint8), 'RGBA')
    s = g['s0'] + (1 - g['s0']) * q * q
    e = ease(q)
    ax, ay = g['from'][0] + (g['c'][0] - g['from'][0]) * e, g['from'][1] + (g['c'][1] - g['from'][1]) * e
    lay = lay.transform((W, H), Image.AFFINE, (1 / s, 0, g['c'][0] - ax / s, 0, 1 / s, g['c'][1] - ay / s),
                        resample=Image.BILINEAR)
    out = out.convert('RGBA')
    out.alpha_composite(lay)
    return out.convert('RGB')


def track_lights(src, L, W, H, fps):
    """يتبع نقاط الإضاءة (المصابيح) فريم فريم بـOpenCV حتى يلصق التوهّج عليها والكاميرا تتحرك."""
    import cv2
    cap = cv2.VideoCapture(src)
    f0, f1 = round(L['t0'] * fps), round(L['t1'] * fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES, f0)
    ok, fr = cap.read()
    prev = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
    msk = np.zeros_like(prev)
    for x, y, r in L['pts']:
        cv2.circle(msk, (int(x), int(y)), int(r * 2.5), 255, -1)
    p = cv2.goodFeaturesToTrack(prev, 60, 0.01, 5, mask=msk)
    offs, cur = [(0.0, 0.0)], np.zeros(2)
    for _ in range(f0 + 1, f1 + 1):
        ok, fr = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        if p is not None and len(p) >= 4:
            q, st_, _ = cv2.calcOpticalFlowPyrLK(prev, g, p, None, winSize=(31, 31), maxLevel=3)
            good = st_.ravel() == 1
            if good.sum() >= 4:
                cur = cur + np.median((q[good] - p[good]).reshape(-1, 2), 0)
                p = q[good].reshape(-1, 1, 2)
        offs.append((float(cur[0]), float(cur[1])))
        prev = g
    cap.release()
    return dict(L, f0=f0, offs=offs)


def draw_lights(f, L, t, fps, beats, W, H):
    i = min(len(L['offs']) - 1, max(0, round(t * fps) - L['f0']))
    ox, oy = L['offs'][i]
    span = max(1e-3, L['t1'] - L['t0'])
    k = (t - L['t0']) / span
    col = hex2f(L.get('color', '#FFD24A'))
    if L.get('color2'):
        col = col + (hex2f(L['color2']) - col) * min(1.0, max(0.0, k))
    inn = min(ease((t - L['t0']) / 0.15), ease((L['t1'] - t) / 0.12))
    I = float(L.get('base', 0.5)) + float(L.get('flash', 1.0)) * sum(math.exp(-((t - b) / 0.07) ** 2) for b in beats)
    I *= inn
    if I < 0.02:
        return f
    # «strips»: كل وحدة خط متصل على شكل المصباح (نقاط [x,y,r] متتالية) — مو نقاط منفصلة
    for strip in L.get('strips') or [L['pts']]:
        P_ = np.array([[x + ox, y + oy] for x, y, _ in strip], np.float32)
        r = float(np.mean([s[2] for s in strip])) * W / 1080
        R = r * 6
        x0, x1 = max(0, int(P_[:, 0].min() - R)), min(W, int(P_[:, 0].max() + R))
        y0, y1 = max(0, int(P_[:, 1].min() - R * 0.7)), min(H, int(P_[:, 1].max() + R * 0.7))
        if x1 <= x0 or y1 <= y0:
            continue
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        d = np.full(xx.shape, 1e9, np.float32)
        segs = list(zip(P_[:-1], P_[1:])) if len(P_) > 1 else [(P_[0], P_[0])]
        for a_, b_ in segs:      # مسافة كل بكسل لأقرب نقطة على الخط
            v = b_ - a_
            L2 = float(v @ v) or 1e-6
            u = np.clip(((xx - a_[0]) * v[0] + (yy - a_[1]) * v[1]) / L2, 0, 1)
            d = np.minimum(d, np.hypot(xx - (a_[0] + u * v[0]), yy - (a_[1] + u * v[1])))
        cy_ = float(P_[:, 1].mean())
        d2 = (d / r) ** 2
        g = np.exp(-d2) * 1.0 + np.exp(-d2 / 7.0) * 0.4 + np.exp(-((yy - cy_) / (0.3 * r)) ** 2 - (d / (6 * r)) ** 2) * 0.35
        core = (np.exp(-d2 * 3.0) * 0.35)[..., None]
        add = col * (1 - core) + core      # لون المصباح وقلب فاتح خفيف
        f[y0:y1, x0:x1] = 1 - (1 - np.clip(f[y0:y1, x0:x1], 0, 1)) * (1 - np.clip(add * (g * I)[..., None], 0, 1))
    return f


FONT_EN = os.path.join(SKILL, 'motion/fonts/Anton-Regular.ttf')   # عناوين إنجليزي كبيرة (OFL)


def make_title(spec, W, H, beats):
    """--title "LINE 1|*LINE 2@t0@t1[@y][@size]" — سطر يبدأ بـ* يطلع ذهبي. حروف تنزل وحدة ورا الثانية."""
    p = spec.split('@')
    text, t0, t1 = p[0].replace('_', ' '), float(p[1]), float(p[2])     # _ = مسافة (أسهل بسطر الأوامر)
    y = float(p[3]) if len(p) > 3 and p[3] else H * 0.62
    size = int(float(p[4]) if len(p) > 4 and p[4] else 170 * W / 1080)
    f = ImageFont.truetype(FONT_EN, size)
    pad = size // 3
    letters, k = [], 0
    lines = text.split('|')
    lh = size * 1.12
    y0 = y - lh * (len(lines) - 1) / 2
    widths = []
    for li, line in enumerate(lines):
        gold = line.startswith('*')
        line = line.lstrip('*')
        col = (242, 195, 49, 255) if gold else (255, 255, 255, 255)
        x = W / 2 - f.getlength(line) / 2
        widths.append((x, f.getlength(line)))
        for ch in line:
            adv = f.getlength(ch)
            if ch.strip():
                im = Image.new('RGBA', (int(adv) + pad * 2, int(size * 1.35) + pad * 2), (0, 0, 0, 0))
                ImageDraw.Draw(im).text((pad, pad + size * 0.05), ch, font=f, fill=(0, 0, 0, 150))
                im = im.filter(ImageFilter.GaussianBlur(size * 0.045))
                ImageDraw.Draw(im).text((pad, pad), ch, font=f, fill=col)
                letters.append({'im': im, 'x': x - pad, 'y': y0 + li * lh - size * 0.62 - pad, 'k': k})
            k += 1
            x += adv
    bar_y = y0 + (len(lines) - 1) * lh + size * 0.62
    bx, bw = widths[-1]
    return {'t0': t0, 't1': t1, 'letters': letters, 'size': size, 'bar': (bx, bar_y, bw), 'n': k}


def draw_title(out, T, t):
    if not (T['t0'] <= t < T['t1']):
        return out
    st_in, st_out, s = 0.022, 0.012, T['size']
    for L in T['letters']:
        p = (t - T['t0'] - L['k'] * st_in) / 0.28
        if p <= 0:
            continue
        p = min(1.0, p)
        back = 1 + 2.2 * (p - 1) ** 3 + 1.2 * (p - 1) ** 2      # ease-out-back (ارتداد خفيف)
        dy = (1 - back) * s * 0.6
        a = min(1.0, p * 2.5)
        q = (t - (T['t1'] - 0.26) - L['k'] * st_out) / 0.18
        if q > 0:
            q = min(1.0, q)
            dy -= ease(q) * s * 0.55
            a *= 1 - q
        if a <= 0.01:
            continue
        im = L['im']
        sc = 1.25 - 0.25 * p
        if abs(sc - 1) > 0.01:
            im = im.resize((int(im.width * sc), int(im.height * sc)), Image.BILINEAR)
        if p < 0.6:
            im = im.filter(ImageFilter.GaussianBlur((0.6 - p) * s * 0.06))
        cx = L['x'] + L['im'].width / 2
        cy = L['y'] + L['im'].height / 2 + dy
        paste(out, im, cx, cy, a)
    bx, by, bw = T['bar']     # خط ذهبي ينمسح تحت آخر سطر
    kb = ease((t - T['t0'] - 0.18) / 0.3) * (1 - ease((t - (T['t1'] - 0.22)) / 0.15))
    if kb > 0.01:
        bar = Image.new('RGBA', (max(1, int(bw * kb)), max(3, int(s * 0.055))), (242, 195, 49, 255))
        out.alpha_composite(bar, (int(bx + bw / 2 - bar.width / 2), int(by)))
    return out


def roll_zoom(deg, W, H):
    """أقل زوم يخفي زوايا الكادر لما يميل بـdeg درجة."""
    th = math.radians(abs(deg))
    return max(math.cos(th) + H / W * math.sin(th), math.cos(th) + W / H * math.sin(th))


def run_apply(spec, src, dst, args, only_times=None):
    st = load_style(spec)
    W, H, fps, dur = probe(src)
    if args.get('natural'):     # ألوان الفيديو الطبيعية: بلا تلوين ولا ضباب ولا توهّج ولا فينيت — الحركة والنقلات بس
        st = json.loads(json.dumps(st))
        st['look'], st['post'] = {}, {'vignette': 0, 'grain': 0}
        if st.get('shot', {}).get('entry'):
            st['shot']['entry']['lift_color'] = '#FFFFFF'
        args['strength'] = 0
    k = float(args.get('strength', st['grade'].get('strength', 0.8)))
    sample = list(frames(src, 160, int(160 * H / W) // 2 * 2, fps=max(0.2, min(2, 40 / max(dur, 1)))))
    M, o = build_grade(st, sample[:40], k)

    plan = json.load(open(args['plan'])) if args.get('plan') else None   # من assemble: القطعات ونوع كل انتقال
    trans = plan['trans'] if plan else []
    cuts_arg = args.get('cuts', 'auto')
    if plan:
        cuts = [x['t'] for x in trans]
    else:
        cuts = [] if cuts_arg == 'none' else scene_cuts(src) if cuts_arg == 'auto' else [float(x) for x in cuts_arg.split(',')]
    bounds = [0.0] + sorted(cuts) + [dur]
    hyp = math.hypot(W / 2, H / 2)
    scan_mask = ((np.arange(H) % max(4, int(12 * W / 1080))) < max(2, int(5 * W / 1080))).astype(np.float32)[:, None, None]
    beats = plan.get('beats', []) if plan else []
    ghosts = [make_ghost(src, x, W, H, fps) for x in trans if x['type'] == 'ghost']
    titles = [make_title(s_, W, H, beats) for s_ in args.get('titles', [])]
    lights = [track_lights(src, L_, W, H, fps) for L_ in (plan.get('lights', []) if plan else [])]
    if ghosts or lights:
        print(f'   سيارة من سيارة: {len(ghosts)} · إضاءات متتبَّعة: {len(lights)}', flush=True)
    tr = st.get('transition', {})
    shot = st.get('shot')            # دخول اللقطة (غباش ← وضوح + زوم) — لو موجود يحل محل انتقال البلور القديم
    look = st.get('look', {})
    end = st.get('end', {})
    end_len = 0 if args.get('no_end') else float(end.get('len', 0) or 0)
    end_at = float(args['end_at']) if 'end_at' in args else (dur - end_len if end_len else None)
    tr_len, tr_rad = float(tr.get('len', 0.3)), float(tr.get('radius', 28)) * W / 1080
    sc_ = W / 1080

    # ---- طبقات ثابتة ----
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rr = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
    vig = (1 - float(st['post'].get('vignette', 0)) * np.clip((rr - 0.35) / 0.65, 0, 1) ** 1.6)[..., None].astype(np.float32)
    lut = grad_lut(look['map']) if look.get('map') else None
    mix = float(look.get('map_mix', 0.5))
    con = float(look.get('contrast', 1.0))
    hz = look.get('haze')
    haze = None
    if hz:
        g = np.clip(1 - (yy[:, :1] / (H * hz.get('height', 0.5))), 0, 1) ** 1.5
        haze = (g[..., None] * hex2f(hz.get('color', '#F3D2B0')) * float(hz.get('amount', 0.3))).astype(np.float32)
    lk = look.get('leak')
    leak = None
    if lk:
        px_, py_ = lk.get('pos', [0.85, 0.05])
        d = np.sqrt(((xx - px_ * W) / W) ** 2 + ((yy - py_ * H) / W) ** 2)
        leak = (np.exp(-(d / lk.get('radius', 0.55)) ** 2)[..., None] * hex2f(lk.get('color', '#FF9A3C'))).astype(np.float32)
    bl = look.get('bloom')
    del yy, xx, rr
    grain = float(st['post'].get('grain', 0))
    rng = np.random.default_rng(7)

    sm = st.get('smoke', {})
    smoke_at = [float(x) for x in args['smoke'].split(',')] if args.get('smoke') else []
    sh_, sw_ = H // 4, W // 4
    smoke_n = [fbm(sh_, sw_ * 2, 11), fbm(sh_, sw_ * 2, 23)] if smoke_at else None
    smoke_c = hex2f(sm.get('color', '#F6E7D6'))
    ygrad = np.linspace(1, 0.35, sh_, dtype=np.float32)[:, None]

    handle = args.get('handle', '@repair_painting_cars')
    wm = st.get('watermark', {})
    mark = None
    if wm.get('on') and not args.get('no_mark'):
        s = int(W * wm.get('size', 0.045))
        mark = (ig_glyph(s), text_img(handle.upper(), int(W * 0.02)), s)
    end_icon_w = ig_glyph(int(W * 0.085))
    end_icon_c = ig_glyph(int(W * 0.085), gradient=True)
    end_handle = text_img(handle.upper(), int(W * 0.03))
    wa = args.get('wa', '98880043')
    # العربي بس لو المحرّك يشبك الحروف (raqm)، وإلا سطر لاتيني — ولا حرف عربي مقطّع
    end_wa = text_img(f'واتساب ‎{wa}‎' if RAQM else f'WhatsApp {wa}', int(W * 0.034),
                      color=(242, 195, 49, 255)) if wa else None

    bd = st.get('badge', {})
    badges = []
    for b in args.get('badges', []):
        p = b.split('@')
        ts = float(p[1])
        x, y, sz = (p[2].split(',') + [None] * 3)[:3] if len(p) > 2 else (None, None, None)
        sz = int(sz or W * 0.4)
        t0 = ts + float(bd.get('delay', 0))
        nxt = [c for c in cuts if c > ts + 0.2]
        t1 = min(nxt[0] if nxt else dur, end_at or dur)
        hal, body = badge_layers(p[0], sz)
        badges.append((t0, t1, int(x or W / 2), int(y or H * 0.17), hal, body))

    def shot_of(t):
        i = max(j for j in range(len(bounds) - 1) if bounds[j] <= t + 1e-6)
        return bounds[i], bounds[i + 1] - bounds[i]

    def render(img, t):
        s0, L = shot_of(t)
        lt = t - s0
        pil = Image.fromarray(img)
        whip = None     # (قوة 0..1, اتجاه) لو احنا حول انتقال «سحبة»
        for x in trans:
            if x['type'] == 'whip' and abs(t - x['t']) < x.get('blur_len', 0.3) / 2:
                whip = (1 - abs(t - x['t']) / (x.get('blur_len', 0.3) / 2), x.get('dir', 20), x.get('spin', 1))
        if shot:
            e = shot.get('entry', {})
            el = float(e.get('len', 0.45))
            first = s0 < 1e-6       # أول لقطة: الفيديو يبدأ على طول — بلا غسلة ولا غباش ولا زوم دخول
            z = 1 + (0 if first else (float(e.get('zoom', 1.0)) - 1) * (1 - ease(lt / el))) + float(shot.get('push', 0)) * min(1, lt / max(L, 0.1))
            deg = 0.0
            rl = shot.get('roll')
            if rl:      # الأفق يميل ويرجع — كاميرا FPV
                idx = bounds.index(s0)
                deg = float(rl.get('amp', 3)) * math.sin(2 * math.pi * t / float(rl.get('period', 2.4)) + 1.9 * idx)
            if whip:
                deg += whip[0] * float(st.get('whip', {}).get('spin', 7)) * whip[2]
                z += whip[0] * float(st.get('whip', {}).get('zoom', 0.08))
            if rl or whip:
                z *= roll_zoom(float(rl.get('amp', 3)) if rl else 0, W, H) if rl else 1
                z = max(z, roll_zoom(deg, W, H))
            pil = zoom_frame(pil, z, W, H, deg)
        f = np.asarray(pil, np.float32) / 255
        f = f @ M.T + o
        if look.get('curve'):
            f = (f - 0.5) * float(look['curve']) + 0.5 + float(look.get('lift', 0))
        if look.get('sat'):
            Yc = (f @ FWD[0])[..., None]
            f = Yc + (f - Yc) * float(look['sat'])
        if lut is not None:
            Y = np.clip((f @ FWD[0] - 0.5) * con + 0.5, 0, 1)
            gm = lut[(Y * 255).astype(np.uint8)]
            f = f * (1 - mix) + gm * mix
        if bl:
            Y = f @ FWD[0]
            hl = np.clip((Y - bl.get('thr', 0.7)) / (1 - bl.get('thr', 0.7)), 0, 1)
            hb = Image.fromarray((hl * 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR).filter(
                ImageFilter.GaussianBlur(10 * sc_)).resize((W, H), Image.BILINEAR)
            f = f + (np.asarray(hb, np.float32) / 255)[..., None] * hex2f(bl.get('color', '#FFB070')) * float(bl.get('amount', 0.3))
        for L_ in lights:       # المصابيح تتوهّج وتومض على النبضة
            if L_['t0'] <= t < L_['t1']:
                f = draw_lights(f, L_, t, fps, beats, W, H)
        if haze is not None:
            f = 1 - (1 - np.clip(f, 0, 1)) * (1 - haze)
        if leak is not None:
            pulse = float(lk.get('amount', 0.25)) * (0.8 + 0.2 * math.sin(t * 1.3))
            f = 1 - (1 - np.clip(f, 0, 1)) * (1 - leak * pulse)
        f *= vig
        if grain:
            f += rng.normal(0, grain, (H, W, 1)).astype(np.float32)
        # دخان يمسح الكادر (افتتاح / بين لقطتين)
        for s_t in smoke_at:
            L_ = float(sm.get('len', 0.9))
            p_ = (t - s_t) / L_
            if 0 <= p_ <= 1:
                c = math.sin(math.pi * p_)
                off = int(p_ * sw_ * 0.8)
                n = 0.6 * smoke_n[0][:, off:off + sw_] + 0.4 * smoke_n[1][:, sw_ - off // 2: 2 * sw_ - off // 2]
                m = np.clip((n * ygrad + c * float(sm.get("density", 0.5)) - 0.72) * 3.0, 0, 1) * c * float(sm.get("opacity", 0.85))
                mm = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32)[..., None] / 255
                f = f * (1 - mm) + smoke_c * mm
        if end_at is not None and t >= end_at:
            d = ease((t - end_at) / 0.4) * float(end.get('dim', 0.55))
            g = f.mean(2, keepdims=True)
            f = (f * 0.75 + g * 0.25) * (1 - d)
        out = Image.fromarray((np.clip(f, 0, 1) * 255).astype(np.uint8))
        if shot:
            e = shot.get('entry', {})
            el = float(e.get('len', 0.45))
            k_ = 0.0 if s0 < 1e-6 else 1 - ease(lt / el)
            r = float(e.get('blur', 0)) * sc_ * k_
            if r > 0.4:
                sm4 = out.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(r / 4)).resize((W, H), Image.BILINEAR)
                out = Image.blend(out, sm4, min(1.0, k_ * 1.3))
            lift = 0.0 if s0 < 1e-6 else float(e.get('lift', 0)) * (1 - ease(lt / (el * 1.15)))
            if lift > 0.01:
                arr = np.asarray(out, np.float32)
                tint = hex2f(e.get('lift_color', '#F6E2CC')) * 255
                out = Image.fromarray(np.clip(arr + (tint - arr) * lift, 0, 255).astype(np.uint8))
        elif tr.get('kind') in ('blur', 'flash'):
            near = min((abs(t - c) for c in cuts), default=9)
            if near < tr_len / 2:
                a = 1 - near / (tr_len / 2)
                if tr['kind'] == 'blur':
                    z = 1 + 0.04 * a
                    s4 = out.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(tr_rad * a / 4))
                    s4 = s4.resize((int(W * z), int(H * z)), Image.BILINEAR)
                    ox, oy = (s4.width - W) // 2, (s4.height - H) // 2
                    out = Image.blend(out, s4.crop((ox, oy, ox + W, oy + H)), min(1.0, a * 1.2))
                arr = np.asarray(out, np.float32)
                out = Image.fromarray(np.clip(arr + (255 - arr) * 0.18 * a, 0, 255).astype(np.uint8))
        if whip:        # غباش حركة باتجاه السحبة
            a, ang = whip[0], math.radians(whip[1])
            q = out.resize((W // 3, H // 3), Image.BILINEAR)
            qa = np.asarray(q, np.float32)
            R = float(st.get('whip', {}).get('blur', 150)) * sc_ / 3 * a
            acc = np.zeros_like(qa)
            for i_ in range(9):
                s_ = (i_ / 8 - 0.5) * R
                acc += np.roll(np.roll(qa, int(round(s_ * math.sin(ang))), 0), int(round(s_ * math.cos(ang))), 1)
            mb = Image.fromarray((acc / 9).astype(np.uint8)).resize((W, H), Image.BILINEAR)
            out = Image.blend(out, mb, min(1.0, a * 1.5))
        for x in trans:
            d_ = x.get('len', 0)
            if x['type'] == 'stripes' and abs(t - x['t']) < d_ / 2 + 0.05:      # خطوط أفقية + ومضة
                a = max(0.0, 1 - abs(t - x['t']) / (d_ / 2 + 0.05))
                arr = np.asarray(out, np.float32)
                arr = arr + (255 - arr) * 0.22 * a
                arr = arr * (1 - scan_mask * 0.55 * a)
                out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
            if x['type'] == 'circle' and x['t'] - d_ / 2 <= t <= x['t'] + d_ / 2:  # حافة العدسة: زجاج + قوس قزح
                q_ = (t - (x['t'] - d_ / 2)) / d_
                Rr = (q_ ** 2) * hyp * 1.05
                if 4 < Rr < hyp * 1.02:
                    h2, w2 = H // 2, W // 2
                    ov = Image.new('RGBA', (w2, h2), (0, 0, 0, 0))
                    dr = ImageDraw.Draw(ov)
                    r2, th_ = Rr / 2, max(3, int(W * 0.022 / 2))
                    cx2, cy2 = w2 / 2, h2 / 2
                    dr.ellipse([cx2 - r2 - th_ * 1.6, cy2 - r2 - th_ * 1.6, cx2 + r2 + th_ * 1.6, cy2 + r2 + th_ * 1.6], outline=(0, 0, 0, 150), width=th_ * 2)
                    dr.ellipse([cx2 - r2 - th_ * 0.6, cy2 - r2 - th_ * 0.6, cx2 + r2 + th_ * 0.6, cy2 + r2 + th_ * 0.6], outline=(255, 70, 60, 130), width=max(2, th_ // 2))
                    dr.ellipse([cx2 - r2, cy2 - r2, cx2 + r2, cy2 + r2], outline=(255, 255, 255, 210), width=max(2, th_ // 2))
                    dr.ellipse([cx2 - r2 + th_ * 0.6, cy2 - r2 + th_ * 0.6, cx2 + r2 - th_ * 0.6, cy2 + r2 - th_ * 0.6], outline=(70, 140, 255, 130), width=max(2, th_ // 2))
                    ov = ov.filter(ImageFilter.GaussianBlur(max(1.5, th_ * 0.45))).resize((W, H), Image.BILINEAR)
                    out = out.convert('RGBA')
                    out.alpha_composite(ov)
                    out = out.convert('RGB')
        out = out.convert('RGBA')
        for g_ in ghosts:
            if g_['t0'] <= t < g_['t1']:
                out = draw_ghost(out, g_, t, W, H).convert('RGBA')
        for (t0, t1, x, y, hal, body) in badges:
            if t0 <= t < t1:
                kk = min(ease((t - t0) / bd.get('in', 0.35)), ease((t1 - t) / bd.get('out', 0.25)))
                sc = 1.08 - 0.08 * kk
                b2 = body.resize((int(body.width * sc), int(body.height * sc)), Image.LANCZOS)
                if kk < 0.97:
                    b2 = b2.filter(ImageFilter.GaussianBlur((1 - kk) * float(bd.get('blur', 14)) * sc_))
                paste(out, hal, x, y, kk * bd.get('halo', 0.55))
                paste(out, b2, x, y, kk)
        for T_ in titles:
            out = draw_title(out, T_, t)
        if mark and (end_at is None or t < end_at - 0.1):
            icon, txt, s = mark
            px, py = wm['pos'][0] * W, wm['pos'][1] * H
            paste(out, icon, px, py, 0.92)
            paste(out, txt, min(px, W - txt.width / 2 - W * 0.03), py + s * 0.95, 0.9)
        if end_at is not None and t >= end_at:
            ke = ease((t - end_at - 0.15) / 0.3)
            cy = H * float(end.get('y', 0.82))
            sz = max(2, int(end_icon_c.width * (0.85 + 0.15 * ke)))
            kw = ease((t - end_at - 0.9) / 0.3)   # ملوّنة أول، بعدين بيضاء — مثل الريل
            paste(out, end_icon_c.resize((sz, sz), Image.LANCZOS), W / 2, cy, ke * (1 - kw))
            paste(out, end_icon_w.resize((sz, sz), Image.LANCZOS), W / 2, cy, ke * kw)
            paste(out, end_handle, W / 2, cy + W * 0.085, ke)
            if end_wa:
                paste(out, end_wa, W / 2, cy + W * 0.145, ease((t - end_at - 0.5) / 0.3))
        return np.asarray(out.convert('RGB'))

    if only_times is not None:
        rows = []
        for t in only_times:
            raw = sh(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', src, '-frames:v', '1', '-f', 'rawvideo',
                      '-pix_fmt', 'rgb24', '-']).stdout
            img = np.frombuffer(raw, np.uint8).reshape(H, W, 3)
            a_ = Image.fromarray(img).resize((W // 3, H // 3))
            b_ = Image.fromarray(render(img, t)).resize((W // 3, H // 3))
            pair = Image.new('RGB', (a_.width * 2 + 8, a_.height), (20, 20, 20))
            pair.paste(a_, (0, 0))
            pair.paste(b_, (a_.width + 8, 0))
            rows.append(pair)
        sheet = Image.new('RGB', (rows[0].width * len(rows) + 16 * (len(rows) - 1), rows[0].height), (20, 20, 20))
        for i, r_ in enumerate(rows):
            sheet.paste(r_, (i * (r_.width + 16), 0))
        sheet.save(dst, quality=88)
        print(f'🖼  قبل | بعد عند {only_times} ← {dst}')
        return

    audio = has_audio(src)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                            '-r', f'{fps}', '-i', '-',
                            *(['-i', src, '-map', '0:v', '-map', '1:a', '-c:a', 'copy'] if audio else []),
                            '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-pix_fmt', 'yuv420p',
                            '-movflags', '+faststart', '-shortest', dst], stdin=subprocess.PIPE)
    n = 0
    for img in frames(src, W, H):
        enc.stdin.write(render(img, n / fps).tobytes())
        n += 1
        if n % 90 == 0:
            print(f'  {n / fps:5.1f} / {dur:.1f} ث', flush=True)
    enc.stdin.close()
    enc.wait()
    print(f'✅ «{st.get("title", spec)}» ← {dst}  ({n} فريم · قوة اللون {k})')


XF_EXPR = {   # انتقالات تخلط اللقطتين (xfade · P من 1 إلى 0)
    'circle': "if(lte(hypot(X-W/2,Y-H/2),(1-P)*(1-P)*hypot(W/2,H/2)*1.05),B,A)",   # عدسة تكبر من النص
    'stripes': "if(lt(mod(Y,24),24*(1-P)),B,A)",                                    # خطوط أفقية تتسع
}


def assemble(plan_path, out):
    """يركّب اللقطات بانتقالات الستايل. plan.json:
    {"fps":30, "size":[1080,1920],
     "shots":[{"src":"a.mp4","in":0.5,"dur":1.14,"speed":1.0}, …],
     "trans":[{"type":"circle|stripes|whip|cut","len":0.4,"dir":20,"spin":1}, …]}   ← وحدة بين كل لقطتين
    القطعة i بنص الانتقال؛ اللقطة تاخذ نص طول الانتقال من قبل ومن بعد. يكتب <out>.plan.json للـapply --plan."""
    P = json.load(open(plan_path))
    fps, (W, H) = P.get('fps', 30), P.get('size', [1080, 1920])
    shots, trans = P['shots'], P['trans']
    if len(trans) != len(shots) - 1:
        sys.exit('⛔ trans لازم = عدد اللقطات - 1')
    dl = [0.0] + [(t_.get('len', 0.35) if t_['type'] in XF_EXPR else 2 / fps) for t_ in trans] + [0.0]
    args, fc, cuts, c = [], [], [], 0.0
    for i, s in enumerate(shots):
        pre, post = dl[i] / 2, dl[i + 1] / 2
        sp = float(s.get('speed', 1.0))
        ln = pre + s['dur'] + post
        start = max(0.0, s['in'] - pre * sp)
        args += ['-i', s['src']]
        cr = s.get('crop')     # زوم قفزة: قصّ من المصدر (بكسلات المصدر بعد التدوير) — من 4K يطلع حاد
        crf = f"crop={cr[2]}:{cr[3]}:{cr[0]}:{cr[1]}," if cr else ''
        fc.append(f"[{i}:v]trim=start={start:.4f},setpts=(PTS-STARTPTS)/{sp},fps={fps},{crf}scale={W}:{H},setsar=1,"
                  f"tpad=stop_mode=clone:stop_duration=2,trim=end_frame={round(ln * fps)},setpts=PTS-STARTPTS[v{i}]")
        if i:
            cuts.append(round(c, 4))
        c += s['dur']
    last = 'v0'
    for i, t_ in enumerate(trans):
        d, off = dl[i + 1], cuts[i] - dl[i + 1] / 2
        kind = f"custom:expr='{XF_EXPR[t_['type']]}'" if t_['type'] in XF_EXPR else 'fade'
        fc.append(f"[{last}][v{i + 1}]xfade=transition={kind}:duration={d:.4f}:offset={off:.4f}[x{i + 1}]")
        last = f'x{i + 1}'
    sh(['ffmpeg', '-v', 'error', '-y', *args, '-filter_complex', ';'.join(fc), '-map', f'[{last}]',
        '-c:v', 'libx264', '-crf', '15', '-preset', 'fast', '-pix_fmt', 'yuv420p', out])
    meta = {'dur': round(c, 4), 'trans': [dict(t_, t=cuts[i], len=dl[i + 1] if t_['type'] in XF_EXPR else t_.get('len', 0.3))
                                          for i, t_ in enumerate(trans)]}
    meta.update({k_: P[k_] for k_ in ('beats', 'lights') if k_ in P})     # نبضات + مصابيح (بوقت المونتاج)
    json.dump(meta, open(out + '.plan.json', 'w'), ensure_ascii=False, indent=1)
    print(f'✅ {out} · {c:.2f} ث · {len(shots)} لقطة · {", ".join(t_["type"] for t_ in trans)}\n   ← apply … --plan {out}.plan.json')


def parse_opts(argv):
    o = {'badges': []}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--badge':
            o['badges'].append(argv[i + 1]); i += 2
        elif a == '--title':
            o.setdefault('titles', []).append(argv[i + 1]); i += 2
        elif a in ('--no-end', '--no-mark', '--natural'):
            o[a[2:].replace('-', '_')] = True; i += 1
        elif a.startswith('--') and i + 1 < len(argv):
            o[a[2:].replace('-', '_')] = argv[i + 1]; i += 2
        else:
            i += 1
    return o


def main():
    a = sys.argv[1:]
    cmd = a[0] if a else ''
    if cmd == 'breakdown' and len(a) >= 3:
        breakdown(a[1], a[2], int(parse_opts(a[3:]).get('per_sec', 10)))
    elif cmd == 'analyze' and len(a) >= 3:
        analyze(a[1], a[2])
    elif cmd == 'save' and len(a) >= 3:
        save(a[1], a[2])
    elif cmd == 'list':
        list_bank()
    elif cmd == 'apply' and len(a) >= 4:
        run_apply(a[1], a[2], a[3], parse_opts(a[4:]))
    elif cmd == 'assemble' and len(a) >= 3:
        assemble(a[1], a[2])
    elif cmd == 'preview' and len(a) >= 4:
        o = parse_opts(a[4:])
        dur = probe(a[2])[3]
        times = [float(x) for x in o['at'].split(',')] if 'at' in o else [round(dur * f, 2) for f in (0.15, 0.5, 0.97)]
        run_apply(a[1], a[2], a[3], o, only_times=times)
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
