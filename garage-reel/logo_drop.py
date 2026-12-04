"""Logo-drop poster reel: every car brand's badge flies in and lands on that brand's car, in the
grey-poster / red-band look, cut on the beat. Ends on a card with every brand and the garage contact.

python3 logo_drop.py prep    --clips DIR                -> out/logo-drop/shots/*.mp4 (one per shot, 1080x1920@30)
                                                           and the plates covered with 45_plate_cover.py track
python3 logo_drop.py render  --logos DIR --music FILE   -> out/logo-drop/reel.mp4 (+ reel-silent.mp4)
python3 logo_drop.py render ... --preview 3.1 4.2 ...   -> out/logo-drop/sheet.jpg

Arabic only on screen (the garage rule); Latin only for brand names and the garage name.
Plates must never be readable: shots in PLATES are covered at prep and render reads the covered file.
"""
import argparse, math, os, subprocess
from functools import lru_cache
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ADS = os.path.join(ROOT, 'majed-video/video-ad-editor')
BRAND = os.path.join(ADS, 'brand')
CAIRO = os.path.join(ADS, 'motion/fonts/Cairo-VF.ttf')
MONO = '/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Medium.ttf'
WORK = os.path.join(HERE, 'out/logo-drop')
W, H, FPS = 1080, 1920, 30

# beat grid of the music (113.5 BPM, first beat at 0.34 s, from clean.beats())
BEAT0, BEAT = 0.34, 0.52867
DUR = 25.4

INK = (24, 24, 26); MID = (150, 152, 156)
RED = (200, 22, 38); RED_D = (110, 8, 18)
PHONE = '98880043'


def T(k):
    return BEAT0 + k * BEAT


# (name, clip, src_start, speed, beat_from, beat_to)
SHOTS = [
    ('toyota',  'IMG_6422', 0.30, 1.00, 4, 9),
    ('toyota2', 'IMG_6600', 0.50, 1.00, 9, 12),
    ('bmw',     'IMG_5673', 0.10, 0.50, 12, 17),
    ('bmw2',    'IMG_5652', 0.40, 0.50, 17, 20),
    ('merc',    'IMG_6345', 0.00, 0.76, 20, 26),
    ('ford',    'IMG_5780', 0.00, 0.89, 26, 34),
    ('mix1',    'IMG_5444', 0.40, 1.00, 34, 35),
    ('mix2',    'IMG_6375', 0.80, 1.00, 35, 36),
    ('mix3',    'IMG_6855', 0.30, 1.00, 36, 37),
    ('mix4',    'IMG_5444', 2.60, 1.00, 37, 38),
]
INTRO_END, OUTRO_START = 4, 38

# plates: shot -> quads (TL, TR, BR, BL) on its frame 36, in shot pixels, for 45_plate_cover.py track
PLATES = {
    'toyota': ['f36,601,1414,773,1414,773,1476,601,1476'],
    'bmw':    ['f36,584,1361,857,1288,843,1327,585,1397,2.78'],
}

# brand segments: logo, Arabic name, Latin name, the work the footage shows, landing point
# (shot frame, x, y), landed width in px and squash (how flat the surface is seen)
SEGMENTS = [
    dict(key='toyota', shot='toyota', logo='toyota', ar='تويوتا', en='TOYOTA', work='تعديل وتيونق',
         land=(36, 442, 1302), width=190, squash=0.62, beats=(4, 12)),
    dict(key='bmw', shot='bmw', logo='bmw', ar='بي إم دبليو', en='BMW', work='كاربون وتعديل',
         land=(36, 725, 1152), width=150, squash=0.9, beats=(12, 20)),
    dict(key='merc', shot='merc', logo='mercedes', ar='مرسيدس', en='MERCEDES', work='صبغ وتصليح',
         land=(47, 831, 714), width=130, squash=0.82, beats=(20, 26)),
    dict(key='ford', shot='ford', logo='ford', ar='فورد', en='FORD', work='سمكرة وترجيع شواصي',
         land=(54, 560, 880), width=260, squash=0.5, beats=(26, 34)),
]
OUTRO_LOGOS = ['toyota', 'bmw', 'mercedes', 'ford', 'porsche', 'landrover', 'opel']

