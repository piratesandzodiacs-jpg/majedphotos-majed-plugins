#!/usr/bin/env python3
"""Per-frame car masks for the two text shots, so the words can sit behind the car.
usage: mattes.py <list.txt> <cheroc.mp4> <out.npz>
  m1: hero shot (cheroc.mp4, 128 frames)   m2: IMG_6399 from 0.30 s (139 frames)   both 540x960 uint8
"""
import subprocess, sys
import numpy as np, cv2
from rembg import remove, new_session

W, H = 540, 960
lst, hero, out = sys.argv[1:4]
src = dict(l.strip().split(' ', 1) for l in open(lst) if l.strip())
S = new_session('isnet-general-use')


def frames(path, ss, n):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{ss:.3f}', '-i', path, '-vf', f'fps=30,scale={W}:{H}',
                          '-frames:v', str(n), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)


def matte(fs, tag):
    ms = []
    for i, f in enumerate(fs):
        m = np.asarray(remove(f, session=S, only_mask=True)).astype(np.float32) / 255
        m = np.clip((m - 0.25) / 0.5, 0, 1)
        ms.append((cv2.GaussianBlur(m, (0, 0), 1.2) * 255).astype(np.uint8))
        if i % 20 == 0:
            print(tag, i, len(fs), flush=True)
    # light temporal smoothing so the edge does not shimmer
    a = np.stack(ms).astype(np.float32)
    b = a.copy()
    b[1:-1] = 0.25 * a[:-2] + 0.5 * a[1:-1] + 0.25 * a[2:]
    return b.astype(np.uint8)


m1 = matte(frames(hero, 0, 128), 'hero')
m2 = matte(frames(src['6399'], 0.30, 139), '6399')
np.savez_compressed(out, m1=m1, m2=m2)
print('done', m1.shape, m2.shape)
