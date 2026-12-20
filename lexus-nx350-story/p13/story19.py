#!/usr/bin/env python3
"""(story16 = story15, captions: no box, bigger, BEHIND the car: letters rise out from behind the body
 on each cut and sink back before the next. owner: «لا تحط غلاف أسود… كبر الخط… خله خلف السيارة»)
 mattes: story16.py <list.txt> --mattes  -> mattes16.npz (rembg isnet, 540x960 uint8 per full-screen shot)
20 s story, same window idea as story13 (ref12), longer, with the car's specs and the work done.
Palette (owner): black background, white words, yellow headlines/values, red square + ticks.

Car (read from the tailgate badge + official Lexus sources): Lexus NX 350 AWD, Copper Crest,
2.4L turbo, 275 hp, 0-60 mph 6.6 s, AWD, US import.

Every clip used ONCE, forward. Full-screen = native frame; windows = frame scaled DOWN.
usage: story14.py <list.txt> <out.mp4>
"""
import json, os, subprocess, sys, wave
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SP, 'p11'))
sys.path.insert(0, os.path.join(SP, 'p12'))
import build11 as B  # noqa: E402  (ffread, grade)
import text12 as T  # noqa: E402  (card(): locked black box, yellow line + red bar + white line)

FONTS = '/home/user/majedphotos-majed-plugins/majed-video/video-ad-editor/motion/fonts'
BANK = '/home/user/majedphotos-majed-plugins/majed-video/video-ad-editor/sfx/bank.npz'
W, H, FPS = 1080, 1920, 30
CY = 960
BG = np.array([14, 14, 14], np.float32)
WHITE, YELLOW, RED = (245, 245, 245), (0, 204, 255), (40, 30, 230)     # BGR
FS, GAP = 64, 14

BEATS = json.load(open(os.path.join(SP, 'mu/beats.json')))['beats']
DROP_I = int(np.argmin([abs(b - 15.566) for b in BEATS]))
T_DROP = 2.30
SONG_SS = BEATS[DROP_I] - T_DROP


def bt(k):
    i = DROP_I + int(np.floor(k))
    f = k - np.floor(k)
    return BEATS[i] - SONG_SS + f * (BEATS[i + 1] - BEATS[i])


T_A = 1.15
T_FULL0 = T_DROP - 0.20
FULL = [('6399', 5), ('6289', 3), ('6287', 3), ('6290', 3), ('6449', 3), ('6291', 3), ('6357', 3), ('6358', 2)]
_k = np.cumsum([0] + [b for _, b in FULL])
FULL_T = [(sid, bt(_k[j]), bt(_k[j + 1])) for j, (sid, _) in enumerate(FULL)]
P = FULL_T[-1][2]                                # last full shot shrinks into window A
GROW = 7 / FPS
WIN = [  # key, source, in, out, (w, h)
    ('A', '6358', P, P + 0.70, (170, 420)),
    ('B', '6450', P + 0.15, P + 2.20, (230, 560)),
    ('C', '6288', P + 0.45, P + 1.60, (60, 100)),
    ('D', '6448', P + 0.75, P + 2.45, (170, 460)),
    ('E', '6354', P + 1.25, P + 2.90, (170, 400)),
]
T_SQ = P + 2.90                                  # E becomes the red square
END = T_SQ + 1.70
N = int(round((END + 4.6) * FPS))            # + contact end card

CAPS = [  # (t0, t1, small line above, BIG word) one per full-screen shot group
    (FULL_T[0][1], FULL_T[0][2], 'IMPORTED FROM USA', 'DAMAGED'),
    (FULL_T[1][1], FULL_T[1][2], 'STRIP-DOWN', 'FRONT BUMPER'),
    (FULL_T[2][1], FULL_T[2][2], 'STRIP-DOWN', 'REAR BUMPER'),
    (FULL_T[3][1], FULL_T[3][2], 'STRAIGHTENING', 'CHASSIS'),
    (FULL_T[4][1], FULL_T[4][2], 'BEFORE PAINT', 'DISASSEMBLY'),
    (FULL_T[5][1], FULL_T[5][2], 'MASKING', 'PAINT PREP'),
    (FULL_T[6][1], FULL_T[6][2], 'COPPER CREST', 'FULL RESPRAY'),
    (FULL_T[7][1], P - 0.03, 'FINAL FINISH', 'LIKE NEW')]
VIS_MIN = float(os.environ.get("VIS_MIN", "0.62"))
MATTES = os.path.join(HERE, 'mattes16.npz')
SAM_MATTES = os.path.join(HERE, 'mattes_sam16.npz')
# opening: IMG_7004 with the Lexus logo rising out from behind the car in a full 3D 360 spin (p11/lg)
HERO = os.path.join(SP, 'p11', 'lg', 'logohero.mp4')
HERO_PLAIN = os.path.join(SP, 'p11', 'cheroc.mp4')       # same shot, plate covered, no logo
HERO_MATTES = os.path.join(SP, 'p11', 'mattes.npz')      # 'm1': car masks of that shot
DIM = 0.36                 # light black over the background so the car stands out (same as the clean cut)
NO_DIM = {'6449'}          # interior: the cabin is not background   # sam16.py: tracked SAM masks
SPECS = [('ENGINE', '2.4L TURBO'), ('POWER', '275 HP'), ('0-60 MPH', '6.6 SEC'), ('DRIVE', 'AWD')]
CHECK = ['CHASSIS', 'BUMPERS', 'WHEEL ALIGNMENT', 'FULL PAINT']


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ease_io(x):
    x = min(max(x, 0.0), 1.0)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def lerp(a, b, u):
    return a + (b - a) * u


_cache = {}


def font(name, size, var=None):
    f = ImageFont.truetype(os.path.join(FONTS, name), size)
    if var:
        try:
            f.set_variation_by_name(var)
        except Exception:
            pass
    return f