LOGO_FILES = {  # file in the logos folder, how to cut it out of its background
    'mercedes': ('IMG_0217.jpg', 'global_light'),
    'opel': ('IMG_0270.jpg', 'global_dark'),
    'landrover': ('IMG_0271.jpg', 'flood_light'),
    'toyota': ('IMG_0316.jpg', 'global_dark'),
    'ford': ('IMG_0507.jpg', 'flood_dark'),
    'porsche': ('IMG_5680.png', 'alpha'),
    'bmw': ('IMG_5682.webp', 'flood_light'),
}


def run(cmd):
    subprocess.run(cmd, check=True)


def shot_path(name, covered=True):
    c = os.path.join(WORK, 'shots', name + '-covered.mp4')
    return c if covered and os.path.exists(c) else os.path.join(WORK, 'shots', name + '.mp4')


def nframes(b0, b1):
    return int(round(T(b1) * FPS)) - int(round(T(b0) * FPS))


def prep(a):
    os.makedirs(os.path.join(WORK, 'shots'), exist_ok=True)
    for name, clip, s0, speed, b0, b1 in SHOTS:
        n = nframes(b0, b1)
        vf = ('setpts=(PTS-STARTPTS)/%g,fps=%d,scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,'
              'format=yuv420p' % (speed, FPS, W, H, W, H))
        run(['ffmpeg', '-v', 'error', '-y', '-ss', str(s0), '-i', os.path.join(a.clips, clip + '.mov'), '-an',
             '-vf', vf, '-frames:v', str(n), '-c:v', 'libx264', '-crf', '14', '-preset', 'fast',
             os.path.join(WORK, 'shots', name + '.mp4')])
        print(name, n, 'frames')
    cover = os.path.join(ADS, 'scripts/45_plate_cover.py')
    for name, quads in PLATES.items():
        cmd = ['python3', cover, 'track', shot_path(name, False), os.path.join(WORK, 'shots', name + '-covered.mp4')]
        for q in quads:
            cmd += ['--quad', q]
        run(cmd + ['--debug', os.path.join(WORK, 'shots', name + '-dbg.mp4')])


# ---------------- logos ----------------
def cut_logo(path, mode):
    im = Image.open(path).convert('RGBA')
    if mode == 'alpha':
        rgba = np.array(im)
    else:
        rgb = np.array(im.convert('RGB')).astype(np.int16)
        lum = rgb.mean(axis=2); sat = rgb.max(axis=2) - rgb.min(axis=2)
        bgish = ((lum > 232) if mode.endswith('light') else (lum < 26)) & (sat < 30)
        m = bgish.astype(np.uint8)
        if mode.startswith('flood'):  # background = what touches the border (keeps white/black parts inside)
            _, lab = cv2.connectedComponents(m, connectivity=4)
            border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
            bg = np.isin(lab, list(border))
        else:  # every large background-coloured area, also inside rings; small highlights stay solid
            _, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=4)
            keep = stats[:, cv2.CC_STAT_AREA] > 0.004 * m.size
            keep[0] = False
            bg = keep[lab]
        alpha = np.where(bg, 0, 255).astype(np.uint8)
        alpha = cv2.GaussianBlur(cv2.erode(alpha, np.ones((2, 2), np.uint8)), (0, 0), 0.8)
        rgba = np.dstack([rgb.astype(np.uint8), alpha])
    ys, xs = np.where(rgba[:, :, 3] > 20)
    return rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def load_logos(folder):
    out = {}
    for k, (f, mode) in LOGO_FILES.items():
        rgba = cut_logo(os.path.join(folder, f), mode)
        if k == 'landrover':  # the file has the RANGE ROVER wordmark and the oval: keep the oval (right part)
            cols = np.where(rgba[:, :, 3].max(axis=0) > 20)[0]
            gaps = np.where(np.diff(cols) > 8)[0]
            if len(gaps):
                rgba = rgba[:, cols[gaps[-1] + 1]:]
                ys = np.where(rgba[:, :, 3].max(axis=1) > 20)[0]
                rgba = rgba[ys.min():ys.max() + 1]
        h, w = rgba.shape[:2]
        s = max(1.0, 900 / max(w, h))  # upscale small sources so the big fly-in stays clean
        if s > 1:
            rgba = cv2.resize(rgba, (int(w * s), int(h * s)), interpolation=cv2.INTER_CUBIC)
        out[k] = rgba
        Image.fromarray(rgba).save(os.path.join(WORK, 'logo-%s.png' % k))
    return out


