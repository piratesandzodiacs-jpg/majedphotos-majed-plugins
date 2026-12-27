"""Garage before/after poster, laid out like the reference (headline top, framed inset, big main photo,
caption + patterned strip at the bottom) in garage colours (black / red / white), logo as a die-cut sticker."""
import sys, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage as ndi

UP = '/root/.claude/uploads/46322b08-ba23-5045-b031-91dfb8e7d2b5/'
AFTER, BEFORE, LOGO = UP + 'ddd61653-image.jpg', UP + 'a5d4cf58-image.jpg', UP + 'e026d130-image.jpg'
FD = '/root/.claude/plugins/synced/316bf875-6ae5-4b7f-b73f-2f84b26a6f0d_b3594268-635f-4d57-a4a0-44b187690ade/majed-video/video-ad-editor/motion/fonts/'
OUT = sys.argv[1]

# ---------------- text (edit here) ----------------
HEAD = 'من الرماد'
SUB = 'لين ترجع للطريق'
CAPTION = 'مرحلة إعادة البناء بعد الحريق'
TAG_BEFORE, TAG_AFTER = 'قبل', 'بعد'
# ---------------------------------------------------
W, H = 1080, 1350
BG = (14, 14, 16)
RED = (226, 35, 39)
WHITE = (255, 255, 255)
f_head = ImageFont.truetype(FD + 'Tajawal-Black.ttf', 126)
f_sub = ImageFont.truetype(FD + 'Tajawal-Bold.ttf', 56)
f_cap = ImageFont.truetype(FD + 'Tajawal-Bold.ttf', 40)
f_tag = ImageFont.truetype(FD + 'Tajawal-Black.ttf', 34)
AR = dict(direction='rtl', language='ar')

canvas = Image.new('RGB', (W, H), BG).convert('RGBA')

# ---- main photo (after): big, bottom/right, fading into the dark at the top and left ----
a = Image.open(AFTER).convert('RGB')
s = 1120 / a.width
a = a.resize((1120, round(a.height * s)), Image.LANCZOS)
ax, ay = W - a.width + 20, 250
am = np.ones((a.height, a.width), np.float32)
yy = np.arange(a.height)[:, None]; xx = np.arange(a.width)[None, :]
am = am * np.clip((yy - 40) / 360, 0, 1) ** 1.4                 # top fade
am = am * np.clip(xx / 260, 0, 1) ** 1.2                        # left fade
a_rgba = np.dstack([np.array(a), (am * 255).astype(np.uint8)])
canvas.alpha_composite(Image.fromarray(a_rgba, 'RGBA'), (ax, ay))

# soft dark gradient at the bottom for the caption + strip
g = np.zeros((H, W, 4), np.uint8); gy = np.clip((np.arange(H) - 900) / 330, 0, 1) ** 1.2
g[..., :3] = BG; g[..., 3] = (gy * 248).astype(np.uint8)[:, None]
canvas.alpha_composite(Image.fromarray(g, 'RGBA'))

