# -*- coding: utf-8 -*-
"""فحص «يبين إنه AI؟» لأي فيديو قبل التسليم (v1).
  python3 51_real_check.py <final.mp4> [--src <source.mp4>] [--range a:b] [--json] [--save <out.json>]

الفكرة: الشي اللي نضيفه (شعار، غطاء لوحة، نص، فلاش) لازم يعيش داخل لقطة التلفون نفسها — نفس الحبوب (grain)،
نفس الحدّة، نفس الإضاءة، وبلا رجفة. أي شي أنظف أو أحدّ أو يلمع أكثر من اللقطة يبين مركّب / AI.

بدون --src (فحص الملف وحده):
  • الحبوب ثابتة عبر الفيديو (هبوط مفاجئ = فلتر تنعيم يبين بلاستيك)
  • وميض الإضاءة داخل اللقطة الواحدة (flicker)
  • فريمات مكررة / متجمدة
  • الصوت: صمت رقمي تام (صفر) بين المؤثرات = يبين مصنوع؛ لازم صوت مكان خفيف · قطع الذروة
مع --src <الأصل> (نفس المقاس وعدد الفريمات، يعني النسخة قبل الزوم/القص):
  • يكتشف المناطق المضافة (الفرق عن الأصل) ولكل منطقة يقارن بحلقة حولها من نفس الفريم:
    – الحبوب: نسبة الضجيج داخل/حول < 0.55 ⇒ ⚠️ «ناعم زيادة / بلاستيك»
    – الحدّة: عرض الحافة حول/داخل > 1.35 ⇒ ⚠️ «أحدّ من اللقطة» (حواف CG بكسل واحد، التلفون 2–3)
    – الهالة: الحلقة حول الإضافة أفتح من الأصل بأكثر من 14 مستوى ⇒ ⚠️ «توهج مبالغ»
❌ = لا تسلّم · ⚠️ = شوف بعينك وصلّح · يخرج بالرمز 3 عند أي ❌.
الإصلاح المعتاد: 51_real_check.py fix <final.mp4> --src <source.mp4> <out.mp4>  — يضيف حبوب مطابقة للّقطة
على المناطق المضافة بس، ويليّن حدّتها لنفس حدّة اللقطة (ما يلمس الباقي)."""
import sys, json, subprocess, os
import numpy as np, cv2

def probe(p):
    o = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height,r_frame_rate,nb_frames',
                        '-of', 'json', p], capture_output=True, text=True).stdout
    return json.loads(o).get('streams', [])

def noise_sigma(g):
    # grain level: mean |high-pass residual| on the flattest 40% of pixels (mean, not median: 8-bit residuals are often exactly 0)
    gf = g.astype(np.float32)
    r = gf - cv2.GaussianBlur(gf, (0, 0), 1.0)
    act = cv2.blur(np.abs(cv2.Laplacian(cv2.GaussianBlur(gf, (0, 0), 1.5), cv2.CV_32F)), (9, 9))
    flat = act <= np.percentile(act, 40)
    return 1.2533 * float(np.abs(r[flat]).mean()) + 1e-3

def region_noise(g, m):
    gf = g.astype(np.float32); r = gf - cv2.GaussianBlur(gf, (0, 0), 1.0)
    act = cv2.blur(np.abs(cv2.Laplacian(cv2.GaussianBlur(gf, (0, 0), 1.5), cv2.CV_32F)), (9, 9))
    if m.sum() < 300: return None
    flat = m & (act <= np.percentile(act[m], 40))
    v = r[flat]
    return 1.2533 * float(np.abs(v).mean()) + 1e-3 if v.size > 150 else None