# ---------------- tracking ----------------
def track_shot(frames, ref, roi):
    """Homographies H[i]: frame `ref` -> frame i, from features inside roi (x0,y0,x1,y1) of the ref frame."""
    g = [cv2.cvtColor(f, cv2.COLOR_RGB2GRAY) for f in frames]
    n = len(g)
    Hs = [None] * n
    Hs[ref] = np.eye(3)
    mask = np.zeros_like(g[ref]); x0, y0, x1, y1 = roi; mask[y0:y1, x0:x1] = 255
    p_ref = cv2.goodFeaturesToTrack(g[ref], 400, 0.01, 8, mask=mask)
    for step in (1, -1):
        pts_ref = p_ref.copy(); cur = p_ref.copy(); i = ref
        while 0 <= i + step < n:
            j = i + step
            nxt, st, _ = cv2.calcOpticalFlowPyrLK(g[i], g[j], cur, None, winSize=(31, 31), maxLevel=4)
            ok = st.ravel() == 1
            pts_ref, cur = pts_ref[ok], nxt[ok]
            Hs[j] = Hs[i]
            if len(cur) >= 8:
                Hm, inl = cv2.findHomography(pts_ref, cur, cv2.RANSAC, 4.0)
                if Hm is not None:
                    Hs[j] = Hm
                    keep = inl.ravel() == 1
                    if keep.sum() >= 8:
                        pts_ref, cur = pts_ref[keep], cur[keep]
            i = j
    return Hs


def apply_h(Hm, pts):
    p = np.hstack([np.asarray(pts, np.float64), np.ones((len(pts), 1))]) @ Hm.T
    return p[:, :2] / p[:, 2:3]


# ---------------- drawing helpers ----------------
@lru_cache(maxsize=64)
def font(path, size, weight=None):
    f = ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
    if weight:
        f.set_variation_by_name(weight)
    return f


def eo(x):
    x = min(max(x, 0.0), 1.0); return 1 - (1 - x) ** 3


def ei(x):
    x = min(max(x, 0.0), 1.0); return x ** 3


def eio(x):
    x = min(max(x, 0.0), 1.0); return 3 * x * x - 2 * x ** 3


def ar_text(d, xy, text, size, weight='Bold', fill=INK, anchor='ra', alpha=255):
    d.text(xy, text, font=font(CAIRO, size, weight), fill=fill + (alpha,), anchor=anchor, direction='rtl')


def latin(d, xy, text, size, fill, anchor='la', path=CAIRO, weight='Black'):
    d.text(xy, text, font=font(path, size, weight if path == CAIRO else None), fill=fill, anchor=anchor)


K = 0.26  # band slant: x shift per px going up


def band_poly(xb, width, y0=-40, y1=H + 40, shift=0.0):
    """Slanted band, centre at xb on the bottom edge; shift slides it along its own axis."""
    dx, dy = K * shift, -shift
    def xc(y):
        return xb + K * (H - y)
    return [(xc(y0) - width / 2 + dx, y0 + dy), (xc(y0) + width / 2 + dx, y0 + dy),
            (xc(y1) + width / 2 + dx, y1 + dy), (xc(y1) - width / 2 + dx, y1 + dy)]


@lru_cache(maxsize=1)
def red_gradient():
    grad = np.zeros((H, W, 4), np.uint8)
    yy = np.linspace(0, 1, H)[:, None]
    mid = np.clip(1 - np.abs(yy - 0.42) * 1.7, 0, 1)
    for c, (lo, hi) in enumerate(zip(RED_D, RED)):
        grad[:, :, c] = np.repeat((lo + (hi - lo) * mid).astype(np.uint8), W, axis=1)
    grad[:, :, 3] = 255
    return Image.fromarray(grad)