# ---- framed inset (before): blur the tow company's phone number first ----
b = cv2.imread(BEFORE)
x0, y0, x1, y1 = 720, 722, 892, 756
roi = b[y0:y1, x0:x1]
b[y0:y1, x0:x1] = cv2.resize(cv2.resize(roi, (12, 3), interpolation=cv2.INTER_AREA), (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
b[y0:y1, x0:x1] = cv2.GaussianBlur(b[y0:y1, x0:x1], (0, 0), 4)
b = Image.fromarray(b[:, :, ::-1])
b = b.crop((0, 280, b.width, b.height - 60))                    # focus on the car
FW = 400
b = b.resize((FW, round(b.height * FW / b.width)), Image.LANCZOS)
B1, B2 = 12, 5                                                  # white frame + red inner line
fr = Image.new('RGBA', (b.width + 2 * (B1 + B2), b.height + 2 * (B1 + B2)), WHITE + (255,))
ImageDraw.Draw(fr).rectangle([B1, B1, fr.width - B1 - 1, fr.height - B1 - 1], fill=RED + (255,))
fr.paste(b, (B1 + B2, B1 + B2))
td = ImageDraw.Draw(fr)                                         # "before" tag on the photo
tw = td.textlength(TAG_BEFORE, font=f_tag, **AR) + 36
td.rounded_rectangle([fr.width - B1 - B2 - tw - 14, B1 + B2 + 14, fr.width - B1 - B2 - 14, B1 + B2 + 64], 12, fill=RED + (255,))
td.text((fr.width - B1 - B2 - 14 - tw / 2, B1 + B2 + 39), TAG_BEFORE, font=f_tag, fill=WHITE, anchor='mm', **AR)
fr = fr.rotate(3, resample=Image.BICUBIC, expand=True)
alpha = fr.split()[3]
sh = Image.new('RGBA', fr.size, (0, 0, 0, 0)); sh.putalpha(alpha.point(lambda v: int(v * 0.6)))
sh = sh.filter(ImageFilter.GaussianBlur(14))
canvas.alpha_composite(sh, (34, 92)); canvas.alpha_composite(fr, (26, 78))

# ---- headline + subtitle, right-aligned like the reference ----
def shadow_text(xy, txt, font, fill, anchor):
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(lay).text((xy[0] + 3, xy[1] + 5), txt, font=font, fill=(0, 0, 0, 200), anchor=anchor, **AR)
    canvas.alpha_composite(lay.filter(ImageFilter.GaussianBlur(8)))
    ImageDraw.Draw(canvas).text(xy, txt, font=font, fill=fill, anchor=anchor, **AR)
shadow_text((1046, 215), HEAD, f_head, WHITE, 'rs')
shadow_text((1046, 300), SUB, f_sub, RED, 'rs')
ImageDraw.Draw(canvas).rectangle([1046 - 150, 322, 1046, 328], fill=RED)  # small accent bar

# "after" tag near the main car
d = ImageDraw.Draw(canvas)
tw = d.textlength(TAG_AFTER, font=f_tag, **AR) + 36
d.rounded_rectangle([1046 - tw, 620, 1046, 670], 12, fill=WHITE)
d.text((1046 - tw / 2, 645), TAG_AFTER, font=f_tag, fill=RED, anchor='mm', **AR)

# ---- caption ----
shadow_text((W / 2, 1140), CAPTION, f_cap, WHITE, 'mm')

# ---- bottom strip: red line + checkered band ----
d = ImageDraw.Draw(canvas)
d.rectangle([0, 1282, W, 1288], fill=RED)
SQ = 31
for r in range(2):
    for c in range(W // SQ + 1):
        col = WHITE if (r + c) % 2 == 0 else (20, 20, 22)
        d.rectangle([c * SQ, 1288 + r * SQ, c * SQ + SQ - 1, 1288 + r * SQ + SQ - 1], fill=col)

# ---- logo as a die-cut sticker (white border), tilted, with shadow ----
lg = cv2.imread(LOGO)[:, :, ::-1].astype(np.float32)
mn = lg.min(2); sat = lg.max(2) - mn
ink = (mn < 225) | (sat > 25)
lab, n = ndi.label(ink); sizes = ndi.sum(ink, lab, range(1, n + 1))
ink = np.isin(lab, np.where(sizes > 30)[0] + 1)
sil = ndi.binary_fill_holes(ndi.distance_transform_edt(~ink) < 14)
sil = cv2.GaussianBlur(sil.astype(np.float32), (0, 0), 3) > 0.5
sa = cv2.GaussianBlur(sil.astype(np.float32), (0, 0), 0.8)
ys, xs = np.where(sa > 0.01)
st = np.dstack([lg, sa * 255]).clip(0, 255).astype(np.uint8)[max(ys.min() - 4, 0):ys.max() + 5, max(xs.min() - 4, 0):xs.max() + 5]
st = Image.fromarray(st, 'RGBA')
SW_ = 370
st = st.resize((SW_, round(st.height * SW_ / st.width)), Image.LANCZOS).rotate(-4, resample=Image.BICUBIC, expand=True)
ssh = Image.new('RGBA', st.size, (0, 0, 0, 0)); ssh.putalpha(st.split()[3].point(lambda v: int(v * 0.7)))
ssh = ssh.filter(ImageFilter.GaussianBlur(10))
px, py = W - st.width - 22, 1236 - st.height // 2
canvas.alpha_composite(ssh, (px + 6, py + 10)); canvas.alpha_composite(st, (px, py))

canvas.convert('RGB').save(OUT, quality=95)
print('saved', OUT)