F_WORD = font('Inter-VF.ttf', FS, 'Bold')
F_HEAD = font('Anton-Regular.ttf', 84)
F_SUB = font('Inter-VF.ttf', 36, 'SemiBold')
F_LAB = font('Inter-VF.ttf', 34, 'SemiBold')
F_VAL = font('Anton-Regular.ttf', 54)
F_CHK = font('Inter-VF.ttf', 34, 'Bold')


def glyphs(text, f, track=0):
    key = (text, id(f), track)
    if key not in _cache:
        tmp = Image.new('L', (1600, 260), 0)
        d = ImageDraw.Draw(tmp)
        x = 30
        for ch in text:
            d.text((x, 60), ch, font=f, fill=255)
            x += d.textlength(ch, font=f) + track
        bb = tmp.getbbox()
        a = np.asarray(tmp.crop(bb), np.float32) / 255
        _cache[key] = cv2.GaussianBlur(a, (0, 0), 0.6)
    return _cache[key]


def paste(img, a, x, yc, col, alpha=1.0, align='left'):
    if alpha <= 0:
        return
    h, w = a.shape
    if align == 'center':
        x -= w / 2
    elif align == 'right':
        x -= w
    x0, y0 = int(round(x)), int(round(yc - h / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb:
        return
    al = a[ya - y0:yb - y0, xa - x0:xb - x0, None] * alpha
    img[ya:yb, xa:xb] = img[ya:yb, xa:xb] * (1 - al) + np.array(col, np.float32) * al


def appear(t, t0, t1=None, fin=8, fout=6):
    u = ease((t - t0) * FPS / fin)
    if t1 is not None:
        u *= 1 - ease((t - (t1 - fout / FPS)) * FPS / fout)
    return u, 16 * (1 - ease((t - t0) * FPS / fin))


def tick_box(img, x, yc, alpha):
    if alpha <= 0:
        return
    s = 34
    box = np.zeros((s, s), np.float32)
    cv2.rectangle(box, (0, 0), (s - 1, s - 1), 1.0, -1)
    chk = np.zeros((s, s), np.float32)
    cv2.polylines(chk, [np.array([[8, 18], [14, 25], [27, 9]], np.int32)], False, 1.0, 4, cv2.LINE_AA)
    paste(img, cv2.GaussianBlur(box, (0, 0), 0.6), x, yc, RED, alpha)
    paste(img, chk, x, yc, WHITE, alpha)


# ---------- kinetic type: every letter moves in, keeps moving (tracking + drift), moves out
def ease_back(x):
    x = min(max(x, 0.0), 1.0)
    c1 = 1.5
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


class KText:
    def __init__(self, text, f):
        self.chars = []
        d = ImageDraw.Draw(Image.new('L', (8, 8)))
        asc, desc = f.getmetrics()
        pad = 12
        for ch in text:
            adv = d.textlength(ch, font=f)
            c = Image.new('L', (int(adv) + 2 * pad + 4, asc + desc + 2 * pad), 0)
            ImageDraw.Draw(c).text((pad, pad), ch, font=f, fill=255)
            a = cv2.GaussianBlur(np.asarray(c, np.float32) / 255, (0, 0), 0.6)
            self.chars.append((a, adv))
        self.pad = pad

    def width(self, track):
        return sum(a for _, a in self.chars) + track * (len(self.chars) - 1)

    def draw(self, img, t, x, y, col, t_in, t_out=None, align='left', track0=0.0, track_v=0.0, dx_v=0.0,
             dy_v=0.0, stagger=0.03, rise=38, alpha=1.0):
        if t < t_in:
            return
        el = t - t_in
        tr = track0 + track_v * el
        w = self.width(tr)
        x = x + dx_v * el - (w / 2 if align == 'center' else (w if align == 'right' else 0))
        y = y + dy_v * el
        n = len(self.chars)
        for j, (a, adv) in enumerate(self.chars):
            u = (t - t_in - j * stagger) * FPS / 8
            if u > 0:
                al = alpha * ease(u * 1.6)
                off = rise * (1 - ease_back(u))
                if t_out is not None:
                    e = ease((t - (t_out - 0.30) - j * 0.012) * FPS / 6)
                    al *= 1 - e
                    off -= 30 * e
                if al > 0.003:
                    paste(img, a, x - self.pad, y + off, col, al, 'left')
            x += adv + tr


_kt = {}


def kt(text, f):
    k = (text, id(f))
    if k not in _kt:
        _kt[k] = KText(text, f)
    return _kt[k]


_box = {}


def box_alpha(w, h, r=30):
    k = (int(w), int(h))
    if k not in _box:
        im = Image.new('L', (k[0] + 8, k[1] + 8), 0)
        ImageDraw.Draw(im).rounded_rectangle([4, 4, 4 + k[0], 4 + k[1]], min(r, k[0] // 2, k[1] // 2), fill=255)
        _box[k] = cv2.GaussianBlur(np.asarray(im, np.float32) / 255, (0, 0), 1.2)
    return _box[k]


_fit = {}


def big_font(text, maxw=860, maxs=200):
    if (text, maxw) not in _fit:
        sz = maxs
        while sz > 80:
            f = font('Anton-Regular.ttf', sz)
            if KText(text, f).width(2 + 1.5 * 3) <= maxw:
                break
            sz -= 6
        _fit[(text, maxw)] = font('Anton-Regular.ttf', sz)
    return _fit[(text, maxw)]


F_CAP2 = font('Anton-Regular.ttf', 50)


def caption(img, t, t0, t1, small, big, pl, car):
    """big yellow word comes out from behind the car (car matte hides it): up from behind a top edge,
    down from behind a bottom edge, or sideways from behind a side edge. Small white line + red bar
    sit on the open side. Everything keeps tracking/drifting."""
    fb = big_font(big, pl['fitw'])
    kb, ks = kt(big, fb), kt(small, F_CAP2)
    asc, desc = fb.getmetrics()
    d, el = pl['d'], t - t0
    y_big = pl['base'] - (asc - desc) / 2
    rise = {'up': asc * 1.15, 'down': -asc * 1.15}.get(d, 0.0)
    x = pl['cx']
    if d in ('left', 'right'):
        ww = kb.width(2 + 1.5 * 3)
        x += (-1 if d == 'left' else 1) * ww * 0.6 * (1 - ease_io(el / 0.55))
    if d == 'down':                       # open side is below: bar and small line under the word
        yb, ys = pl['base'] + 24, pl['base'] + 24 + 44
    else:
        yb = y_big - asc * 0.62
        ys = yb - 44
    txt = img.copy()
    sh = np.zeros((H, W, 3), np.float32)
    kb.draw(sh, t, x, y_big, (1, 1, 1), t0 + 0.06, t1, 'center', 2, 1.5, -6, 0, 0.04, rise)
    ks.draw(sh, t, pl['cx'], ys, (1, 1, 1), t0 + 0.32, t1, 'center', 5, 1.6, 6, 0, 0.018, 40)
    r0 = max(0, int(min(y_big - asc * 1.6, ys - 80)))
    r1 = min(H, int(max(y_big + asc * 1.6, ys + 80)))
    band = cv2.GaussianBlur(sh[r0:r1, :, 0], (0, 0), 7)
    txt[r0:r1] *= (1 - 0.42 * np.clip(band * 1.6, 0, 1))[..., None]
    kb.draw(txt, t, x, y_big, YELLOW, t0 + 0.06, t1, 'center', 2, 1.5, -6, 0, 0.04, rise)
    bl = 90 * ease((el - 0.30) / 0.25) + 16 * max(0.0, el - 0.55)
    bl *= 1 - ease_io((t - (t1 - 0.28)) / 0.2)
    if bl > 1:
        paste(txt, np.ones((8, int(bl)), np.float32), pl['cx'], yb, RED, 1.0, 'center')
    ks.draw(txt, t, pl['cx'], ys, WHITE, t0 + 0.32, t1, 'center', 5, 1.6, 6, 0, 0.018, 40)
    # letters come out from behind the car body; if the car would keep eating a letter, the word then
    # steps in front of it so it reads in full
    fa = min(0.75, (t1 - t0) * 0.42)              # short shots step forward sooner, before the cut
    w = 1.0 if pl['hold'] else 1 - ease_io((el - fa) / 0.3)
    if w <= 0 or car is None:
        return txt
    m = car[..., None] * w
    return txt * (1 - m) + img * m


def cover(frame, w, h):
    w, h = max(1, int(round(w))), max(1, int(round(h)))
    s = max(w / W, h / H)
    rw, rh = max(w, int(np.ceil(W * s))), max(h, int(np.ceil(H * s)))
    r = cv2.resize(frame, (rw, rh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    x0, y0 = (rw - w) // 2, (rh - h) // 2
    return r[y0:y0 + h, x0:x0 + w]


def put(img, blk, cx, cy):
    h, w = blk.shape[:2]
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xa < xb and ya < yb:
        img[ya:yb, xa:xb] = blk[ya - y0:yb - y0, xa - x0:xb - x0]


def load(src):
    spans = {}
    for sid, t0, t1 in FULL_T:
        spans[sid] = (t0, t1)
    for key, sid, t0, t1, _ in WIN:
        a = spans.get(sid, (t0, t1))[0]
        spans[sid] = (a, (T_SQ + 0.3) if key == 'E' else t1 + GROW)
    clips = {}
    for sid, (t0, t1) in spans.items():
        f0, f1 = int(round(t0 * FPS)), int(round(t1 * FPS)) + 1
        dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                             '-of', 'csv=p=0', src[sid]]))
        need = (f1 - f0) / FPS
        assert need <= dur + 0.05, (sid, 'clip too short', round(need, 2), dur)
        ss = max(0.0, min(0.25, dur - need - 0.04))
        fs = B.ffread(src[sid], ss, f1 - f0)
        clips[sid] = (f0, [B.grade(f) for f in fs])          # uint8: keeps memory down
        print(f'clip {sid} {t0:5.2f}-{t1:5.2f}s need {need:.2f} of {dur:.2f} (ss {ss:.2f}) got {len(fs)}', flush=True)
    nh = int(round(T_DROP * FPS)) + 1
    hm = np.load(HERO_MATTES)['m1']
    assert len(hm) >= nh, ('hero mattes too short', len(hm), nh)
    fs, pl = B.ffread(HERO, 0, nh), B.ffread(HERO_PLAIN, 0, nh)
    gains = []
    for k in range(nh):          # the logo itself stays bright: where it differs from the plain shot
        d = np.abs(fs[k].astype(np.float32) - pl[k].astype(np.float32)).max(2)
        logo = cv2.GaussianBlur(np.clip(d / 40, 0, 1), (0, 0), 1.0)
        gains.append(dim_gain(hm[k].astype(np.float32) / 255, logo))
    clips['hero'] = (0, [B.grade(f) for f in fs])
    HERO_GAIN[:] = gains
    print('clip hero', nh, 'frames', flush=True)
    return clips


HERO_GAIN = []


def dim_gain(a, extra=None):
    """car mask (540x960, 0..1) -> per-pixel gain at full size; soft wide edge so it reads as light falloff."""
    a = fill_holes(a)
    a = cv2.erode(a, np.ones((7, 7), np.uint8))   # the shade reaches onto the car edge: no bright ring
    a = cv2.GaussianBlur(a, (0, 0), 5)
    a = cv2.resize(a, (W, H), interpolation=cv2.INTER_CUBIC)
    if extra is not None:
        a = np.maximum(a, extra)
    return (1 - DIM * (1 - np.clip(a, 0, 1))).astype(np.float32)


DIM_SRC = {}   # sid -> (f0, masks) used for the dim (rembg, holes filled)


def frame_of(clips, sid, i):
    f0, fs = clips[sid]
    return fs[min(max(i - f0, 0), len(fs) - 1)].astype(np.float32)


# ---------- car mattes for the full-screen shots
MAT, PLACE = {}, []


def full_spans(src):
    out = []
    for sid, t0, t1 in FULL_T:
        f0, f1 = int(round(t0 * FPS)), int(round(t1 * FPS)) + 1
        dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                             '-of', 'csv=p=0', src[sid]]))
        need = (f1 - f0) / FPS
        if sid == WIN[0][1]:                         # 6358 continues into window A: same start as load()
            need = (int(round((WIN[0][3] + GROW) * FPS)) + 1 - f0) / FPS
        ss = max(0.0, min(0.25, dur - need - 0.04))
        out.append((sid, ss, f0, f1))
    return out


