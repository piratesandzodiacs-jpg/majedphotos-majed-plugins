"""Logo-drop poster reel: every car brand's badge flies in, reaches that brand's car and vanishes into its
real badge, in the grey-poster / red-band look, cut on the beat. The garage logo is a turning 3D sticker.
Ends on three pages: every brand, the oils (Motul, Amsoil), then the numbers and working hours.

python3 logo_drop.py prep    --clips DIR                -> out/logo-drop/shots/*.mp4 (one per shot, 1080x1920@30)
                                                           and the plates covered with 45_plate_cover.py track
python3 logo_drop.py render  --logos DIR --oils DIR --music FILE -> out/logo-drop/reel.mp4 (+ reel-silent.mp4)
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
# the song is 27.7 s; beats 20..36 loop seamlessly (closest spectra on the grid), so they play LOOPS
# extra times: every beat after the jump keeps the same grid and the song's last hit moves by 16 beats a loop
LOOP = (20, 36); LOOPS = 2
HIT = 24.02 + LOOPS * 16 * BEAT        # white flash on the song's last hit
DUR = 43.0

INK = (24, 24, 26); MID = (150, 152, 156)
RED = (200, 22, 38); RED_D = (110, 8, 18)
PHONES = ['98880043', '94980880', '24455888']


def T(k):
    return BEAT0 + k * BEAT


# (name, clip, src_start, speed, beat_from, beat_to)
SHOTS = [
    ('toyota',  'IMG_6422', 0.30, 1.00, 4, 9),
    ('toyota2', 'IMG_6600', 0.50, 1.00, 9, 11),
    ('bmw',     'IMG_5673', 0.10, 0.50, 11, 16),
    ('bmw2',    'IMG_5652', 0.40, 0.50, 16, 18),
    ('bmw3',    'IMG_6813', 0.20, 1.00, 18, 20),
    ('merc',    'IMG_6345', 0.00, 0.76, 20, 25),
    ('ford',    'IMG_5780', 0.00, 0.89, 25, 31),
    ('lexus',   'IMG_6833', 0.30, 0.80, 31, 34),
    ('lexus2',  'IMG_6834', 0.10, 1.00, 34, 36),
    ('suzuki',  'IMG_6822', 0.20, 1.00, 36, 38),
    ('suzuki2', 'IMG_6824', 0.10, 1.00, 38, 40),
    ('suzuki3', 'IMG_6825', 0.00, 1.00, 40, 41),
    ('paint',   'IMG_6826', 0.20, 1.00, 41, 42),
    ('paint2',  'IMG_6827', 0.20, 1.00, 42, 43),
    ('paint3',  'IMG_6828', 0.20, 1.00, 43, 44),
    ('paint4',  'IMG_6817', 0.30, 1.00, 44, 46),
    ('mix1',    'IMG_6815', 0.20, 1.00, 46, 47),
    ('mix2',    'IMG_6818', 0.20, 1.00, 47, 48),
    ('mix3',    'IMG_6819', 0.20, 1.00, 48, 49),
    ('mix4',    'IMG_6816', 0.30, 1.00, 49, 50),
    ('mix5',    'IMG_6829', 0.20, 1.00, 50, 51),
    ('mix6',    'IMG_5444', 0.40, 1.00, 51, 52),
    ('mix7',    'IMG_6375', 0.80, 1.00, 52, 53),
    ('mix8',    'IMG_6835', 0.20, 1.00, 53, 54),
    ('mix9',    'IMG_6855', 0.30, 1.00, 54, 55),
    ('mix10',   'IMG_6836', 0.30, 1.00, 55, 56),
]
INTRO_END, MONTAGE_START = 4, 46
# closing pages: every brand, the oils, then numbers and hours
PAGES = [('brands', 56), ('oils', 64), ('contact', 72)]
OUTRO_START = PAGES[0][1]

# plates: shot -> quads (TL, TR, BR, BL) on frame fN of the shot, in shot pixels, for 45_plate_cover.py track
PLATES = {
    'toyota': ['f36,601,1414,773,1414,773,1476,601,1476'],
    'bmw':    ['f36,584,1361,857,1288,843,1327,585,1397,2.78'],
    'bmw3':   ['f10,255,1110,587,1155,587,1232,255,1187,4.3'],      # plate and the dealer frame under it
    'lexus':  ['f10,972,740,1062,726,1062,772,976,783,4.7'],         # the black car parked behind
    'lexus2': ['f10,870,782,917,797,916,845,870,827,4.7'],           # the pickup on the right
    'suzuki': ['f10,367,1272,660,1300,659,1370,366,1332,4.6'],
}

# brand segments: logo, Arabic name, Latin name, the work the footage shows, and where the badge flies to
# (shot frame, x, y) with its width in px and squash (how flat the surface is seen). No logo -> no flight.
SEGMENTS = [
    dict(key='toyota', shot='toyota', logo='toyota', ar='تويوتا', en='TOYOTA', work='تعديل وتيونق',
         land=(36, 442, 1302), width=190, squash=0.62, beats=(4, 11)),
    dict(key='bmw', shot='bmw', logo='bmw', ar='بي إم دبليو', en='BMW', work='كاربون وتعديل',
         land=(36, 725, 1152), width=150, squash=0.9, beats=(11, 20)),
    dict(key='merc', shot='merc', logo='mercedes', ar='مرسيدس', en='MERCEDES', work='صبغ وتصليح',
         land=(47, 831, 714), width=130, squash=0.82, beats=(20, 25)),
    dict(key='ford', shot='ford', logo='ford', ar='فورد', en='FORD', work='سمكرة وترجيع شواصي',
         land=(54, 560, 880), width=260, squash=0.5, beats=(25, 31)),
    dict(key='lexus', shot='lexus', logo=None, ar='لكزس', en='LEXUS', work='سمكرة وصبغ', beats=(31, 36)),
    dict(key='suzuki', shot='suzuki', logo=None, ar='سوزوكي جيمني', en='SUZUKI', work='تعديل وإكسسوارات',
         beats=(36, 41)),
    dict(key='paint', shot='paint', logo=None, ar='قسم الصبغ', en=None, work='تجهيز وصبغ بالفرن',
         beats=(41, 46), row0=('القسم', 'الصبغ')),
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
# oils page: cut-outs (no background) in the --oils folder
OIL_FILES = ['motul_logo', 'motul_bottles', 'amsoil_logo', 'amsoil_bottles']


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
    d.text(xy, text, font=font(path, size, weight if path == CAIRO else None), fill=fill, anchor=anchor, direction='ltr')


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


@lru_cache(maxsize=8)
def garage_sticker(width):
    """The garage logo (dark lettering, from the logo-3d file) die-cut as a sticker: a white border round it.
    Returns (front, edge): the printed face and the flat silhouette used for its thickness."""
    im = Image.open(os.path.join(BRAND, 'logo-3d.png')).convert('RGBA')
    inner = int(width * 0.92)
    im = im.resize((inner, int(im.height * inner / im.width)), Image.LANCZOS)
    pad = (width - inner) // 2 + 4
    a = np.zeros((im.height + 2 * pad, im.width + 2 * pad), np.uint8)
    a[pad:pad + im.height, pad:pad + im.width] = np.array(im.getchannel('A'))
    r = max(4, int(width * 0.04))
    pad += r  # room for the wider border
    a = np.pad(a, r)
    cut = cv2.dilate((a > 60).astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
    cut = cv2.morphologyEx(cut, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (6 * r + 1, 6 * r + 1)))
    # round off the spikes (flag tips): blur, then cut again at half, so the outline is one smooth curve
    cut = (cv2.GaussianBlur(cut, (0, 0), r * 0.9) > 140).astype(np.uint8) * 255
    cut = cv2.GaussianBlur(cut, (0, 0), 1.0)
    front = Image.new('RGBA', (a.shape[1], a.shape[0]), (252, 252, 250, 0))
    front.putalpha(Image.fromarray(cut))
    front.alpha_composite(im, (pad, pad))
    edge = np.zeros((a.shape[0], a.shape[1], 4), np.uint8)
    edge[:, :, :3] = (168, 168, 172); edge[:, :, 3] = cut
    return np.array(front), edge


def draw_sticker(img, cx, cy, width, ang_y=0.0, ang_z=0.0, alpha=1.0, blur=0.0, depth=None):
    """3D sticker: the face over a few stacked layers of its edge (its thickness), turned ang_y, with a glint."""
    front, edge = garage_sticker(int(width))
    h, w = front.shape[:2]
    depth = depth if depth is not None else width * 0.028
    n = 7
    for i in range(n, 0, -1):  # thickness: the far layers sit behind, shifted the way the face turns away
        k = i / n
        q = rect_quad(cx - math.sin(ang_y) * depth * k, cy + depth * 0.35 * k, w, h, ang_y=ang_y, ang_z=ang_z, persp=0.18)
        e = edge.copy(); e[:, :, :3] = (np.array([168, 168, 172]) * (1 - 0.35 * k)).astype(np.uint8)
        if alpha < 1:
            e[:, :, 3] = (e[:, :, 3] * alpha).astype(np.uint8)
        paste(img, warp_logo(e, q, blur=blur))
    f = front.copy()
    # glint: a soft light band that slides across the face as it turns
    xs = np.arange(w)[None, :] + np.arange(h)[:, None] * 0.6
    pos = (0.5 + 0.9 * math.sin(ang_y)) * w
    gl = np.clip(1 - np.abs(xs - pos) / (0.10 * w), 0, 1) * 0.55
    f[:, :, :3] = np.clip(f[:, :, :3] + gl[:, :, None] * (255 - f[:, :, :3]), 0, 255).astype(np.uint8)
    if alpha < 1:
        f[:, :, 3] = (f[:, :, 3] * alpha).astype(np.uint8)
    paste(img, warp_logo(f, rect_quad(cx, cy, w, h, ang_y=ang_y, ang_z=ang_z, persp=0.18), blur=blur))


def badge_drop(s):
    """A badge dropped onto the page, for s in 0..1 of its fall: (y offset, tilt). Falls under gravity,
    lands, one small bounce, then rests."""
    if s < 0.45:
        k = s / 0.45
        return -150 * (1 - k * k), 0.10 * (1 - k)
    if s < 0.72:
        return -22 * math.sin(math.pi * (s - 0.45) / 0.27), -0.03 * math.sin(math.pi * (s - 0.45) / 0.27)
    if s < 0.88:
        return -5 * math.sin(math.pi * (s - 0.72) / 0.16), 0.0
    return 0.0, 0.0


def sway(t, amp=0.32, period=3.2):
    """The sticker's slow turn back and forth."""
    return amp * math.sin(2 * math.pi * t / period)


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