def edge_energy(g, m):
    # edge WIDTH (blur), contrast-independent: local step height / peak gradient on strong edges. Phone footage ≈ 2-3 px, CG ≈ 1 px
    gf = g.astype(np.float32)
    G = np.hypot(cv2.Sobel(gf, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(gf, cv2.CV_32F, 0, 1, ksize=3)) / 4
    C = cv2.dilate(gf, np.ones((7, 7))) - cv2.erode(gf, np.ones((7, 7)))
    pk = (G >= cv2.dilate(G, np.ones((3, 3))) - 1e-3) & (C > 30) & m
    v = C[pk] / np.maximum(G[pk], 1e-3)
    return float(np.median(v)) if v.size > 40 else None

def edited_mask(f, s):
    d = cv2.absdiff(f, s).max(2)
    d = cv2.GaussianBlur(d, (0, 0), 1.5)
    m = (d > 14).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    keep = np.zeros_like(m)
    for k in range(1, n):
        if st[k, 4] > 600: keep[lab == k] = 1
    return keep

def audio_check(p, res):
    st = [s for s in probe(p) if s['codec_type'] == 'audio']
    if not st:
        res.append(('warn', 'audio', 'ما فيه صوت أبد — فيديو صامت تماماً يبين مصنوع؛ حط صوت مكان خفيف على الأقل')); return
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True).stdout
    a = np.frombuffer(raw, '<i2').astype(np.float32) / 32768
    if a.size == 0: res.append(('fail', 'audio', 'الصوت ما ينفك')); return
    pk = np.abs(a).max()
    clip = (np.abs(a) > 0.995).mean()
    if clip > 1e-4: res.append(('fail', 'audio_clip', f'قطع بالذروة {clip*100:.3f}% من العينات'))
    w = 800; n = a.size // w; rms = np.sqrt((a[:n*w].reshape(n, w)**2).mean(1) + 1e-12)
    dead = rms < 10**(-75/20)                       # digital silence (below -75 dBFS)
    runs, cur = [], 0
    for x in dead:
        cur = cur + 1 if x else 0
        if cur == int(0.5*16000/w): runs.append(1)
    dead_s = dead.sum()*w/16000
    if dead_s > 0.5:
        res.append(('warn', 'audio_dead', f'صمت رقمي تام {dead_s:.1f} ث (بين المؤثرات) — بالتصوير الحقيقي دايم فيه صوت مكان؛ أضف room tone خفيف'))
    else:
        res.append(('ok', 'audio_dead', 'ما فيه صمت رقمي — فيه صوت مكان طول الفيديو'))
    res.append(('ok', 'audio_peak', f'الذروة {20*np.log10(pk+1e-9):.1f} dBFS'))