def red_band_layer(polys_alpha):
    """Red bands with the poster gradient (dark at the ends, bright in the middle)."""
    m = Image.new('L', (W, H)); md = ImageDraw.Draw(m)
    for poly, al in polys_alpha:
        md.polygon(poly, fill=int(255 * al))
    lay = Image.new('RGBA', (W, H))
    lay.paste(red_gradient(), (0, 0), m)
    return lay


@lru_cache(maxsize=1)
def grey_bg():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W * 0.5) / W) ** 2 + ((yy - H * 0.45) / H) ** 2)
    v = 238 - 40 * r ** 1.6 + 6 * np.clip((yy - H * 0.68) / (H * 0.32), 0, 1)
    return Image.fromarray(np.dstack([v, v, v * 0.995]).clip(0, 255).astype(np.uint8)).convert('RGBA')


@lru_cache(maxsize=1)
def poster_fades():
    """Grey poster frame over the footage: top for the title, bottom for the work sheet."""
    yy = np.arange(H, dtype=np.float32)[:, None]
    a = np.maximum(np.clip((560 - yy) / 260, 0, 1) ** 1.2, np.clip((yy - 1440) / 240, 0, 1) ** 1.3)
    a = np.repeat(a, W, axis=1)
    return Image.fromarray(np.dstack([np.full((H, W), 236, np.uint8)] * 3 + [(a * 245).astype(np.uint8)]))


@lru_cache(maxsize=4)
def garage_logo(width):
    """The garage logo on a dark rounded plate: its lettering is white and vanishes on the grey poster."""
    im = Image.open(os.path.join(BRAND, 'logo-wide.png')).convert('RGBA')
    im = im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)
    px, py = int(width * 0.07), int(width * 0.05)
    plate = Image.new('RGBA', (im.width + 2 * px, im.height + 2 * py))
    ImageDraw.Draw(plate).rounded_rectangle((0, 0, plate.width - 1, plate.height - 1), int(width * 0.06),
                                            fill=INK + (240,))
    plate.alpha_composite(im, (px, py))
    return plate