def make_mattes(src):
    from rembg import remove, new_session
    S = new_session('isnet-general-use')
    res = {}
    for sid, ss, f0, f1 in full_spans(src):
        fs = B.ffread(src[sid], ss, f1 - f0, size=(540, 960))
        ms = [np.clip((np.asarray(remove(f[..., ::-1].copy(), session=S, only_mask=True)).astype(np.float32)
                       / 255 - 0.25) / 0.5, 0, 1) for f in fs]
        x = np.stack(ms)
        y = x.copy()
        for j in range(len(x)):
            y[j] = x[max(0, j - 2):j + 3].mean(0)
        res[sid] = (y * 255).astype(np.uint8)
        print('matte', sid, len(fs), round(float(y.mean()), 2), flush=True)
    np.savez_compressed(MATTES, **res)


def fill_holes(a):
    bw = (a > 0.5).astype(np.uint8)
    ff = bw.copy()
    mask = np.zeros((bw.shape[0] + 2, bw.shape[1] + 2), np.uint8)
    for x, y in ((0, 0), (bw.shape[1] - 1, 0), (0, bw.shape[0] - 1), (bw.shape[1] - 1, bw.shape[0] - 1)):
        if ff[y, x] == 0:
            cv2.floodFill(ff, mask, (x, y), 2)
    return np.maximum(a, (ff == 0).astype(np.float32))