def build_music(src, out):
    """The song with beats LOOP[0]..LOOP[1] played LOOPS more times; joins are 12 ms crossfades on the grid."""
    sr = 48000
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-ac', '2', '-ar', str(sr), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, 2)
    s0, s1 = int(T(LOOP[0]) * sr), int(T(LOOP[1]) * sr)
    parts = [x[:s1]] + [x[s0:s1]] * LOOPS + [x[s0:]]
    xf = int(0.012 * sr); ramp = np.linspace(0, 1, xf)[:, None]
    y = parts[0]
    for p in parts[1:]:
        y = np.concatenate([y[:-xf], y[-xf:] * (1 - ramp) + p[:xf] * ramp, p[xf:]])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(sr), '-ac', '2', '-i', '-', out],
                   input=y.astype(np.float32).tobytes(), check=True)
    return out


def render(a):
    os.makedirs(WORK, exist_ok=True)
    logos = load_logos(a.logos)
    oils = {k: np.array(Image.open(os.path.join(a.oils, k + '.png')).convert('RGBA')) for k in OIL_FILES}
    shots = {s[0]: Shot(s[0], s[4], s[5]) for s in SHOTS}

    # track each flight shot so the badge reaches the car's own badge wherever the camera goes
    for seg in SEGMENTS:
        if not seg['logo']:
            continue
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
        ar_text(d, (1004, 270), seg['ar'], 118 if len(seg['ar']) < 10 else 100, 'Black', INK, anchor='ra')
        ar_text(d, (1004, 440), seg['work'], 46, 'Bold', RED, anchor='ra')
        d.rectangle((880, 520, 1000, 526), fill=RED); d.rectangle((840, 520, 872, 526), fill=MID)
        # work sheet in a HUD frame, bottom left
        bx0, by0, bx1, by1 = 70, 1560, 640, 1748
        L = 26
        for (x, y, sx, sy) in [(bx0, by0, 1, 1), (bx1, by0, -1, 1), (bx1, by1, -1, -1), (bx0, by1, 1, -1)]:
            d.line([(x, y), (x + sx * L, y)], fill=INK, width=3); d.line([(x, y), (x, y + sy * L)], fill=INK, width=3)
        ar_text(d, (bx1 - 24, by0 + 14), 'ورقة الشغل', 30, 'Black', INK, anchor='ra')
        rows = [seg.get('row0', ('الوكالة', seg['ar'])), ('الشغل', seg['work']), ('المكان', 'المعبيلة الصناعية')]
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
        return lay

    seg_by_beat = {}
    for i, seg in enumerate(SEGMENTS):
        for b in range(*seg['beats']):
            seg_by_beat[b] = (i, seg)

    def beat_of(fi):  # same rounding as the shot frame ranges, so beats and shots always agree
        b = int(math.floor((fi / FPS - BEAT0) / BEAT)) - 1
        while int(round(T(b + 1) * FPS)) <= fi:
            b += 1
        return b

    # a red band sweeps across every change of segment or page (not on the quick cuts inside one)
    cut_times = [T(b) for b in sorted({s['beats'][0] for s in SEGMENTS} | {MONTAGE_START} | {p[1] for p in PAGES})]

    def wipe(img, t):
        for c in cut_times:
            u = (t - (c - 0.15)) / 0.3
            if 0 <= u <= 1:
                x = -700 + u * (W + 1400)
                img.alpha_composite(red_band_layer([(band_poly(x, 520), 1.0), (band_poly(x - 330, 60), 0.85),
                                                    (band_poly(x + 330, 24), 0.85)]))
        return img

    def logo_on(img, seg, si, t):
        """Badge flight on beats 1..3 of the segment: it reaches the car's own badge on beat 3 and is gone,
        leaving a flash ring on the real badge."""
        lg = logos[seg['logo']]
        b0 = seg['beats'][0]
        t_start, t_land = T(b0 + 1), T(b0 + 3)
        if t < t_start:
            return img
        landed = apply_h(seg['H'][si], seg['quad_ref'])
        c_end = landed.mean(axis=0)
        if t >= t_land:
            u = t - t_land
            if u < 0.4:  # flash ring and a short glow where it vanished
                rad = 30 + u * 560; al = int(220 * (1 - u / 0.4))
                ring = Image.new('RGBA', (W, H)); rd = ImageDraw.Draw(ring)
                rd.ellipse((c_end[0] - rad, c_end[1] - rad * 0.6, c_end[0] + rad, c_end[1] + rad * 0.6),
                           outline=(255, 255, 255, al), width=6)
                g = 90 * (1 - u / 0.4) + 20
                rd.ellipse((c_end[0] - g, c_end[1] - g * 0.6, c_end[0] + g, c_end[1] + g * 0.6), fill=(255, 255, 255, al // 2))
                img.alpha_composite(ring.filter(ImageFilter.GaussianBlur(3)))
            return img
        # in flight: huge and out of focus in front of the lens, spinning, curving down onto the car's badge
        p = (t - t_start) / (t_land - t_start)
        e = ei(p) * 0.35 + eio(p) * 0.65
        start_c = np.array([W * 0.52, H * 0.40]); cpt = np.array([W * 0.70, H * 0.30])
        c = (1 - e) ** 2 * start_c + 2 * (1 - e) * e * cpt + e ** 2 * c_end
        lw_end = 0.5 * (np.linalg.norm(landed[1] - landed[0]) + np.linalg.norm(landed[2] - landed[3]))
        lw = 1150 * (lw_end / 1150) ** e
        aspect = lg.shape[0] / lg.shape[1]
        squash = 1 + (seg['squash'] - 1) * eio((p - 0.5) / 0.5)
        ang = (1 - eo(p)) * math.pi * 2.25
        q = rect_quad(c[0], c[1], lw, lw * aspect * squash, ang_y=ang, ang_z=(1 - eo(p)) * 0.35, persp=0.25)
        if p > 0.8:
            k = eio((p - 0.8) / 0.2); q = q * (1 - k) + landed * k
        blur = 14 * (1 - eo(p * 1.4)) + 3 * abs(math.sin(ang)) * (1 - p)
        fade = 1 - eio((p - 0.78) / 0.22)  # dissolves into the real badge as it arrives
        img_lg = lg
        if fade < 1:
            img_lg = lg.copy(); img_lg[:, :, 3] = (img_lg[:, :, 3] * fade).astype(np.uint8)
        paste(img, warp_logo(img_lg, q, blur=blur, back=math.cos(ang) < 0,
                             bright=1.0 + 0.25 * abs(math.sin(ang * 0.5)) + 0.5 * (1 - fade)))
        return img

    def intro(t):
        img = grey_bg().copy()
        s1 = (1 - eo(t / 0.7)) * 2200; s2 = (1 - eo((t - 0.12) / 0.7)) * -2200
        img.alpha_composite(red_band_layer([(band_poly(-90, 230, shift=s1), 1.0), (band_poly(160, 56, shift=s2), 0.9),
                                            (band_poly(250, 12, shift=s2), 0.8)]))
        tx = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(tx)  # text block, set in the middle of the frame
        a1 = int(255 * eo((t - 0.25) / 0.4))
        latin(d, (1000, 250), 'MOOSA MOHSIN TRD GARAGE', 28, MID + (a1,), anchor='ra', path=MONO)
        a2 = int(255 * eo((t - 0.45) / 0.4)); dy = int(30 * (1 - eo((t - 0.45) / 0.4)))
        ar_text(d, (1004, 290 + dy), 'كل الوكالات', 128, 'Black', INK, anchor='ra', alpha=a2)
        a3 = int(255 * eo((t - 0.7) / 0.4))
        ar_text(d, (1004, 462), 'ورشة وحدة تعرف سيارتك', 50, 'Bold', RED, anchor='ra', alpha=a3)
        d.rectangle((880, 548, 1000, 554), fill=RED + (a3,)); d.rectangle((840, 548, 872, 554), fill=MID + (a3,))
        ar_text(d, (1004, 640), 'تصليح · صبغ · ترجيع شواصي', 44, 'Bold', INK, anchor='ra',
                alpha=int(255 * eo((t - 1.0) / 0.4)))
        img.alpha_composite(tx, (0, 500))
        return img

    def page_base(u, kicker=True):
        img = grey_bg().copy()
        img.alpha_composite(red_band_layer([(band_poly(-110, 150, shift=(1 - eo(u / 0.6)) * 2200), 1.0),
                                            (band_poly(60, 26, shift=(1 - eo((u - 0.1) / 0.6)) * -2200), 0.9)]))
        if kicker:
            latin(ImageDraw.Draw(img), (1000, 250), 'MOOSA MOHSIN TRD GARAGE', 28, MID + (int(255 * eo(u / 0.4)),),
                  anchor='ra', path=MONO)
        return img

    def spin_in(img, rgba, cx, cy, width, p, sway_t=None):
        """A cut-out turning in from its edge (3D card flip) and growing to its place."""
        if p <= 0:
            return
        sc = width / rgba.shape[1]
        ang = (1 - p) * math.pi + (sway(sway_t, 0.10, 4.0) if sway_t is not None else 0)
        q = rect_quad(cx, cy + 40 * (1 - p), rgba.shape[1] * sc * (0.5 + 0.5 * p), rgba.shape[0] * sc * (0.5 + 0.5 * p),
                      ang_y=ang, persp=0.2)
        paste(img, warp_logo(rgba, q, blur=6 * (1 - p), back=math.cos(ang) < 0))

    def page_brands(t, u):
        img = page_base(u); d = ImageDraw.Draw(img)
        a = int(255 * eo(u / 0.4))
        ar_text(d, (1004, 290), 'نشتغل على', 70, 'Bold', INK, anchor='ra', alpha=a)
        ar_text(d, (1004, 370), 'كل الوكالات', 128, 'Black', INK, anchor='ra', alpha=int(255 * eo((u - 0.15) / 0.4)))
        # right of the red bands, under the right-aligned title
        cells = [(470, 900), (695, 900), (920, 900), (470, 1170), (695, 1170), (920, 1170), (695, 1440)]
        for i, k in enumerate(OUTRO_LOGOS):  # one badge every half beat: it falls, lands, bounces once and settles
            s_ = (u - 0.35 - i * BEAT / 2) / 0.75
            if s_ <= 0:
                continue
            dy, rot = badge_drop(s_)
            cx, cy = cells[i]
            lg = logos[k]; sc = 200 / max(lg.shape[:2])
            q = rect_quad(cx, cy + dy, lg.shape[1] * sc, lg.shape[0] * sc, ang_z=rot)
            lg_ = lg.copy(); lg_[:, :, 3] = (lg_[:, :, 3] * min(1.0, s_ / 0.3)).astype(np.uint8)  # appears as it falls
            paste(img, warp_logo(lg_, q, blur=min(3.0, abs(dy) / 50)))
        return img

    def page_oils(t, u):
        img = page_base(u); d = ImageDraw.Draw(img)
        ar_text(d, (1004, 290), 'يتوفر لدينا', 70, 'Bold', INK, anchor='ra', alpha=int(255 * eo(u / 0.4)))
        ar_text(d, (1004, 370), 'الزيوت', 128, 'Black', INK, anchor='ra', alpha=int(255 * eo((u - 0.15) / 0.4)))
        a3 = int(255 * eo((u - 0.3) / 0.4))
        ar_text(d, (1004, 540), 'تغيير زيت وفلتر في الورشة', 46, 'Bold', RED, anchor='ra', alpha=a3)
        d.rectangle((880, 616, 1000, 622), fill=RED + (a3,)); d.rectangle((840, 616, 872, 622), fill=MID + (a3,))
        # two shelves, each: brand badge and line on the right, the bottles (no background, no shadow) on the left
        for i, (logo_k, bott_k, line, y0) in enumerate([('motul_logo', 'motul_bottles', '7100 · 10W-30 · 4T', 700),
                                                         ('amsoil_logo', 'amsoil_bottles', 'تشكيلة سنثتك', 1110)]):
            p = eo((u - 0.5 - i * BEAT) / 0.5)
            if p <= 0:
                continue
            al = int(255 * p)
            sl = Image.new('RGBA', (W, H)); sd = ImageDraw.Draw(sl)
            sd.rounded_rectangle((190, y0, 1010, y0 + 360), 26, fill=(255, 255, 255, int(150 * p)))
            sd.rectangle((1004, y0 + 30, 1010, y0 + 330), fill=RED + (al,))
            img.alpha_composite(sl)
            lg = oils[logo_k]
            spin_in(img, lg, 850, y0 + 80, 280, p)
            if not any('\u0600' <= ch <= '\u06ff' for ch in line):  # Latin spec line
                latin(d, (980, y0 + 170), line, 30, INK + (al,), anchor='ra', path=MONO)
            else:
                ar_text(d, (980, y0 + 160), line, 36, 'Bold', INK, anchor='ra', alpha=al)
            bt = oils[bott_k]
            bw = 470 if i == 0 else 520
            pb = eo((u - 0.75 - i * BEAT) / 0.55)
            spin_in(img, bt, 450, y0 + 190, bw, pb, sway_t=t)
        a4 = int(255 * eo((u - 1.9) / 0.4))
        ar_text(d, (W // 2 + 40, 1540), 'اسأل عن الزيت المناسب لسيارتك', 44, 'Black', INK, anchor='ma', alpha=a4)
        return img

    def page_contact(t, u):
        base = page_base(u, kicker=False)
        img = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(img)  # drawn on a layer, then set 90 px lower
        p0 = eo(u / 0.7)
        k0 = min(1.0, u / 0.45)  # falls onto the page a little large and tilted, presses flat
        sq = 1 + 0.35 * (1 - eo(k0)) - 0.04 * math.sin(math.pi * min(1.0, max(0.0, (u - 0.45) / 0.18)))
        gl = 0.5 * math.sin(math.pi * min(1.0, max(0.0, (u - 0.9) / 0.9)))  # one glint, then still
        draw_sticker(img, W / 2 + 40, 290, 500 * sq, ang_y=gl, ang_z=-0.05 - 0.18 * (1 - eo(k0)),
                     blur=4 * (1 - eo(k0)), alpha=min(1.0, k0 * 4))
        a = int(255 * eo((u - 0.2) / 0.4))
        ar_text(d, (W // 2 + 40, 440), 'تواصل معنا', 104, 'Black', INK, anchor='ma', alpha=a)
        ar_text(d, (W // 2 + 40, 590), 'اتصال · واتساب', 38, 'Bold', RED, anchor='ma', alpha=a)
        cx = W // 2 + 40
        for i, num in enumerate(PHONES):  # one number per half beat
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
            al = int(255 * p)
            ar_text(d, (cx, 1610), 'المعبيلة الصناعية · شارع 1 · مسقط', 38, 'Bold', INK, anchor='ma', alpha=al)
        base.alpha_composite(img, (0, 90)); img = base
        if HIT <= t < HIT + 0.25:
            img.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, int(150 * (1 - (t - HIT) / 0.25)))))
        return img

    def page(t, b):
        name, b0 = [p_ for p_ in PAGES if p_[1] <= b][-1]
        return {'brands': page_brands, 'oils': page_oils, 'contact': page_contact}[name](t, t - T(b0))

    def footage(fi):
        for s in shots.values():
            if s.f0 <= fi < s.f0 + s.n:
                return s, fi - s.f0
        raise ValueError(fi)

    def punch(img, z):
        cw, ch = W / z, H / z
        return img.resize((W, H), Image.BILINEAR, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))

    def frame_at(fi):
        t = fi / FPS
        b = beat_of(fi)
        if b < INTRO_END:
            img = intro(t)
        elif b >= OUTRO_START:
            img = page(t, b)
        else:
            s, si = footage(fi)
            img = Image.fromarray(s.load()[si]).convert('RGBA')
            if b in seg_by_beat:
                i, seg = seg_by_beat[b]
                if seg['logo'] and s.name == seg['shot']:
                    img = logo_on(img, seg, si, t)
                else:  # slow push-in
                    img = punch(img, 1 + 0.05 * si / max(s.n - 1, 1))
                img.alpha_composite(side_bands())
                if seg['en']:
                    vw = vertical_word(seg['en'])
                    img.alpha_composite(vw, (34, 1260 - vw.height))
                img.alpha_composite(seg_overlay(seg, i, len(SEGMENTS)))
            else:  # closing montage: punched in, which also keeps background tags out of the corners
                img = punch(img, 1.12 + 0.04 * si / max(s.n - 1, 1))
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
    music = build_music(a.music, os.path.join(WORK, 'music-long.wav'))
    out = os.path.join(WORK, 'reel.mp4')
    run(['ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', music, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
         '-af', 'afade=t=out:st=%g:d=0.6' % (DUR - 0.6), '-c:a', 'aac', '-b:a', '256k', '-shortest', out])
    print(out)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['prep', 'render'])
    ap.add_argument('--clips'); ap.add_argument('--logos'); ap.add_argument('--music'); ap.add_argument('--oils')
    ap.add_argument('--preview', nargs='*')
    a = ap.parse_args()
    prep(a) if a.cmd == 'prep' else render(a)