# ---------------- logo flight ----------------
def warp_logo(logo, quad, blur=0.0, back=False, bright=1.0):
    """Warp an RGBA logo onto quad (TL, TR, BR, BL) in frame pixels -> (RGBA array, (x, y)) or None."""
    h, w = logo.shape[:2]
    q = np.float32(quad)
    x0, y0 = np.floor(q.min(axis=0)).astype(int) - 4
    x1, y1 = np.ceil(q.max(axis=0)).astype(int) + 4
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if x1 <= x0 or y1 <= y0:
        return None
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), q - np.float32([x0, y0]))
    img = logo
    if back:  # the badge's back face: mirrored and dark, like the reverse of a metal badge
        img = logo[:, ::-1].copy()
        img[:, :, :3] = (img[:, :, :3] * 0.25 + 30).astype(np.uint8)
    out = cv2.warpPerspective(img, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    if bright != 1.0:
        out[:, :, :3] = np.clip(out[:, :, :3].astype(np.float32) * bright, 0, 255).astype(np.uint8)
    if blur > 0.6:
        out = cv2.GaussianBlur(out, (0, 0), blur)
    return out, (x0, y0)


def rect_quad(cx, cy, w, h, ang_y=0.0, ang_z=0.0, persp=0.0):
    """Screen quad of a w x h card turned ang_y around its vertical axis (3D look) and ang_z in plane."""
    c, s = math.cos(ang_y), math.sin(ang_y)
    hw = w / 2 * abs(c)
    lh = h / 2 * (1 + persp * s); rh = h / 2 * (1 - persp * s)  # near edge grows, far edge shrinks
    pts = np.array([[-hw, -lh], [hw, -rh], [hw, rh], [-hw, lh]], np.float64)
    cz, sz = math.cos(ang_z), math.sin(ang_z)
    return pts @ np.array([[cz, -sz], [sz, cz]]).T + np.array([cx, cy])


def paste(img, r):
    if r:
        arr, (x, y) = r
        img.alpha_composite(Image.fromarray(arr), (x, y))


# ---------------- render ----------------
class Shot:
    def __init__(self, name, b0, b1):
        self.name, self.b0, self.b1 = name, b0, b1
        self.f0 = int(round(T(b0) * FPS))
        self.n = nframes(b0, b1)
        self.frames = None

    def load(self):
        if self.frames is None:
            raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', shot_path(self.name), '-f', 'rawvideo',
                                  '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
            arr = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
            self.frames = [arr[min(i, len(arr) - 1)] for i in range(self.n)]
        return self.frames

    def drop(self):
        self.frames = None


def render(a):
    os.makedirs(WORK, exist_ok=True)
    logos = load_logos(a.logos)
    shots = {s[0]: Shot(s[0], s[4], s[5]) for s in SHOTS}

    # track each landing shot so the badge stays stuck to the car after it lands
    for seg in SEGMENTS:
        fr = shots[seg['shot']].load()
        ref, lx, ly = seg['land']
        r = 260
        seg['H'] = track_shot(fr, ref, (max(lx - r, 0), max(ly - r, 0), min(lx + r, W), min(ly + r, H)))
        lg = logos[seg['logo']]
        seg['quad_ref'] = rect_quad(lx, ly, seg['width'], seg['width'] * lg.shape[0] / lg.shape[1] * seg['squash'])
        shots[seg['shot']].drop()

    static = {}

    def seg_overlay(seg, idx, nseg):
        if seg['key'] in static:
            return static[seg['key']]
        lay = Image.new('RGBA', (W, H))
        lay.alpha_composite(poster_fades())
        d = ImageDraw.Draw(lay)
        latin(d, (1000, 246), '%02d / %02d' % (idx + 1, nseg), 30, MID, anchor='ra', path=MONO)
        ar_text(d, (1004, 270), seg['ar'], 118, 'Black', INK, anchor='ra')
        ar_text(d, (1004, 440), seg['work'], 46, 'Bold', RED, anchor='ra')
        d.rectangle((880, 520, 1000, 526), fill=RED); d.rectangle((840, 520, 872, 526), fill=MID)
        lay.alpha_composite(garage_logo(220), (50, 230))
        # work sheet in a HUD frame, bottom left
        bx0, by0, bx1, by1 = 70, 1560, 640, 1748
        L = 26
        for (x, y, sx, sy) in [(bx0, by0, 1, 1), (bx1, by0, -1, 1), (bx1, by1, -1, -1), (bx0, by1, 1, -1)]:
            d.line([(x, y), (x + sx * L, y)], fill=INK, width=3); d.line([(x, y), (x, y + sy * L)], fill=INK, width=3)
        ar_text(d, (bx1 - 24, by0 + 14), 'ورقة الشغل', 30, 'Black', INK, anchor='ra')
        rows = [('الوكالة', seg['ar']), ('الشغل', seg['work']), ('المكان', 'المعبيلة الصناعية')]
        for i, (k_, v_) in enumerate(rows):
            y = by0 + 64 + i * 38
            ar_text(d, (bx1 - 24, y), k_, 26, 'SemiBold', MID, anchor='ra')
            ar_text(d, (bx0 + 24, y), v_, 26, 'Bold', INK, anchor='la')
            d.line([(bx0 + 24, y + 35), (bx1 - 24, y + 35)], fill=(0, 0, 0, 40), width=1)
        static[seg['key']] = lay
        return lay

    @lru_cache(maxsize=8)
    def vertical_word(word):
        f = font(CAIRO, 230, 'Black')
        bb = f.getbbox(word)
        im = Image.new('RGBA', (bb[2] + 40, bb[3] + 40))
        ImageDraw.Draw(im).text((20, 20), word, font=f, fill=(255, 255, 255, 40), stroke_width=3,
                                stroke_fill=(255, 255, 255, 160))
        return im.rotate(90, expand=True)

    @lru_cache(maxsize=1)
    def side_bands():
        return red_band_layer([(band_poly(-120, 170), 0.92), (band_poly(110, 30), 0.85)])

    @lru_cache(maxsize=1)
    def montage_overlay():
        lay = Image.new('RGBA', (W, H)); lay.alpha_composite(poster_fades()); d = ImageDraw.Draw(lay)
        ar_text(d, (1004, 270), 'وأي سيارة ثانية', 104, 'Black', INK, anchor='ra')
        ar_text(d, (1004, 420), 'من الصدام للشاصي', 46, 'Bold', RED, anchor='ra')
        lay.alpha_composite(garage_logo(220), (50, 230))
        return lay

    seg_by_beat = {}
    for i, seg in enumerate(SEGMENTS):
        for b in range(*seg['beats']):
            seg_by_beat[b] = (i, seg)

    def beat_of(t):
        return int(math.floor((t - BEAT0) / BEAT + 1e-6))

    cut_times = [T(b) for b in sorted({s[4] for s in SHOTS} | {OUTRO_START})]

    def wipe(img, t):
        """A red band sweeps across every cut, left to right in 0.3 s."""
        for c in cut_times:
            u = (t - (c - 0.15)) / 0.3
            if 0 <= u <= 1:
                x = -700 + u * (W + 1400)
                img.alpha_composite(red_band_layer([(band_poly(x, 520), 1.0), (band_poly(x - 330, 60), 0.85),
                                                    (band_poly(x + 330, 24), 0.85)]))
        return img

    def logo_on(img, seg, si, t):
        """Badge flight on beats 1..3 of the segment, landing on beat 3, then stuck to the car."""
        lg = logos[seg['logo']]
        b0 = seg['beats'][0]
        t_start, t_land = T(b0 + 1), T(b0 + 3)
        if t < t_start:
            return img
        landed = apply_h(seg['H'][si], seg['quad_ref'])
        if t >= t_land:
            u = t - t_land
            pop = 1 + 0.12 * math.exp(-u * 14) * math.cos(u * 40)
            c = landed.mean(axis=0)
            r = warp_logo(lg, (landed - c) * pop + c)
            if r:
                arr, (x, y) = r
                L = Image.fromarray(arr)
                sh = Image.new('RGBA', L.size, (0, 0, 0, 0))
                sh.putalpha(L.getchannel('A').point(lambda v: int(v * 0.5)))
                img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)), (x + 3, y + 7))
                img.alpha_composite(L, (x, y))
                if u < 0.45:  # shine sweep right after landing
                    hh, ww = arr.shape[:2]
                    xs = np.arange(ww)[None, :] + np.arange(hh)[:, None] * 0.5
                    pos = -0.3 * ww + (u / 0.45) * 1.8 * ww
                    s = np.clip(1 - np.abs(xs - pos) / (0.12 * ww), 0, 1)
                    sw = np.zeros_like(arr); sw[:, :, :3] = 255
                    sw[:, :, 3] = (s * arr[:, :, 3] * 0.75).astype(np.uint8)
                    img.alpha_composite(Image.fromarray(sw), (x, y))
            if u < 0.35:  # flash ring on impact
                rad = 40 + u * 520; al = int(200 * (1 - u / 0.35))
                ring = Image.new('RGBA', (W, H))
                ImageDraw.Draw(ring).ellipse((c[0] - rad, c[1] - rad * 0.6, c[0] + rad, c[1] + rad * 0.6),
                                             outline=(255, 255, 255, al), width=6)
                img.alpha_composite(ring)
            return img
        # in flight: huge and out of focus in front of the lens, spinning, curving down onto the car
        p = (t - t_start) / (t_land - t_start)
        e = ei(p) * 0.35 + eio(p) * 0.65
        start_c = np.array([W * 0.52, H * 0.40]); cpt = np.array([W * 0.70, H * 0.30])
        end_c = landed.mean(axis=0)
        c = (1 - e) ** 2 * start_c + 2 * (1 - e) * e * cpt + e ** 2 * end_c
        lw_end = 0.5 * (np.linalg.norm(landed[1] - landed[0]) + np.linalg.norm(landed[2] - landed[3]))
        lw = 1150 * (lw_end / 1150) ** e
        aspect = lg.shape[0] / lg.shape[1]
        squash = 1 + (seg['squash'] - 1) * eio((p - 0.5) / 0.5)
        ang = (1 - eo(p)) * math.pi * 2.25
        q = rect_quad(c[0], c[1], lw, lw * aspect * squash, ang_y=ang, ang_z=(1 - eo(p)) * 0.35, persp=0.25)
        if p > 0.8:  # last stretch: settle into the tracked, perspective-correct landed quad
            k = eio((p - 0.8) / 0.2); q = q * (1 - k) + landed * k
        blur = 14 * (1 - eo(p * 1.4)) + 3 * abs(math.sin(ang)) * (1 - p)
        paste(img, warp_logo(lg, q, blur=blur, back=math.cos(ang) < 0, bright=1.0 + 0.25 * abs(math.sin(ang * 0.5))))
        return img

    def intro(t):
        img = grey_bg().copy()
        s1 = (1 - eo(t / 0.7)) * 2200; s2 = (1 - eo((t - 0.12) / 0.7)) * -2200
        img.alpha_composite(red_band_layer([(band_poly(-90, 230, shift=s1), 1.0), (band_poly(160, 56, shift=s2), 0.9),
                                            (band_poly(250, 12, shift=s2), 0.8)]))
        d = ImageDraw.Draw(img)
        a1 = int(255 * eo((t - 0.25) / 0.4))
        latin(d, (1000, 250), 'MOOSA MOHSIN TRD GARAGE', 28, MID + (a1,), anchor='ra', path=MONO)
        a2 = int(255 * eo((t - 0.45) / 0.4)); dy = int(30 * (1 - eo((t - 0.45) / 0.4)))
        ar_text(d, (1004, 290 + dy), 'كل الوكالات', 128, 'Black', INK, anchor='ra', alpha=a2)
        a3 = int(255 * eo((t - 0.7) / 0.4))
        ar_text(d, (1004, 462), 'ورشة وحدة تعرف سيارتك', 50, 'Bold', RED, anchor='ra', alpha=a3)
        d.rectangle((880, 548, 1000, 554), fill=RED + (a3,)); d.rectangle((840, 548, 872, 554), fill=MID + (a3,))
        if t > 0.55:  # the garage logo spins in like the badges
            p = eo((t - 0.55) / 1.1)
            gl = np.array(garage_logo(720))
            ang = (1 - p) * math.pi * 1.5
            q = rect_quad(W / 2, 1120 + 120 * (1 - p), gl.shape[1] * (0.6 + 0.4 * p), gl.shape[0] * (0.6 + 0.4 * p),
                          ang_y=ang, persp=0.25)
            paste(img, warp_logo(gl, q, blur=10 * (1 - p), back=math.cos(ang) < 0))
        ar_text(d, (W // 2, 1560), 'تصليح · صبغ · ترجيع شواصي', 40, 'Bold', INK, anchor='ma',
                alpha=int(255 * eo((t - 1.3) / 0.4)))
        return img

    def outro(t):
        img = grey_bg().copy()
        u = t - T(OUTRO_START)
        img.alpha_composite(red_band_layer([(band_poly(-110, 150, shift=(1 - eo(u / 0.6)) * 2200), 1.0),
                                            (band_poly(60, 26, shift=(1 - eo((u - 0.1) / 0.6)) * -2200), 0.9)]))
        d = ImageDraw.Draw(img)
        a = int(255 * eo(u / 0.4))
        latin(d, (1000, 250), 'MOOSA MOHSIN TRD GARAGE', 28, MID + (a,), anchor='ra', path=MONO)
        ar_text(d, (1004, 290), 'نشتغل على', 70, 'Bold', INK, anchor='ra', alpha=a)
        ar_text(d, (1004, 370), 'كل الوكالات', 128, 'Black', INK, anchor='ra', alpha=int(255 * eo((u - 0.15) / 0.4)))
        cells = [(250, 760), (540, 760), (830, 760), (250, 1000), (540, 1000), (830, 1000), (540, 1240)]
        for i, k in enumerate(OUTRO_LOGOS):  # one badge every half beat, each spinning in on a white card
            p = eo((u - 0.35 - i * BEAT / 2) / 0.45)
            if p <= 0:
                continue
            lg = logos[k]; sc = 190 / max(lg.shape[:2])
            cx, cy = cells[i]
            card = Image.new('RGBA', (W, H))
            ImageDraw.Draw(card).rounded_rectangle((cx - 128, cy - 108, cx + 128, cy + 108), 22,
                                                   fill=(255, 255, 255, int(210 * p)))
            img.alpha_composite(card)
            ang = (1 - p) * math.pi
            q = rect_quad(cx, cy + 40 * (1 - p), lg.shape[1] * sc * (0.5 + 0.5 * p), lg.shape[0] * sc * (0.5 + 0.5 * p),
                          ang_y=ang, persp=0.2)
            paste(img, warp_logo(lg, q, blur=6 * (1 - p), back=math.cos(ang) < 0))
        p = eo((u - 2.4) / 0.6)
        if p > 0:  # garage logo and contact on the last bars
            gl = garage_logo(480)
            g2 = gl.copy(); g2.putalpha(gl.getchannel('A').point(lambda v: int(v * p)))
            img.alpha_composite(g2, ((W - gl.width) // 2, 1360 + int(40 * (1 - p))))
            ar_text(d, (W // 2, 1650), 'واتساب واتصال  %s' % PHONE, 46, 'Black', RED, anchor='ma', alpha=int(255 * p))
            ar_text(d, (W // 2, 1720), 'المعبيلة الصناعية · مسقط', 34, 'Bold', INK, anchor='ma', alpha=int(255 * p))
        hit = 24.02  # white flash on the song's last hit
        if hit <= t < hit + 0.25:
            img.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, int(150 * (1 - (t - hit) / 0.25)))))
        return img

    def footage(fi):
        for s in shots.values():
            if s.f0 <= fi < s.f0 + s.n:
                return s, fi - s.f0
        raise ValueError(fi)

    def frame_at(fi):
        t = fi / FPS
        b = beat_of(t)
        if b < INTRO_END:
            img = intro(t)
        elif b >= OUTRO_START:
            img = outro(t)
        else:
            s, si = footage(fi)
            img = Image.fromarray(s.load()[si]).convert('RGBA')
            if b in seg_by_beat:
                i, seg = seg_by_beat[b]
                if s.name == seg['shot']:
                    img = logo_on(img, seg, si, t)
                else:  # second shot of the brand: slow push-in
                    z = 1 + 0.05 * si / max(s.n - 1, 1); cw, ch = W / z, H / z
                    img = img.resize((W, H), Image.BILINEAR, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
                img.alpha_composite(side_bands())
                vw = vertical_word(seg['en'])
                img.alpha_composite(vw, (34, 1260 - vw.height))
                img.alpha_composite(seg_overlay(seg, i, len(SEGMENTS)))
            else:  # closing montage: punched in, which also keeps a background car's tag out of the corner
                z = 1.12 + 0.04 * si / max(s.n - 1, 1); cw, ch = W / z, H / z
                img = img.resize((W, H), Image.BILINEAR, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
                img.alpha_composite(side_bands())
                img.alpha_composite(montage_overlay())
            for other in shots.values():  # keep memory low: only the shot on screen stays decoded
                if other is not s:
                    other.drop()
        return wipe(img, t).convert('RGB')

    if a.preview:
        ims = [frame_at(int(round(float(x) * FPS))).resize((360, 640)) for x in a.preview]
        cols = min(len(ims), 6); rows = (len(ims) + cols - 1) // cols
        sheet = Image.new('RGB', (cols * 360, rows * 640))
        for i, im in enumerate(ims):
            sheet.paste(im, ((i % cols) * 360, (i // cols) * 640))
        sheet.save(os.path.join(WORK, 'sheet.jpg')); print(os.path.join(WORK, 'sheet.jpg'))
        return

    total = int(round(DUR * FPS))
    silent = os.path.join(WORK, 'reel-silent.mp4')
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                            '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '16', '-preset', 'medium',
                            '-pix_fmt', 'yuv420p', '-movflags', '+faststart', silent], stdin=subprocess.PIPE)
    for fi in range(total):
        enc.stdin.write(np.asarray(frame_at(fi)).tobytes())
        if fi % 60 == 0:
            print('frame', fi, '/', total, flush=True)
    enc.stdin.close(); enc.wait()
    out = os.path.join(WORK, 'reel.mp4')
    run(['ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', a.music, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
         '-af', 'afade=t=out:st=%g:d=0.6' % (DUR - 0.6), '-c:a', 'aac', '-b:a', '256k', '-shortest', out])
    print(out)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['prep', 'render'])
    ap.add_argument('--clips'); ap.add_argument('--logos'); ap.add_argument('--music')
    ap.add_argument('--preview', nargs='*')
    a = ap.parse_args()
    prep(a) if a.cmd == 'prep' else render(a)