def prep_mattes(src):
    z = np.load(MATTES)
    for sid, ss, f0, f1 in full_spans(src):
        M = z[sid].astype(np.float32) / 255
        cov = M.reshape(len(M), -1).mean(1)
        good = np.flatnonzero(cov >= 0.7 * np.median(cov))
        MAT[sid] = (f0, [fill_holes(M[good[np.argmin(np.abs(good - j))]]) for j in range(len(M))])
    DIM_SRC.update(MAT)
    if os.path.exists(SAM_MATTES):      # SAM masks of the exact car part (no hole filling: the cabin stays open)
        zs = np.load(SAM_MATTES)
        for sid in zs.files:
            MAT[sid] = (MAT[sid][0], list(zs[sid].astype(np.float32) / 255))
    import place17
    for k, (t0, t1, small, big) in enumerate(CAPS):
        sid = FULL_T[k][0]
        mb = np.mean(MAT[sid][1], 0)
        widths = {fw: kt(big, big_font(big, fw)).width(2 + 1.5 * 3) for fw in (860, 720, 600)}

        def cap_of(fw):
            bb = big_font(big, fw).getbbox('H')
            return bb[3] - bb[1]
        best = place17.search([mb], widths, cap_of, y_hi=1640)
        assert best, ('no spot behind the car for', big)
        cap, ww, cx, base = cap_of(best['fitw']), widths[best['fitw']], best['cx'], best['base']
        r0, r1 = int((base - cap) / 2), int(base / 2)
        c0, c1 = int((cx - ww / 2) / 2), int((cx + ww / 2) / 2)
        sl = min(1 - mb[r0:r1, x:x + 12].mean() for x in range(c0, c1 - 11, 12))
        best['hold'] = bool(sl >= 0.6)
        PLACE.append(best)
        print('place', big, {k_: (round(float(v), 2) if not isinstance(v, str) else v) for k_, v in best.items()},
              flush=True)


def car_matte(sid, i):
    if sid not in MAT:
        return None
    f0, ms = MAT[sid]
    m = ms[min(max(i - f0, 0), len(ms) - 1)]
    m = cv2.GaussianBlur(m, (0, 0), 1.0)
    return cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR)


# ---------------- end card: contact (garage logo, call / WhatsApp numbers, address) ----------------
END_CARD = 4.6                                    # seconds after END
LOGO = '/home/user/majedphotos-majed-plugins/majed-video/video-ad-editor/brand/logo-wide.png'
NUMBERS = ['98880043', '94980880', '24455888']
F_AR_T = font('Tajawal-Black.ttf', 112)
F_AR_1 = font('Tajawal-Bold.ttf', 60)
F_AR_2 = font('Tajawal-Regular.ttf', 44)
F_NUM = font('Anton-Regular.ttf', 104)
F_CALL = font('Inter-VF.ttf', 38, 'Bold')
F_ADR1 = font('Inter-VF.ttf', 44, 'SemiBold')
F_ADR2 = font('Inter-VF.ttf', 34, 'Medium')
GOLD = (40, 165, 215)                             # BGR, the yellow a shade deeper for the rings
GREY = (200, 200, 200)
Y_LOGO, Y_ICON, Y_TITLE, Y_CALL = 300, 610, 830, 935
Y_PILL = [1050, 1185, 1320]
Y_MSG, Y_ADR = 1480, 1640
_ec = {}


def ar_word(text, f):
    """one Arabic word, shaped right-to-left with joined letters (raqm) -> alpha map"""
    k = (text, id(f))
    if k not in _ec:
        x0, y0, x1, y1 = f.getbbox(text, direction='rtl', language='ar')
        asc, desc = f.getmetrics()
        pad = 12
        c = Image.new('L', (x1 - x0 + 2 * pad, asc + desc + 2 * pad), 0)
        ImageDraw.Draw(c).text((pad - x0, pad), text, font=f, fill=255, direction='rtl', language='ar')
        _ec[k] = cv2.GaussianBlur(np.asarray(c, np.float32) / 255, (0, 0), 0.6)
    return _ec[k]


