#!/usr/bin/env python3
"""Service captions on the clean Lexus cut, in the LOCKED box (p10/textbox_style.py: black 0.42, radius 30,
y 470, Reels safe zone). English only (owner: «انجليزي»): big line yellow, small line white, both Anton, thin red accent.
Box rises 24 px + fades in over 8 frames, fades out over 6 frames. No pixel effect.

usage: text12.py <in.mp4> <out.mp4>
"""
import os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'p10'))
from textbox_style import STYLE, FONT_DIR  # noqa: E402

W, H, FPS = 1080, 1920, 30
YELLOW, WHITE, RED = (255, 204, 0), (255, 255, 255), (230, 30, 40)
# (start s, end s, arabic, english) — cuts from lexus12.mp4.json
CAPS = [(1.80, 4.27, 'LEXUS NX', 'REPAIR  •  PAINT'),          # (big yellow, small white) — English only
        (4.40, 10.67, 'COLLISION REPAIR', 'LEXUS NX'),
        (10.67, 12.33, 'CHASSIS', 'LEXUS NX'),
        (12.33, 15.10, 'STRIP & REFIT', 'LEXUS NX'),
        (15.10, 21.20, 'FULL RESPRAY', 'LEXUS NX')]
LAYOUT = ImageFont.Layout.RAQM if features.check('raqm') else ImageFont.Layout.BASIC
FA = ImageFont.truetype(os.path.join(FONT_DIR, 'Anton-Regular.ttf'), 92)
FE = ImageFont.truetype(os.path.join(FONT_DIR, 'Anton-Regular.ttf'), 38)
TRACK = 4                                       # English letter spacing


def card(ar, en):
    d0 = ImageDraw.Draw(Image.new('RGBA', (8, 8)))
    ba = d0.textbbox((0, 0), ar, font=FA)
    ew = sum(d0.textlength(c, font=FE) for c in en) + TRACK * (len(en) - 1)
    be = d0.textbbox((0, 0), en, font=FE)
    aw, ah, eh = ba[2] - ba[0], ba[3] - ba[1], be[3] - be[1]
    gap, bar = 18, 6
    tw = max(aw, ew)
    bw = int(tw + 2 * STYLE['pad_x'])
    bh = int(ah + gap + eh + 2 * STYLE['pad_y'] + bar + 10)
    s = STYLE['safe']
    cx = (s['left'] + (W - s['right'])) / 2
    cy = STYLE['y_center']
    x0, y0 = round(cx - bw / 2), round(cy - bh / 2)
    assert x0 >= s['left'] and x0 + bw <= W - s['right'], (ar, 'box wider than safe zone')
    box = Image.new('L', (W, H), 0)
    ImageDraw.Draw(box).rounded_rectangle([x0, y0, x0 + bw, y0 + bh], STYLE['radius'],
                                          fill=round(255 * STYLE['box_alpha']))
    box = box.filter(ImageFilter.GaussianBlur(STYLE['feather']))
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    lay.putalpha(box)
    txt = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt)
    y = y0 + STYLE['pad_y']
    d.text((round(cx - aw / 2 - ba[0]), y - ba[1]), ar, font=FA, fill=YELLOW + (255,))
    y += ah + gap
    d.rounded_rectangle([round(cx - 34), y - 4, round(cx + 34), y - 4 + bar], 3, fill=RED + (255,))
    y += bar + 10
    x = cx - ew / 2
    for c in en:
        d.text((x, y - be[1]), c, font=FE, fill=WHITE + (240,))
        x += d.textlength(c, font=FE) + TRACK
    txt = txt.filter(ImageFilter.GaussianBlur(0.95))          # phone-soft edge, matches the footage
    a = np.asarray(Image.alpha_composite(lay, txt), np.float32) / 255
    return a[..., :3][..., ::-1] * 255, a[..., 3:]             # BGR colour, alpha


def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def main():
    src, out = sys.argv[1], sys.argv[2]
    cards = [card(ar, en) for _, _, ar, en in CAPS]
    dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}',
                            '-r', str(FPS), '-i', '-', '-i', src, '-map', '0:v', '-map', '1:a', '-c:v', 'libx264',
                            '-preset', 'slow', '-crf', '14', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709',
                            '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'copy', '-shortest',
                            '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    i, sz = 0, W * H * 3
    while True:
        b = dec.stdout.read(sz)
        if len(b) < sz:
            break
        img = np.frombuffer(b, np.uint8).reshape(H, W, 3).astype(np.float32)
        t = i / FPS
        for (t0, t1, _, _), (col, al) in zip(CAPS, cards):
            if t0 <= t < t1:
                u = smooth((t - t0) * FPS / 8) * (1 - smooth((t - (t1 - 6 / FPS)) * FPS / 6))
                dy = round(24 * (1 - smooth((t - t0) * FPS / 8)))
                c, a = np.roll(col, dy, 0), np.roll(al, dy, 0) * u
                img = img * (1 - a) + c * a
        enc.stdin.write(np.clip(img + 0.5, 0, 255).astype(np.uint8).tobytes())
        i += 1
    enc.stdin.close()
    enc.wait()
    print('done', out, i)


if __name__ == '__main__':
    main()
