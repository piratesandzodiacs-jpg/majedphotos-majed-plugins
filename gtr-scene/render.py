"""GT-R reveal: photo becomes a 2.5D scene, logo bursts up from behind the car.

Usage: python3 render.py <photo.jpg> <car_mask.png> <gtr_logo.png> <out_dir> [--still T]
"""
import sys, os, math, subprocess
import numpy as np
from PIL import Image, ImageFilter

W, H, FPS, DUR = 1080, 1920, 60, 5.0
photo_p, mask_p, logo_p, out = sys.argv[1:5]
still = float(sys.argv[sys.argv.index("--still") + 1]) if "--still" in sys.argv else None
os.makedirs(out, exist_ok=True)

photo = Image.open(photo_p).convert("RGB").resize((W, H), Image.LANCZOS)
mask = Image.open(mask_p).convert("L").resize((W, H), Image.LANCZOS)
car = photo.convert("RGBA"); car.putalpha(mask)

# logo + soft contact shadow, prepared once
LW = 600
logo = Image.open(logo_p).convert("RGBA")
logo = logo.resize((LW, round(logo.height * LW / logo.width)), Image.LANCZOS)
LH = logo.height
la = np.array(logo).astype(np.float32)
shadow = Image.new("RGBA", logo.size, (0, 0, 0, 0))
shadow.putalpha(logo.getchannel("A").point(lambda v: int(v * 0.6)))
PAD = 80
shadow_big = Image.new("RGBA", (LW + 2 * PAD, LH + 2 * PAD), (0, 0, 0, 0))
shadow_big.paste(shadow, (PAD, PAD))
shadow_big = shadow_big.filter(ImageFilter.GaussianBlur(22))

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease_io(x): x = clamp(x); return x * x * (3 - 2 * x)
def ease_out_back(x, k=2.2):
    x = clamp(x) - 1; return 1 + (k + 1) * x ** 3 + k * x ** 2

T_RISE, RISE = 0.70, 0.30          # fast burst
T_HIT = T_RISE + RISE * 0.55        # visual peak (overshoot) ~ impact
T_SHINE, SHINE = 2.05, 0.65
Y_END, Y_START = 540, 1420          # logo center y (base frame)
T_OUT, OUT = 3.55, 0.32            # logo dives back behind the car

def logo_state(t):
    p = (t - T_RISE) / RISE
    if p <= 0: return None
    e = ease_out_back(p)
    q = (t - T_OUT) / OUT
    if q >= 1: return None
    if q > 0:  # small anticipation lift, then a fast plunge behind the car
        k = 1.8; qq = clamp(q); b = (k + 1) * qq ** 3 - k * qq ** 2
        e = 1 - b
    y = Y_START + (Y_END - Y_START) * e
    s = 0.72 + 0.28 * clamp(e, 0, 1.08)
    return y, s

def shine_logo(t):
    p = (t - T_SHINE) / SHINE
    if not (0 < p < 1): return logo
    arr = la.copy()
    yy, xx = np.mgrid[0:LH, 0:LW]
    pos = -0.3 * LW + p * 1.6 * LW
    d = (xx + yy * 0.55) - pos
    band = np.exp(-(d / 55.0) ** 2) * 0.85 + np.exp(-(d / 160.0) ** 2) * 0.18
    a = arr[..., 3:4] / 255.0
    arr[..., :3] = np.minimum(255, arr[..., :3] + 255 * band[..., None] * a)
    return Image.fromarray(arr.astype(np.uint8), "RGBA")

def cam(img, s, cx, cy, dx, dy):
    # scale about (cx, cy) then shift by (dx, dy); output W x H
    a = 1 / s
    return img.transform((W, H), Image.AFFINE,
                         (a, 0, cx - a * (cx + dx), 0, a, cy - a * (cy + dy)),
                         resample=Image.BICUBIC)

def shake(t):
    k = t - T_HIT
    if k < 0 or k > 0.35: return 0.0, 0.0
    amp = 16 * math.exp(-k * 11)
    return amp * math.sin(k * 95), amp * 0.7 * math.cos(k * 77)

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
vign = np.clip(1 - 0.55 * (((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - 820) / (H * 0.6)) ** 2), 0.35, 1)
glow_r = np.exp(-(((xx - W / 2) / 520) ** 2 + ((yy - Y_END) / 330) ** 2))
photo_f = np.asarray(photo).astype(np.float32)

def frame(t):
    g = ease_io(t / DUR)
    sb, sc = 1.0 + 0.055 * g, 1.0 + 0.085 * g        # parallax: car pushes in faster
    dx, dy = shake(t)
    # background graded darker after the hit so the chrome pops
    dark = ease_io((t - T_HIT + 0.05) / 0.6) * (1 - ease_io((t - T_OUT - 0.1) / 0.7))
    bgarr = photo_f * ((1 - 0.5 * dark * (1 - vign * 0.5)) * (1 - 0.38 * dark))[..., None]
    flash = math.exp(-max(0.0, t - T_HIT) * 7) if t >= T_HIT - 0.02 else 0.0
    glow = glow_r * (0.22 * dark + 0.55 * flash)
    bgarr = bgarr + glow[..., None] * np.array([255, 235, 225], np.float32)
    bg = Image.fromarray(np.clip(bgarr, 0, 255).astype(np.uint8)).convert("RGBA")

    st = logo_state(t)
    if st:
        y, s = st
        lg = shine_logo(t)
        w, h = round(LW * s), round(LH * s)
        lg = lg.resize((w, h), Image.LANCZOS)
        sh = shadow_big.resize((round(shadow_big.width * s), round(shadow_big.height * s)), Image.LANCZOS)
        mid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        mid.alpha_composite(sh, (round(W / 2 - sh.width / 2 + 10), round(y - sh.height / 2 + 28)))
        mid.alpha_composite(lg, (round(W / 2 - w / 2), round(y - h / 2)))
        bg.alpha_composite(mid)
    img = cam(bg, sb, W / 2, 1100, dx, dy)
    img.alpha_composite(cam(car, sc, W / 2, 1100, dx * 1.25, dy * 1.25))
    return np.asarray(img.convert("RGB")).astype(np.float32)

def frame_mb(t):
    # motion blur through the burst: average sub-frames over a 180-degree shutter
    if T_RISE - 0.01 < t < T_RISE + RISE + 0.08 or T_OUT - 0.01 < t < T_OUT + OUT + 0.02:
        n = 10
        return sum(frame(t + (i / n - 0.5) * (0.5 / FPS)) for i in range(n)) / n
    return frame(t)

if still is not None:
    Image.fromarray(np.clip(frame_mb(still), 0, 255).astype(np.uint8)).save(
        os.path.join(out, f"still_{still:.2f}.jpg"), quality=92)
    sys.exit()

ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                       "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow",
                       "-crf", "16", "-pix_fmt", "yuv420p", os.path.join(out, "video_silent.mp4")],
                      stdin=subprocess.PIPE)
for i in range(int(DUR * FPS)):
    ff.stdin.write(np.clip(frame_mb(i / FPS), 0, 255).astype(np.uint8).tobytes())
ff.stdin.close(); ff.wait()
print("T_RISE", T_RISE, "T_HIT", T_HIT, "T_SHINE", T_SHINE)