def ar_line(img, t, text, f, cx, y, col, t_in, stagger=0.10, rise=50, sp=None):
    """words rise in one after another, starting from the right (reading order), and keep drifting"""
    words = text.split(' ')
    ims = [ar_word(w, f) for w in words]
    sp = f.size * 0.22 - 24 if sp is None else sp      # minus the glyph padding on both sides
    tot = sum(a.shape[1] for a in ims) + sp * (len(ims) - 1)
    xr = cx + tot / 2
    for k, a in enumerate(ims):
        u = (t - t_in - stagger * k) / 0.42
        if u > 0:
            off = rise * (1 - ease_back(min(1.0, u)))
            al = min(1.0, u * 2.2)
            paste(img, a, xr - a.shape[1] + 1.5 * (t - t_in), y + off, col, al, 'left')
        xr -= a.shape[1] + sp


def rrect(w, h, r, ss=3):
    """anti-aliased rounded rectangle alpha"""
    w, h = max(2, int(w)), max(2, int(h))
    c = Image.new('L', (w * ss, h * ss), 0)
    ImageDraw.Draw(c).rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), int(min(r, h / 2, w / 2) * ss), fill=255)
    return np.asarray(c.resize((w, h), Image.LANCZOS), np.float32) / 255


CALL_PATH = ('M20.01 15.38c-1.23 0-2.42-.2-3.53-.56-.35-.12-.74-.03-1.01.24l-1.57 1.97c-2.83-1.35-5.48-3.9'
             '-6.89-6.83l1.95-1.66c.27-.28.35-.67.24-1.02-.37-1.11-.56-2.3-.56-3.53 0-.54-.45-.99-.99-.99H4.19'
             'C3.65 3 3 3.24 3 3.99 3 13.28 10.73 21 20.01 21c.71 0 .99-.63.99-1.18v-3.45c0-.54-.45-.99-.99-.99z')
# handset outline: Material Icons "call" (Apache License 2.0), 24x24 viewbox


def svg_poly(path, steps=16):
    import re
    tok = re.findall(r'[MmCcLlHhVvZz]|-?\d*\.?\d+(?:e-?\d+)?', path)
    pts, cur, cmd, i = [], np.zeros(2), None, 0
    num = lambda: float(tok[i])
    while i < len(tok):
        if tok[i].isalpha():
            cmd = tok[i]
            i += 1
            if cmd in 'Zz':
                continue
        rel = cmd.islower()
        c = cmd.upper()
        if c in 'ML':
            p = np.array([float(tok[i]), float(tok[i + 1])]) + (cur if rel else 0)
            i += 2
            pts.append(p)
            cur = p
            if c == 'M':
                cmd = 'l' if rel else 'L'
        elif c == 'H':
            cur = np.array([float(tok[i]) + (cur[0] if rel else 0), cur[1]])
            i += 1
            pts.append(cur)
        elif c == 'V':
            cur = np.array([cur[0], float(tok[i]) + (cur[1] if rel else 0)])
            i += 1
            pts.append(cur)
        elif c == 'C':
            v = np.array([float(x) for x in tok[i:i + 6]]).reshape(3, 2) + (cur if rel else 0)
            i += 6
            p0 = cur
            for u in np.linspace(0, 1, steps)[1:]:
                pts.append((1 - u) ** 3 * p0 + 3 * (1 - u) ** 2 * u * v[0] + 3 * (1 - u) * u * u * v[1] + u ** 3 * v[2])
            cur = v[2]
    return np.array(pts)


def phone_glyph(s):
    """filled handset from the icon path, anti-aliased"""
    k = ('phone', s)
    if k not in _ec:
        ss = 4
        P = svg_poly(CALL_PATH)
        P = (P - 2.0) / 20.0 * s * ss                  # icon spans 3..21 of 24: fit with a small margin
        c = Image.new('L', (s * ss, s * ss), 0)
        ImageDraw.Draw(c).polygon([tuple(p) for p in P], fill=255)
        _ec[k] = np.asarray(c.resize((s, s), Image.LANCZOS), np.float32) / 255
    return _ec[k]


def pin_glyph(s):
    k = ('pin', s)
    if k not in _ec:
        ss = 4
        S_ = s * ss
        c = Image.new('L', (S_, int(S_ * 1.35)), 0)
        d = ImageDraw.Draw(c)
        r, cx, cy, lw = S_ * 0.40, S_ / 2, S_ * 0.45, int(S_ * 0.11)
        d.polygon([(cx - r * 0.86, cy + r * 0.50), (cx + r * 0.86, cy + r * 0.50), (cx, S_ * 1.30)], fill=255)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
        r2 = r - lw
        d.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), fill=0)
        d.polygon([(cx - r2 * 0.80, cy + r2 * 0.62), (cx + r2 * 0.80, cy + r2 * 0.62), (cx, S_ * 1.30 - lw * 1.6)],
                  fill=0)
        r3 = r * 0.30
        d.ellipse((cx - r3, cy - r3, cx + r3, cy + r3), fill=255)
        _ec[k] = np.asarray(c.resize((s, int(s * 1.35)), Image.LANCZOS), np.float32) / 255
    return _ec[k]


