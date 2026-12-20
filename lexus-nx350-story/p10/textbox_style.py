#!/usr/bin/env python3
"""Locked caption box for the Lexus montage: light see-through black, rounded
corners, fixed size, always inside the Instagram Reels safe zone.

usage: textbox_style.py <montage.mp4> <out_dir>      -> textstyle.json + textbox-preview.jpg
import: from textbox_style import STYLE, draw_box
"""
import json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

W, H = 1080, 1920
FONT_DIR = '/home/user/majedphotos-majed-plugins/majed-video/video-ad-editor/motion/fonts'
STYLE = {
    'font': 'ReadexPro-VF.ttf', 'weight': 'Medium', 'size': 64, 'line_gap': 18,
    'text_rgb': [255, 255, 255],
    'box_rgb': [0, 0, 0], 'box_alpha': 0.42,     # light see-through black
    'radius': 30, 'pad_x': 40, 'pad_y': 26, 'feather': 1.2,
    'y_center': 470,                              # hook position (upper third, under IG top bar)
    # Instagram Reels UI: top bar, caption/buttons at bottom, like/share column on the right
    'safe': {'top': 250, 'bottom': 470, 'left': 70, 'right': 150},
}


def font():
    f = ImageFont.truetype(os.path.join(FONT_DIR, STYLE['font']), STYLE['size'],
                           layout_engine=ImageFont.Layout.RAQM if features.check('raqm') else ImageFont.Layout.BASIC)
    try:
        f.set_variation_by_name(STYLE['weight'])
    except Exception:
        pass
    return f


def draw_box(lines, y_center=None):
    """RGBA layer WxH with the box + text. Box centre is clamped into the safe zone."""
    f = font()
    d0 = ImageDraw.Draw(Image.new('RGBA', (8, 8)))
    sizes = [d0.textbbox((0, 0), ln, font=f, direction='rtl', language='ar') for ln in lines]
    asc, desc = f.getmetrics()
    lh = asc + desc
    tw = max(b[2] - b[0] for b in sizes)
    th = lh * len(lines) + STYLE['line_gap'] * (len(lines) - 1)
    bw, bh = tw + 2 * STYLE['pad_x'], th + 2 * STYLE['pad_y']
    s = STYLE['safe']
    cx = (s['left'] + (W - s['right'])) / 2
    cy = STYLE['y_center'] if y_center is None else y_center
    cy = min(max(cy, s['top'] + bh / 2), H - s['bottom'] - bh / 2)
    x0, y0 = round(cx - bw / 2), round(cy - bh / 2)
    assert x0 >= s['left'] and x0 + bw <= W - s['right'], 'box wider than safe zone: shorten the line'

    box = Image.new('L', (W, H), 0)
    ImageDraw.Draw(box).rounded_rectangle([x0, y0, x0 + bw, y0 + bh], STYLE['radius'],
                                          fill=round(255 * STYLE['box_alpha']))
    box = box.filter(ImageFilter.GaussianBlur(STYLE['feather']))
    layer = Image.new('RGBA', (W, H), tuple(STYLE['box_rgb']) + (0,))
    layer.putalpha(box)
    txt = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt)
    y = y0 + STYLE['pad_y']
    for ln, b in zip(lines, sizes):
        w = b[2] - b[0]
        d.text((round(cx - w / 2 - b[0]), y), ln, font=f, fill=tuple(STYLE['text_rgb']) + (255,),
               direction='rtl', language='ar')
        y += lh + STYLE['line_gap']
    return Image.alpha_composite(layer, txt), (x0, y0, bw, bh)


def frame(video, t):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t:.3f}', '-i', video, '-frames:v', '1',
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    return Image.fromarray(np.frombuffer(raw, np.uint8).reshape(H, W, 3)).convert('RGBA')


def guides(im):
    s = STYLE['safe']
    g = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    red = (255, 60, 60, 90)
    d.rectangle([0, 0, W, s['top']], fill=red)
    d.rectangle([0, H - s['bottom'], W, H], fill=red)
    d.rectangle([W - s['right'], s['top'], W, H - s['bottom']], fill=red)
    d.rectangle([0, s['top'], s['left'], H - s['bottom']], fill=red)
    return Image.alpha_composite(im, g)


def main():
    video, out = sys.argv[1], sys.argv[2]
    json.dump(STYLE, open(os.path.join(out, 'textstyle.json'), 'w'), ensure_ascii=False, indent=1)
    samples = [(1.0, ['صدّق إن هذي', 'كانت مصدومة؟']),
               (10.5, ['فكّينا الباب', 'وغطّينا الداخل']),
               (22.0, ['استلمها كأنها جديدة'])]
    tiles = []
    for t, lines in samples:
        im = frame(video, t)
        layer, rect = draw_box(lines)
        clean = Image.alpha_composite(im, layer)
        tiles += [guides(clean), clean]
        print(t, 'box', rect)
    sheet = Image.new('RGB', (540 * len(tiles), 960))
    for i, tl in enumerate(tiles):
        sheet.paste(tl.convert('RGB').resize((540, 960), Image.LANCZOS), (540 * i, 0))
    sheet.save(os.path.join(out, 'textbox-preview.jpg'), quality=90)
    print('raqm', features.check('raqm'))


if __name__ == '__main__':
    main()
