#!/usr/bin/env python3
"""Garage tour reel: a car first, a burst of very short shots with a negative flash on each, then straight cuts on the beat
with only a slow moving camera, a small garage logo held at the bottom, and the usual fog-and-logo ending on the last car.
Footage colours are not touched; the only change is the few inverted frames of the flash.

  garage_tour.py JOB.json            write the video
  garage_tour.py JOB.json --sheet    one still per shot, to check framing first

JOB.json: {"song": "song.wav", "out": "tour.mp4", "shots": [["clip.mp4", start_seconds, beats, "flash"?], ...]}
The first and last shots must show a car. Cover plates first with garage_plate.py.
Sound: the song from its first beat, and at every change of shot the loudest moment of the incoming clip's own recording."""
import json, os, subprocess, sys
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); ASSETS = os.path.join(os.path.dirname(HERE), 'assets'); sys.path.insert(0, HERE)
from garage_end import End

W, H, FPS, SR = 2160, 3840, 60, 48000
BEAT, LEAD, ENDING = .5882, .25, 2.4          # the garage song; LEAD is the silence before its first beat
FLASH = 4                                     # inverted frames at the start of a flashed shot


def read(path, start, n):
    vf = f'scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},fps={FPS}'
    p = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-ss', str(start), '-i', path, '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
    last = None
    for _ in range(n):
        b = p.stdout.read(W * H * 3)
        if len(b) == W * H * 3: last = np.frombuffer(b, np.uint8).reshape(H, W, 3)
        if last is None: sys.exit(f'nothing to read in {path}')
        yield last
    p.kill(); p.wait()


def move(f, i, u):
    """a slow push and tilt, the direction alternating by shot; nothing happens at the cut itself"""
    d = -1 if i % 2 else 1
    z = 1.04 + .11 * (u if d > 0 else 1 - u); ang = d * (1.6 - 3.2 * u)
    M = cv2.getRotationMatrix2D((W / 2, H / 2), ang, z)
    return cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)


def mark():
    """the garage logo, small, with a soft shadow so it reads on bright floors"""
    a = cv2.imread(os.path.join(ASSETS, 'logo-wide.png'), cv2.IMREAD_UNCHANGED)
    ys, xs = np.nonzero(a[..., 3] > 8); a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    w = 560; a = cv2.resize(a, (w, round(a.shape[0] * w / a.shape[1])), interpolation=cv2.INTER_AREA)
    a = cv2.copyMakeBorder(a, 40, 40, 40, 40, cv2.BORDER_CONSTANT).astype(np.float32)
    al = a[..., 3:] / 255; sh = cv2.GaussianBlur(al, (0, 0), 14)[..., None] * .6
    return a[..., :3] * al, al + sh * (1 - al)


def stamp(f, m):
    rgb, al = m; h, w = al.shape[:2]; y, x = 3470 - h // 2, (W - w) // 2
    f[y:y + h, x:x + w] = np.clip(f[y:y + h, x:x + w] * (1 - al) + rgb + .5, 0, 255).astype(np.uint8)
    return f


def audio(path):
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-i', path, '-vn', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-']
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.float32).reshape(-1, 2).astype(float)


def mix(job, cuts, total, out):
    L = int(total * SR); song = audio(job['song'])[int(LEAD * SR):]
    Y = np.zeros((L, 2)); n = min(L, len(song)); Y[:n] = song[:n]; Y *= .72 / np.abs(Y).max()
    for (path, *_), t in zip(job['shots'][1:], cuts[1:]):
        x = audio(path)
        if len(x) < SR // 2: continue
        e = np.convolve(np.abs(x).max(1), np.ones(480) / 480, 'same'); j = max(0, int(np.argmax(e)) - int(.1 * SR))
        s = x[j:j + int(.45 * SR)].copy(); a = min(int(.08 * SR), len(s))
        s[:a] *= np.linspace(0, 1, a)[:, None]; s[-a:] *= np.linspace(1, 0, a)[:, None]
        s *= .34 / max(np.abs(s).max(), 1e-6); k = max(0, int((t - .1) * SR)); m = min(len(s), L - k); Y[k:k + m] += s[:m]
    Y = np.tanh(Y * 1.1) * .86; n = int(.04 * SR); Y[-n:] *= np.linspace(1, 0, n)[:, None]
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-', out], input=Y.astype(np.float32).tobytes(), check=True)


def main():
    job = json.load(open(sys.argv[1])); shots = job['shots']
    beats = np.cumsum([0] + [s[2] for s in shots]); edges = [int(round(b * BEAT * FPS)) for b in beats]; total = edges[-1] / FPS
    m = mark()
    if '--sheet' in sys.argv:
        tiles = []
        for i, (path, start, *_) in enumerate(shots):
            n = edges[i + 1] - edges[i]
            for f in read(path, start, n // 2 + 1): pass
            tiles.append(cv2.resize(stamp(move(f, i, .5), m), (360, 640), interpolation=cv2.INTER_AREA))
        cv2.imwrite(os.path.splitext(job['out'])[0] + '-sheet.jpg', np.hstack(tiles)); return
    silent = job['out'] + '.video.mp4'; wav = job['out'] + '.wav'
    enc = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-c:v', 'libx265', '-preset', 'fast', '-b:v', '62M', '-maxrate', '90M', '-bufsize', '124M', '-x265-params', 'log-level=error:rc-lookahead=12:frame-threads=2', '-pix_fmt', 'yuv420p', '-tag:v', 'hvc1', silent], stdin=subprocess.PIPE)
    end = End(badge_y=1240); end_from = total - ENDING
    for i, (path, start, _, *fx) in enumerate(shots):
        n = edges[i + 1] - edges[i]
        for k, f in enumerate(read(path, start, n)):
            t = (edges[i] + k) / FPS
            o = move(f, i, k / n)
            if 'flash' in fx and k < FLASH: o = 255 - o
            o = end.draw(o, t - end_from) if t >= end_from else stamp(o, m)
            enc.stdin.write(o.tobytes())
    enc.stdin.close(); enc.wait()
    mix(job, [e / FPS for e in edges[:-1]], total, wav)
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', silent, '-i', wav, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', '-tag:v', 'hvc1', job['out']], check=True)
    os.remove(silent); os.remove(wav); print('wrote', job['out'], round(total, 2), 's')


if __name__ == '__main__':
    main()
