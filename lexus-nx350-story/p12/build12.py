#!/usr/bin/env python3
"""Lexus NX reel, clean cut (owner feedback on build11):
  - every clip used ONCE, played forward, full original framing (4K -> 1080x1920, no digital zoom, no crop)
  - no pixel words, no picture-in-picture card, no badge close-up, no Instagram handle / end card
  - official 3D Lexus logo intro on IMG_7004 kept, hard cuts on the beat of LOCKED IN
  - light see-through black over the background only (car / part stays full bright) so the car stands out
  - text comes later (owner will send fonts + colours)

usage: build12.py <list.txt> <out.mp4> [--bare]     (--bare = hero without the logo, for 51_real_check --src)
       build12.py <list.txt> --mattes                (rembg car masks for every shot -> mattes12.npz)
"""
import json, os, subprocess, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
SP = os.path.dirname(HERE)
P11 = os.path.join(SP, 'p11')
sys.path.insert(0, P11)
import build11 as B  # noqa: E402  (ffread, grade, make_audio)

W, H, FPS = 1080, 1920, 30
MW, MH = 540, 960
HERO_N = 128                                  # logo intro frames (IMG_7004 0-4.27 s)
ORDER = [('6399', 0.30), ('6289', 0.15), ('6287', 0.20), ('6288', 0.00), ('6290', 0.20), ('6449', 0.25),
         ('6448', 0.25), ('6291', 0.25), ('6357', 0.20), ('6358', 0.25), ('6450', 0.40)]
BEATS_PER = [4, 3, 3, 3, 3, 3, 3, 3, 3, 3, 4]
DIM = 0.36                                    # background darkening (0 = none)
MATTES = os.path.join(HERE, 'mattes12.npz')


def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                          '-of', 'csv=p=0', p]))


def plan(src):
    bt = json.load(open(os.path.join(SP, 'mu/beats.json')))['beats']
    vb = [b - B.SONG_SS for b in bt if b - B.SONG_SS > 0]
    k = int(np.argmin([abs(x - HERO_N / FPS) for x in vb]))
    shots, a, carry = [('hero', 0.0, 0, HERO_N)], HERO_N, 0
    for (sid, ss), nb in zip(ORDER, BEATS_PER):
        k += nb
        b = round(vb[k] * FPS) + carry
        avail = int((dur(src[sid]) - ss) * FPS) - 1
        n, carry = b - a, 0
        if n > avail:
            carry, n = n - avail, avail
        shots.append((sid, ss, a, a + n))
        a += n
    return shots, a


def make_mattes(src, shots):
    from rembg import remove, new_session
    S = new_session('isnet-general-use')
    out = {'hero': np.load(os.path.join(P11, 'mattes.npz'))['m1'][:HERO_N]}
    for sid, ss, a, b in shots[1:]:
        fs = B.ffread(src[sid], ss, b - a, size=(MW, MH))
        ms = []
        for f in fs:
            m = np.asarray(remove(f[..., ::-1].copy(), session=S, only_mask=True)).astype(np.float32) / 255
            ms.append(np.clip((m - 0.25) / 0.5, 0, 1))
        x = np.stack(ms)
        y = x.copy()                                         # 5-tap temporal smoothing: no edge shimmer
        for i in range(len(x)):
            lo, hi = max(0, i - 2), min(len(x), i + 3)
            y[i] = x[lo:hi].mean(0)
        out[sid] = (y * 255).astype(np.uint8)
        print('matte', sid, len(fs), 'fg', round(float(y.mean()), 2), flush=True)
    np.savez_compressed(MATTES, **out)


NO_DIM = {'6448', '6449', '6450'}             # close-ups: the car fills the frame, nothing to darken


def fill_holes(a):
    """door openings / windows inside the car stay bright: anything not reachable from the border is car."""
    bw = (a > 0.5).astype(np.uint8)
    ff = bw.copy()
    pad = np.zeros((bw.shape[0] + 2, bw.shape[1] + 2), np.uint8)
    for x, y in ((0, 0), (bw.shape[1] - 1, 0), (0, bw.shape[0] - 1), (bw.shape[1] - 1, bw.shape[0] - 1)):
        if ff[y, x] == 0:
            cv2.floodFill(ff, pad, (x, y), 2)
    holes = (ff == 0).astype(np.float32)
    return np.maximum(a, holes)


def bg_dim(m, extra=None):
    """car mask (MHxMW uint8) -> per-pixel gain at full size. Soft wide edge, so it reads as light falloff."""
    a = fill_holes(m.astype(np.float32) / 255)
    a = cv2.erode(a, np.ones((7, 7), np.uint8))    # shadow reaches onto the car edge: no bright ring
    a = cv2.GaussianBlur(a, (0, 0), 5)
    a = cv2.resize(a, (W, H), interpolation=cv2.INTER_CUBIC)
    if extra is not None:
        a = np.maximum(a, extra)
    return 1 - DIM * (1 - np.clip(a, 0, 1))


def main():
    lst = sys.argv[1]
    src = dict(l.strip().split(' ', 1) for l in open(lst) if l.strip())
    shots, total = plan(src)
    if '--mattes' in sys.argv:
        make_mattes(src, shots)
        return
    out = sys.argv[2]
    bare = '--bare' in sys.argv
    mats = np.load(MATTES)
    B.TOTAL = total
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}',
                            '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '14',
                            '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709',
                            '-color_trc', 'bt709', out + '.v.mp4'], stdin=subprocess.PIPE)
    for sid, ss, a, b in shots:
        n = b - a
        if sid == 'hero':
            fs = B.ffread(os.path.join(P11, 'cheroc.mp4' if bare else 'lg/logohero.mp4'), 0, n)
            plain = B.ffread(os.path.join(P11, 'cheroc.mp4'), 0, n)
        else:
            fs = B.ffread(src[sid], ss, n)
        assert len(fs) == n, (sid, len(fs), n)
        M = mats[sid].copy()
        cov = M.reshape(len(M), -1).mean(1)
        good = cov >= 0.7 * np.median(cov)            # rembg sometimes loses the car for a few frames:
        gi = np.flatnonzero(good)                      # hold the nearest good mask instead
        for j in np.flatnonzero(~good):
            M[j] = M[gi[np.argmin(np.abs(gi - j))]]
        for k, f in enumerate(fs):
            extra = None
            if sid == 'hero' and not bare:              # the logo itself stays bright
                d = np.abs(f.astype(np.float32) - plain[k].astype(np.float32)).max(2)
                extra = cv2.GaussianBlur(np.clip(d / 40, 0, 1), (0, 0), 1.0)
            fade = 1.0
            if sid in NO_DIM:
                fade = 0.0
            g = 1 - (1 - bg_dim(M[k], extra)) * fade
            img = B.grade(f).astype(np.float32) * g[..., None]
            enc.stdin.write(np.clip(img + 0.5, 0, 255).astype(np.uint8).tobytes())
        print(f'{sid:5s} {a / FPS:6.2f}-{b / FPS:6.2f}s  src {ss:.2f}-{ss + n / FPS:.2f}', flush=True)
    enc.stdin.close()
    enc.wait()
    B.make_audio(os.path.join(SP, 'mu/song.wav'), out + '.wav', bare)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', out + '.v.mp4', '-i', out + '.wav', '-map', '0:v',
                    '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-t', f'{total / FPS:.4f}',
                    '-movflags', '+faststart', out], check=True)
    json.dump({'shots': shots, 'total': total / FPS}, open(out + '.json', 'w'), indent=1)
    print('done', out, total / FPS)


if __name__ == '__main__':
    main()
