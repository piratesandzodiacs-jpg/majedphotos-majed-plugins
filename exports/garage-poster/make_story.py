"""Story (1080x1920) in the reference's look: cream background, muted-gold headline, gold-framed inset,
main photo blended in with soft cream fades, white caption over a soft blur, handle + line bottom-left,
logo as a sticker bottom-right (where the reference's signature was), gold patterned strip at the bottom."""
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
HANDLE = 'NONSTOPGARAGE'
# ---------------------------------------------------
W, H = 1080, 1920
CREAM = np.array([246, 241, 232], np.float32)
GOLD = (162, 145, 102)
GOLD_D = (128, 110, 70)
GOLD_L = (214, 199, 160)
AR = dict(direction='rtl', language='ar')
f_head = ImageFont.truetype(FD + 'Tajawal-Black.ttf', 150)
f_sub = ImageFont.truetype(FD + 'Tajawal-Black.ttf', 66)
f_cap = ImageFont.truetype(FD + 'Tajawal-Bold.ttf', 46)
f_handle = ImageFont.truetype('/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf', 26)

# ---- background: cream with a soft warm haze ----
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
bg = np.ones((H, W, 3), np.float32) * CREAM
bg -= (np.clip((xx - 200) / 900, 0, 1) * np.clip(1 - yy / 900, 0, 1))[..., None] * 14
canvas = Image.fromarray(bg.clip(0, 255).astype(np.uint8)).convert('RGBA')

# ---- main photo (after), blended in with cream fades ----
a = Image.open(AFTER).convert('RGB')
AW = 1180
a = a.resize((AW, round(a.height * AW / a.width)), Image.LANCZOS)
ax, ay = W - AW + 30, 590
ah, aw_ = a.height, a.width
ys, xs = np.mgrid[0:ah, 0:aw_].astype(np.float32)
m = np.clip((ys - 30) / 420, 0, 1) ** 1.6                       # top fade into cream
m *= np.clip((xs - 20) / 300, 0, 1) ** 0.9 * 0.85 + 0.15        # softer on the left
arr = np.array(a).astype(np.float32)
haze = np.clip(1 - ys / 700, 0, 1)[..., None] * 0.35            # milky haze on the upper part, like the reference
arr = arr * (1 - haze) + CREAM * haze
photo = Image.fromarray(np.dstack([arr.clip(0, 255), m * 255]).astype(np.uint8), 'RGBA')
canvas.alpha_composite(photo, (ax, ay))

# ---- soft blurred foreground at the bottom (the reference blurs the front of the scene) ----
cut = 1430
low = canvas.crop((0, cut, W, H)).filter(ImageFilter.GaussianBlur(16))
gm = Image.fromarray((np.clip((np.arange(H - cut) / 140), 0, 1)[:, None] * np.ones((1, W)) * 255).astype(np.uint8))
canvas.paste(low, (0, cut), gm)
wash = np.zeros((H, W, 4), np.uint8)
wy = np.clip((np.arange(H) - 1480) / 300, 0, 1) ** 1.2
wash[..., 0], wash[..., 1], wash[..., 2] = 196, 178, 140        # warm gold wash like the reference bottom
wash[..., 3] = (wy * 150).astype(np.uint8)[:, None]
canvas.alpha_composite(Image.fromarray(wash, 'RGBA'))