def check(F, SRC=None, RNG=None):
    res = []
    c = cv2.VideoCapture(F); N = int(c.get(7)); fps = c.get(5) or 30
    s = cv2.VideoCapture(SRC) if SRC else None
    rs = cv2.VideoCapture(SRC) if SRC else None          # original, read only for grain (any size, same frame count)
    if rs is not None and int(rs.get(7)) != N: rs = None
    sigr = []
    if s is not None and (int(s.get(3)), int(s.get(4)), int(s.get(7))) != (int(c.get(3)), int(c.get(4)), N):
        res.append(('warn', 'src', 'الأصل مو بنفس المقاس/عدد الفريمات — أعطني النسخة قبل الزوم/القص؛ تخطيت فحص المناطق المضافة')); s = None
    sig, lum, dup, regs = [], [], 0, []
    prev = None; cuts = []
    a0, b0 = RNG if RNG else (0, N)
    if a0:
        c.set(1, a0)
        if s is not None: s.set(1, a0)
    for i in range(a0, b0):
        ok, f = c.read()
        if not ok: break
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        small = cv2.resize(g, (g.shape[1]//4, g.shape[0]//4), interpolation=cv2.INTER_AREA)
        if prev is not None:
            d = cv2.absdiff(small, prev).mean()
            if d < 0.05: dup += 1
            if d > 18: cuts.append(i)
        prev = small; lum.append(small.mean())
        if rs is not None:
            okr, fr = rs.read()
            if not okr: rs = None
        if (i - a0) % 3 == 0:
            sig.append(noise_sigma(g[::2, ::2]))
            if rs is not None:
                gr_ = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
                if gr_.shape != g.shape: gr_ = cv2.resize(gr_, (g.shape[1], g.shape[0]), interpolation=cv2.INTER_AREA)
                sigr.append(noise_sigma(gr_[::2, ::2]))
        if s is not None:
            ok2, o = s.read()
            if not ok2: s = None; continue
            if (i - a0) % 3: continue
            m = edited_mask(f, o)
            if not m.any(): continue
            if m.mean() > 0.35:                      # whole frame differs = zoom/crop/grade, not an addition: compare the pre-zoom file instead
                geo = locals().get('geo', 0) + 1; continue
            n, lab, st, _ = cv2.connectedComponentsWithStats(m)
            for k in range(1, n):
                x, y, w, h, A = st[k]
                if A < 1500: continue
                mk = (lab == k)
                ring = cv2.dilate(mk.astype(np.uint8), np.ones((31, 31), np.uint8)).astype(bool) & ~cv2.dilate(mk.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
                band = cv2.dilate(mk.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool) & ~mk
                inner = cv2.erode(mk.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
                ni, no = region_noise(g, inner), region_noise(g, ring)
                ei, eo = edge_energy(g, inner), edge_energy(g, ring)
                go = cv2.cvtColor(o, cv2.COLOR_BGR2GRAY)
                halo = float(g[band].astype(np.float32).mean() - go[band].astype(np.float32).mean())
                regs.append(dict(f=i, x=int(x + w/2), y=int(y + h/2), area=int(A),
                                 grain=None if ni is None or no is None else ni/no,
                                 sharp=None if ei is None or eo is None else eo/ei, halo=halo))
    # ── global
    sig = np.array(sig); fi = a0 + np.arange(len(sig))*3; seg = [a0] + cuts + [b0]; drops = 0; drift = []
    for a, b in zip(seg[:-1], seg[1:]):
        x = sig[(fi >= a) & (fi < b)]
        if len(x) < 4: continue
        drops += int((x < 0.6*np.median(x)).sum()); k = max(1, len(x)//4)
        rr = 1.0
        if len(sigr) == len(sig):
            y = np.array(sigr)[(fi >= a) & (fi < b)]; rr = float(y[-k:].mean()/y[:k].mean())
        drift.append((float(x[-k:].mean()/x[:k].mean())/rr, a/fps))
    dr = drops/len(sig); lo = min(drift) if drift else (1, 0)
    res.append(('warn' if dr > 0.08 else 'ok', 'grain_global', f'الحبوب داخل كل لقطة: فريمات أنعم فجأة {dr*100:.0f}%' + (' — فلتر تنعيم يبين' if dr > 0.08 else '')))
    res.append(('warn' if lo[0] < 0.8 else 'ok', 'grain_drift', f'أكثر لقطة تنعّمت من بدايتها لآخرها' + (' (مقارنة بالأصل)' if len(sigr) == len(sig) else '') + f': {lo[0]:.2f} عند {lo[1]:.1f}ث' + (' — الزوم/التكبير يمسح الحبوب، رجّعها' if lo[0] < 0.8 else '')))
    lum = np.array(lum); seg = [0] + [x - a0 for x in cuts] + [len(lum)]; worst = 0
    for a, b in zip(seg[:-1], seg[1:]):
        if b - a > 6:
            x = lum[a:b]; hp = x - cv2.GaussianBlur(x.reshape(1, -1).astype(np.float32), (0, 0), 4).ravel()
            worst = max(worst, float(np.abs(hp).max()))
    res.append(('warn' if worst > 3 else 'ok', 'flicker', f'وميض الإضاءة داخل اللقطة أقصاه {worst:.1f} مستوى' + (' — يبين' if worst > 3 else '')))
    res.append(('warn' if dup > 2 else 'ok', 'frozen', f'فريمات مكررة {dup}'))
    # ── added regions
    if regs:
        gr = [r for r in regs if r['grain'] is not None]; sh = [r for r in regs if r['sharp'] is not None]
        bad_g = [r for r in gr if r['grain'] < 0.55]; bad_s = [r for r in sh if r['sharp'] > 1.35]; bad_h = [r for r in regs if r['halo'] > 14]
        def where(L):
            L = sorted(L, key=lambda r: r['f'])
            return ', '.join(f"{r['f']/fps:.1f}ث({r['x']},{r['y']})" for r in L[:6]) + (' …' if len(L) > 6 else '')
        res.append(('warn' if len(bad_g) > 0.15*len(gr) else 'ok', 'added_grain',
                    f'حبوب الإضافات: وسيط النسبة {np.median([r["grain"] for r in gr]):.2f} (1 = نفس اللقطة)؛ ناعمة زيادة {len(bad_g)}/{len(gr)}' + (' — ' + where(bad_g) if bad_g else '')))
        res.append(('warn' if len(bad_s) > 0.15*len(sh) else 'ok', 'added_sharp',
                    f'حدّة الإضافات: وسيط {np.median([r["sharp"] for r in sh]):.2f}؛ أحدّ من اللقطة {len(bad_s)}/{len(sh)}' + (' — ' + where(bad_s) if bad_s else '')))
        res.append(('warn' if len(bad_h) > 0.15*len(regs) else 'ok', 'added_halo',
                    f'توهج حول الإضافات: أقصى {max(r["halo"] for r in regs):.1f} مستوى؛ مبالغ {len(bad_h)}/{len(regs)}' + (' — ' + where(bad_h) if bad_h else '')))
    elif SRC:
        res.append(('ok', 'added', 'ما لقيت مناطق مضافة'))
    if locals().get('geo', 0) > 3:
        res.append(('warn', 'geometry', f'{locals()["geo"]} فريم يختلف كله عن الأصل (زوم/قص/تلوين) — فحص الإضافات يصح على النسخة قبل الزوم بنفس مقاس الأصل'))
    audio_check(F, res)
    return res

def fix(F, SRC, OUT):
    """grain + softness match on added regions only (keeps everything else bit-identical in content)."""
    c = cv2.VideoCapture(F); s = cv2.VideoCapture(SRC); W, H = int(c.get(3)), int(c.get(4)); fps = c.get(5) or 30
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(round(fps)), '-i', '-',
        '-vf', 'scale=out_color_matrix=bt709:out_range=full:flags=accurate_rnd+full_chroma_int', '-c:v', 'libx264', '-crf', '14', '-preset', 'medium',
        '-pix_fmt', 'yuvj420p', '-color_range', 'pc', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', OUT], stdin=subprocess.PIPE)
    rng = np.random.default_rng(7); i = 0
    def fl(x): return 1.2533*float(np.abs(x - cv2.GaussianBlur(x, (0, 0), 1.0)).mean())
    while True:
        ok, f = c.read(); ok2, o = s.read()
        if not ok or not ok2: break
        m0 = edited_mask(f, o)
        if m0.any():
            m = cv2.GaussianBlur(cv2.dilate(m0.astype(np.float32), np.ones((5, 5), np.uint8)), (0, 0), 2)[..., None]
            gf = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY); go = cv2.cvtColor(o, cv2.COLOR_BGR2GRAY)
            # each addition gets its own amount: the footage's grain right around it minus what it already has
            amp = np.zeros((H, W), np.float32); nc, lab, st, _ = cv2.connectedComponentsWithStats(m0)
            for k in range(1, nc):
                x, y, w, h, A = st[k]; P = 30
                X0, Y0, X1, Y1 = max(0, x-P), max(0, y-P), min(W, x+w+P), min(H, y+h+P)
                mk = (lab[Y0:Y1, X0:X1] == k).astype(np.uint8)
                ring = cv2.dilate(mk, np.ones((41, 41), np.uint8)).astype(bool) & ~cv2.dilate(mk, np.ones((9, 9), np.uint8)).astype(bool)
                target = region_noise(go[Y0:Y1, X0:X1], ring) or noise_sigma(go)
                have = region_noise(gf[Y0:Y1, X0:X1], cv2.erode(mk, np.ones((5, 5), np.uint8)).astype(bool)) or 0
                a_ = np.sqrt(max(target**2 - have**2, 0)) * 1.08
                amp[Y0:Y1, X0:X1] = np.maximum(amp[Y0:Y1, X0:X1], a_ * cv2.dilate(mk, np.ones((7, 7), np.uint8)))
            amp = cv2.GaussianBlur(amp, (0, 0), 3)
            if amp.max() > 0.05:
                n = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 0.55)   # sensor-sized grain
                n *= amp / fl(n[:256, :256])
                lum = gf.astype(np.float32) / 255
                n *= 0.6 + 1.6*np.sqrt(np.clip(lum*(1-lum), 0, 0.25))                 # less in deep black / clipped white
                soft = cv2.GaussianBlur(f, (0, 0), 0.35).astype(np.float32)
                g = soft + n[..., None]
                f = np.clip(f.astype(np.float32)*(1-m) + g*m + 0.5, 0, 255).astype(np.uint8)
        enc.stdin.write(f.tobytes()); i += 1
    enc.stdin.close(); enc.wait(); print('fixed', i, OUT)

if __name__ == '__main__':
    a = sys.argv[1:]
    try: sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception: pass
    if a and a[0] == 'fix':
        pos = [x for x in a[1:] if not x.startswith('--')]; src = a[a.index('--src')+1]
        pos = [x for x in pos if x != src]
        fix(pos[0], src, pos[1]); sys.exit()
    src = a[a.index('--src')+1] if '--src' in a else None
    rng_ = tuple(int(x) for x in a[a.index('--range')+1].split(':')) if '--range' in a else None
    pos = [x for x in a if not x.startswith('--') and x != src and (rng_ is None or x != a[a.index('--range')+1])]
    if not pos: sys.exit(__doc__)
    r = check(pos[0], src, rng_)
    if '--save' in a: json.dump(r, open(a[a.index('--save')+1], 'w'), ensure_ascii=False, indent=1)
    if '--json' in a: print(json.dumps(r, ensure_ascii=False))
    else:
        for lv, k, m in r: print({'ok': '✅', 'warn': '⚠️', 'fail': '❌'}[lv], k, '—', m)
    sys.exit(3 if any(lv == 'fail' for lv, _, _ in r) else 0)