def logo_rgba():
    if 'logo' not in _ec:
        L = cv2.imread(LOGO, cv2.IMREAD_UNCHANGED).astype(np.float32)
        ys, xs = np.nonzero(L[..., 3] > 8)
        L = L[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        w = 600
        h = int(round(L.shape[0] * w / L.shape[1]))
        L = cv2.resize(L, (w, h), interpolation=cv2.INTER_AREA)
        _ec['logo'] = (L[..., :3], L[..., 3] / 255)
    return _ec['logo']


def put_rgba(img, rgb, a, cx, cy, alpha=1.0):
    h, w = a.shape
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb or alpha <= 0:
        return
    al = a[ya - y0:yb - y0, xa - x0:xb - x0, None] * alpha
    img[ya:yb, xa:xb] = img[ya:yb, xa:xb] * (1 - al) + rgb[ya - y0:yb - y0, xa - x0:xb - x0] * al


def ring(img, cx, cy, r, th, col, alpha):
    if alpha <= 0.01 or r < 2:
        return
    R = int(r + th + 3)
    yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
    d = np.abs(np.sqrt(xx * xx + yy * yy) - r)
    a = np.clip(th / 2 + 0.7 - d, 0, 1)
    paste(img, a, cx - R, cy, col, alpha, 'left')


def endcard(te, old, rng):
    img = np.empty((H, W, 3), np.float32)
    img[:] = BG
    img += rng.randn(H // 4, W // 4, 1).repeat(4, 0).repeat(4, 1).astype(np.float32) * 1.4
    f = ease_io(te / 0.35)
    if old is not None and f < 1:                  # the story's last screen hands over to the card
        img = old * (1 - f) + img * f
    dy = -5.0 * te                                  # the whole card keeps floating up slowly
    # red square of REPAIR ■ PAINT grows into the yellow call button
    u = ease_io(te / 0.45)
    s = lerp(46, 190, u)
    col = tuple(lerp(a, b, u) for a, b in zip(RED, YELLOW))
    v = ease_back(min(1.0, max(0.0, (te - 0.30) / 0.30)))
    icy = lerp(CY, Y_ICON + dy, u)
    if te > 0.45:                                   # pulse rings, always moving
        for k in range(3):
            ph = ((te - 0.45) / 1.35 + k / 3) % 1.0
            ring(img, W / 2, icy, 112 + 150 * ph, 3.0, GOLD, 0.85 * (1 - ph) * min(1.0, (te - 0.45) * 3))
    bx = rrect(s, s, lerp(0, 44, u))
    paste(img, bx * 0.55, W / 2 - s / 2, icy + 10, (0, 0, 0), 0.6 * u, 'left')         # soft drop shadow
    paste(img, bx, W / 2 - s / 2, icy, col, 1.0, 'left')
    if te > 0.30:                                   # handset pops in, then rings (wiggles) every 1.5 s
        g = phone_glyph(118)
        sc = max(0.05, v)
        g2 = cv2.resize(g, (max(2, int(118 * sc)), max(2, int(118 * sc))), interpolation=cv2.INTER_AREA)
        w8 = (te - 0.55) % 1.5
        ang = 13 * np.sin(w8 * 38) * np.exp(-w8 * 6) if te > 0.55 else 0.0
        M = cv2.getRotationMatrix2D((g2.shape[1] / 2, g2.shape[0] / 2), ang, 1.0)
        g2 = cv2.warpAffine(g2, M, (g2.shape[1], g2.shape[0]), flags=cv2.INTER_LINEAR)
        paste(img, g2, W / 2 - g2.shape[1] / 2, icy, (18, 18, 18), 1.0, 'left')
    # garage logo: rises in with a full 360 spin, then a shine runs across it
    if te > 0.12:
        rgb, a = logo_rgba()
        p = min(1.0, (te - 0.12) / 0.75)
        e = ease(p)
        th = 2 * np.pi * (1 - e)
        cx_ = abs(np.cos(th))
        sc = 0.55 + 0.45 * ease_back(p)
        w = max(2, int(a.shape[1] * sc * max(0.03, cx_)))
        h = max(2, int(a.shape[0] * sc))
        r2 = cv2.resize(rgb, (w, h), interpolation=cv2.INTER_AREA)
        a2 = cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA)
        if np.cos(th) < 0:                          # back face: mirrored and a touch darker
            r2, a2 = r2[:, ::-1] * 0.7, a2[:, ::-1]
        sw = (te - 1.0) / 0.55                      # shine sweep
        if 0 < sw < 1:
            xx = np.arange(w, dtype=np.float32)[None, :] + 0.45 * np.arange(h, dtype=np.float32)[:, None]
            band = np.exp(-((xx - (-0.2 + 1.5 * sw) * w) / (0.07 * w)) ** 2)
            r2 = r2 + (255 - r2) * (band * 0.55)[..., None]
        put_rgba(img, r2, a2, W / 2, Y_LOGO + dy + 40 * (1 - e) + 6 * np.sin(te * 2.2), min(1.0, p * 3))
    # title + call line
    ar_line(img, te, 'تواصل معنا', F_AR_T, W / 2, Y_TITLE + dy, WHITE, 0.55, 0.14, 70)
    kt('CALL · WHATSAPP', F_CALL).draw(img, te, W / 2, Y_CALL + dy, YELLOW, 0.78, None, 'center',
                                       14, 2.0, 0, 0, 0.022, 30)
    # number pills: open from the centre, red tick on the left, digits rise one by one
    for k, num in enumerate(NUMBERS):
        t0 = 0.95 + 0.16 * k
        if te < t0:
            continue
        y = Y_PILL[k] + dy
        ow = ease_io((te - t0) / 0.28)
        pw, ph = lerp(120, 880, ow), 116
        bx = rrect(pw, ph, 30)
        paste(img, bx, W / 2 - pw / 2, y, (44, 42, 40), 0.92, 'left')
        edge = np.clip(bx - cv2.erode(bx, np.ones((5, 5), np.uint8)), 0, 1)
        paste(img, edge, W / 2 - pw / 2, y, (92, 88, 84), 0.9, 'left')
        rb = ease((te - t0 - 0.18) / 0.2)
        if rb > 0:
            paste(img, np.ones((int(54 * rb) + 1, 8), np.float32), W / 2 - pw / 2 + 34, y, RED, 1.0, 'left')
        kt(num, F_NUM).draw(img, te, W / 2, y - 2, WHITE, t0 + 0.12, None, 'center', 6, 1.2, 0, 0, 0.035, 54)
    # message pill
    t0 = 1.50
    if te > t0:
        y = Y_MSG + dy
        ow = ease_io((te - t0) / 0.28)
        pw, ph = lerp(120, 880, ow), 168
        bx = rrect(pw, ph, 30)
        paste(img, bx, W / 2 - pw / 2, y, (44, 42, 40), 0.92, 'left')
        edge = np.clip(bx - cv2.erode(bx, np.ones((5, 5), np.uint8)), 0, 1)
        paste(img, edge, W / 2 - pw / 2, y, (92, 88, 84), 0.9, 'left')
        ar_line(img, te, 'صوّر الضرر وارسله واتساب', F_AR_1, W / 2, y - 28, WHITE, t0 + 0.14, 0.08, 40)
        ar_line(img, te, 'ونرد عليك بالتسعير', F_AR_2, W / 2, y + 40, GREY, t0 + 0.42, 0.08, 30)
    # address with a pin that drops in
    t0 = 2.05
    if te > t0:
        y = Y_ADR + dy
        pg = pin_glyph(62)
        pv = ease_back(min(1.0, (te - t0) / 0.35))
        paste(img, pg, 150, y + 10 - 60 * (1 - pv), YELLOW, min(1.0, (te - t0) * 4), 'left')
        kt('Al Maabilah Industrial Area', F_ADR1).draw(img, te, 240, y - 26, WHITE, t0 + 0.10, None, 'left',
                                                       0.5, 0.8, 2, 0, 0.012, 26)
        kt('Street No. 1 · Muscat · Oman', F_ADR2).draw(img, te, 240, y + 30, GREY, t0 + 0.25, None, 'left',
                                                        1.0, 0.8, 2, 0, 0.012, 22)
    return img


def render_main(i, clips, cards, rng):
    t = i / FPS
    img = np.empty((H, W, 3), np.float32)
    img[:] = BG
    img += rng.randn(H // 4, W // 4, 1).repeat(4, 0).repeat(4, 1).astype(np.float32) * 1.4
    row = None
    car, sid = None, None
    if t < T_DROP:
        img = frame_of(clips, 'hero', i) * HERO_GAIN[min(i, len(HERO_GAIN) - 1)][..., None]
    elif t < P:
        sid = [s for s, t0, t1 in FULL_T if t0 <= t < t1]
        sid = sid[0] if sid else FULL_T[-1][0]
        img = frame_of(clips, sid, i).copy()
        car = car_matte(sid, i)
        if sid not in NO_DIM:
            f0, ms = DIM_SRC[sid]
            img *= dim_gain(ms[min(max(i - f0, 0), len(ms) - 1)])[..., None]
    else:
        row = []
        for key, sid, t0, t1, (w, h) in WIN:
            if key == 'A':
                if t > t1 + GROW:
                    continue
                u = ease_io((t - P) / 0.30)
                g = 1 - ease_io((t - t1) / GROW)
                row.append((lerp(W, w, u) * g, lerp(H, h, u), frame_of(clips, sid, i), 1.0))
            elif key == 'E':
                if t < t0:
                    continue
                ww, hh, vis = w * ease_io((t - t0) / GROW), h, 1.0
                if t >= T_SQ:
                    v = ease_io((t - T_SQ) / 0.30)
                    ww, hh = lerp(w, 92, v), lerp(h, 92, v)
                    vv = ease((t - T_SQ - 0.35) / 0.25)
                    ww, hh = lerp(ww, 46, vv), lerp(hh, 46, vv)
                    vis = 1 - ease((t - T_SQ - 0.15) / 0.12)
                row.append((ww, hh, frame_of(clips, sid, i), vis))
            else:
                if t < t0 or t > t1 + GROW:
                    continue
                g = ease_io((t - t0) / GROW) * (1 - ease_io((t - t1) / GROW))
                row.append((w * g, h, frame_of(clips, sid, i), 1.0))
    if row is not None:
        row = [r for r in row if r[0] > 0.5]
        total = sum(r[0] for r in row) + GAP * max(0, len(row) - 1)
        x = W / 2 - total / 2
        for ww, hh, content, vis in row:
            blk = np.empty((max(1, int(round(hh))), max(1, int(round(ww))), 3), np.float32)
            blk[:] = RED
            if content is not None and vis > 0:
                blk = blk * (1 - vis) + cover(content, blk.shape[1], blk.shape[0]) * vis
            put(img, blk, x + ww / 2, CY)
            x += ww + GAP
        left, right = W / 2 - total / 2, W / 2 + total / 2
        tr = 7 * (1 - ease(t / T_A)) + (3.5 * max(0.0, t - T_SQ - 0.3))
        kl, kr = kt('REPAIR', F_WORD), kt('PAINT', F_WORD)
        kl.draw(img, t, left - GAP, CY, WHITE, -1, None, 'right', tr)
        kr.draw(img, t, right + GAP, CY, WHITE, -1, None, 'left', tr)
    for k, (t0, t1, small, big) in enumerate(CAPS):
        if t0 <= t < t1 and car is not None:
            img = caption(img, t, t0, t1, small, big, PLACE[k], car)
    if t >= P + 0.15:
        for k, (lab, val) in enumerate(SPECS):
            ti = P + 0.20 + 0.22 * k
            y = 330 + 72 * k
            kt(lab, F_LAB).draw(img, t, 500, y, WHITE, ti, None, 'right', 3, 1.2, -4, -5, 0.02, 24, 0.9)
            kt(val, F_VAL).draw(img, t, 530, y, YELLOW, ti + 0.08, None, 'left', 1, 1.4, 4, -5, 0.035, 36)
        for k, item in enumerate(CHECK):
            ti = P + 0.95 + 0.22 * k
            if t < ti:
                continue
            el = t - ti
            cx, y = (95 if k % 2 == 0 else 625), 1320 + 74 * (k // 2) + 5 * el
            pop = ease_back(el * FPS / 7)
            s = max(1, int(round(34 * pop)))
            bx = cv2.GaussianBlur(np.ones((s, s), np.float32), (0, 0), 0.6)
            paste(img, bx, cx + (34 - s) / 2, y, RED, min(1.0, el * FPS / 4), 'left')
            if el > 0.12:
                chk = np.zeros((34, 34), np.float32)
                q = min(1.0, (el - 0.12) * FPS / 5)
                pts = np.array([[8, 18], [14, 25], [27, 9]], np.float32)
                seg1 = pts[0] + (pts[1] - pts[0]) * min(1.0, q * 2)
                cv2.line(chk, tuple(int(v) for v in pts[0]), tuple(int(v) for v in seg1), 1.0, 4, cv2.LINE_AA)
                if q > 0.5:
                    seg2 = pts[1] + (pts[2] - pts[1]) * (q - 0.5) * 2
                    cv2.line(chk, tuple(int(v) for v in pts[1]), tuple(int(v) for v in seg2), 1.0, 4, cv2.LINE_AA)
                paste(img, chk, cx, y, WHITE, 1.0, 'left')
            kt(item, F_CHK).draw(img, t, cx + 52, y, WHITE, ti + 0.05, None, 'left', 2, 1.0, 3, 0, 0.018, 24)
    return img


def render(i, clips, cards, rng):
    t = i / FPS
    if t < END:
        return render_main(i, clips, cards, rng)
    te = t - END
    old = render_main(i, clips, cards, rng) if te < 0.36 else None
    return endcard(te, old, rng)


def make_audio(out_wav):
    dur = N / FPS
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{SONG_SS:.3f}', '-t', f'{dur:.3f}', '-i',
                          os.path.join(SP, 'mu/song.wav'), '-ar', '48000', '-ac', '2', '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    mus = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
    SR, n = 48000, len(mus)
    z = np.load(BANK)
    ix = json.loads(bytes(z['_index']).decode())
    S = {k: [z[x['n']].astype(np.float64) / 32767 for x in v] for k, v in ix.items()}
    sfx = np.zeros((n, 2))

    def add(cat, k, tm, g):
        s = S[cat][k % len(S[cat])]
        a = max(0, int(tm * SR))
        b = min(n, a + len(s))
        sfx[a:b] += s[:b - a, None] * g

    add('swish', 2, 0.12, 0.38)
    add('air', 0, 0.20, 0.25)
    add('hit', 1, 0.99, 0.36)
    add('ding', 0, 1.03, 0.16)
    add('air', 1, 1.40, 0.24)
    add('impact', 1, T_DROP - 0.01, 0.40)
    for j, (t0, _, _, _) in enumerate(CAPS[1:]):
        add('swish', 3 + j, t0 - 0.04, 0.16)
    add('swish', 5, P - 0.05, 0.35)
    for key, sid, t0, t1, _ in WIN[1:]:
        add('pop', ord(key), t0, 0.30)
    for k in range(len(CHECK)):
        add('tick', 2 + k, P + 0.95 + 0.22 * k, 0.22)
    add('swish', 9, T_SQ - 0.03, 0.30)
    add('hit', 2, T_SQ + 0.55, 0.35)
    add('swish', 10, END - 0.02, 0.32)               # end card: square grows into the call button
    add('air', 2, END + 0.12, 0.26)                  # logo spins in
    add('pop', 1, END + 0.32, 0.34)                  # handset pops
    add('ding', 1, END + 0.88, 0.18)                 # logo lands
    add('swish', 11, END + 0.55, 0.20)               # title
    for k in range(3):
        add('tick', 6 + k, END + 0.95 + 0.16 * k, 0.24)
    add('swish', 12, END + 1.50, 0.20)
    add('pop', 0, END + 2.05, 0.24)
    pk = max(1e-6, np.abs(sfx).max())
    sfx = np.tanh(sfx / pk * 1.2) / np.tanh(1.2) * 0.7
    mix = mus * 0.8 + sfx * 0.55
    tt = np.arange(n) / SR
    mix *= np.clip((dur - tt) / 1.0, 0, 1)[:, None]
    peak = np.abs(mix).max()
    if peak > 0.89:
        mix *= 0.89 / peak
    o = wave.open(out_wav, 'wb')
    o.setnchannels(2); o.setsampwidth(2); o.setframerate(SR)
    o.writeframes((mix * 32767).astype('<i2').tobytes())
    o.close()


def main():
    lst, out = sys.argv[1], sys.argv[2]
    src = dict(l.strip().split(' ', 1) for l in open(lst) if l.strip())
    if out == '--mattes':
        make_mattes(src)
        return
    prep_mattes(src)
    clips = load(src)
    cards = None
    rng = np.random.RandomState(14)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}',
                            '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '14',
                            '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709',
                            '-color_trc', 'bt709', out + '.v.mp4'], stdin=subprocess.PIPE)
    for i in range(N):
        enc.stdin.write(np.clip(render(i, clips, cards, rng) + 0.5, 0, 255).astype(np.uint8).tobytes())
    enc.stdin.close()
    enc.wait()
    make_audio(out + '.wav')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', out + '.v.mp4', '-i', out + '.wav', '-map', '0:v', '-map',
                    '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-t', f'{N / FPS:.4f}', '-movflags',
                    '+faststart', out], check=True)
    ev = {'drop': T_DROP, 'full': FULL_T, 'captions': [c[:4] for c in CAPS], 'windows_from': P,
          'square': T_SQ, 'end': N / FPS}
    json.dump(ev, open(out + '.json', 'w'), indent=1)
    print('done', out, N / FPS)


if __name__ == '__main__':
    main()