# ---- gold-framed inset (before) — tow company's number blurred ----
b = cv2.imread(BEFORE)
x0, y0, x1, y1 = 720, 722, 892, 756
b[y0:y1, x0:x1] = cv2.GaussianBlur(cv2.resize(cv2.resize(b[y0:y1, x0:x1], (12, 3), interpolation=cv2.INTER_AREA),
                                              (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST), (0, 0), 4)
b = Image.fromarray(b[:, :, ::-1]).crop((60, 300, 1000, 880))
FW = 440
b = b.resize((FW, round(b.height * FW / b.width)), Image.LANCZOS)
T = 22
gy_, gx_ = np.mgrid[0:b.height + 2 * T, 0:b.width + 2 * T].astype(np.float32)
t = (np.sin((gx_ + gy_) / 18.0) * 0.5 + 0.5) * 0.35 + (gx_ + gy_) / (gx_.shape[1] + gx_.shape[0]) * 0.65
c1, c2 = np.array([226, 190, 98], np.float32), np.array([150, 112, 44], np.float32)
fa = np.zeros(gx_.shape + (4,), np.uint8)
fa[..., :3] = (c1 * (1 - t[..., None]) + c2 * t[..., None]).astype(np.uint8); fa[..., 3] = 255
frame = Image.fromarray(fa, 'RGBA')
fd = ImageDraw.Draw(frame)
fd.rectangle([5, 5, frame.width - 6, frame.height - 6], outline=(250, 225, 150, 255), width=2)
fd.rectangle([T - 4, T - 4, frame.width - T + 3, frame.height - T + 3], outline=(110, 80, 30, 255), width=4)
frame.paste(b, (T, T))
sh = Image.new('RGBA', frame.size, (60, 45, 20, 110)).filter(ImageFilter.GaussianBlur(10))
canvas.alpha_composite(sh, (46, 262))
canvas.alpha_composite(frame, (36, 250))

# ---- headline + subtitle in muted gold, right side ----
def soft_text(xy, txt, font, fill, anchor, shadow=(255, 255, 255, 140), blur=6):
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(lay).text((xy[0], xy[1] + 3), txt, font=font, fill=shadow, anchor=anchor, **AR)
    canvas.alpha_composite(lay.filter(ImageFilter.GaussianBlur(blur)))
    ImageDraw.Draw(canvas).text(xy, txt, font=font, fill=fill, anchor=anchor, **AR)
soft_text((1050, 450), HEAD.split(' ')[0], f_head, GOLD, 'rs')
soft_text((1050, 598), ' '.join(HEAD.split(' ')[1:]), f_head, GOLD, 'rs')
soft_text((1050, 700), SUB, f_sub, GOLD_D, 'rs')

# ---- caption (white over the blur) ----
soft_text((W / 2, 1640), CAPTION, f_cap, (255, 255, 255), 'mm', shadow=(70, 55, 30, 170), blur=7)

# ---- handle + line, bottom-left ----
d = ImageDraw.Draw(canvas)
hx, hy = 70, 1745
cx = hx
for ch in HANDLE:
    d.text((cx, hy), ch, font=f_handle, fill=(255, 255, 255), anchor='lm')
    cx += d.textlength(ch, font=f_handle) + 5
d.line([(cx + 22, hy), (cx + 22 + 190, hy)], fill=(255, 255, 255), width=2)

# ---- logo sticker, bottom-right ----
lg = cv2.imread(LOGO)[:, :, ::-1].astype(np.float32)
mn = lg.min(2); sat = lg.max(2) - mn
ink = (mn < 225) | (sat > 25)
lab, n = ndi.label(ink); sizes = ndi.sum(ink, lab, range(1, n + 1))
ink = np.isin(lab, np.where(sizes > 30)[0] + 1)
sil = ndi.binary_fill_holes(ndi.distance_transform_edt(~ink) < 14)
sil = cv2.GaussianBlur(sil.astype(np.float32), (0, 0), 3) > 0.5
sa = cv2.GaussianBlur(sil.astype(np.float32), (0, 0), 0.8)
ys_, xs_ = np.where(sa > 0.01)
st = np.dstack([lg, sa * 255]).clip(0, 255).astype(np.uint8)[max(ys_.min() - 4, 0):ys_.max() + 5, max(xs_.min() - 4, 0):xs_.max() + 5]
st = Image.fromarray(st, 'RGBA')
SW_ = 360
st = st.resize((SW_, round(st.height * SW_ / st.width)), Image.LANCZOS).rotate(-3, resample=Image.BICUBIC, expand=True)
ssh = Image.new('RGBA', st.size, (20, 15, 5, 255)); ssh.putalpha(st.split()[3].point(lambda v: int(v * 0.45)))
ssh = ssh.filter(ImageFilter.GaussianBlur(9))
px, py = W - st.width - 40, 1745 - st.height // 2
canvas.alpha_composite(ssh, (px + 4, py + 8)); canvas.alpha_composite(st, (px, py))

# ---- gold patterned strip at the bottom ----
d = ImageDraw.Draw(canvas)
top = 1832
d.rectangle([0, top, W, H], fill=GOLD)
d.line([(0, top + 8), (W, top + 8)], fill=GOLD_L, width=2)
d.line([(0, H - 10), (W, H - 10)], fill=GOLD_L, width=2)
step, mid = 64, (top + 8 + H - 10) // 2
for i, x in enumerate(range(-20, W + step, step)):
    up = i % 2 == 0
    yb = mid - 18 if up else mid + 18
    d.line([(x - 16, yb), (x + 16, yb)], fill=GOLD_L, width=3)
    d.line([(x, yb), (x, mid + (18 if up else -18))], fill=GOLD_L, width=3)
    d.ellipse([x + step / 2 - 3, mid - 3, x + step / 2 + 3, mid + 3], fill=GOLD_L)

canvas.convert('RGB').save(OUT, quality=95)
print('saved', OUT)
