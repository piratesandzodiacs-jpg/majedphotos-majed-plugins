#!/usr/bin/env python3
"""Speed-ramp reel: each shot arrives fast, drops to a smooth slow motion (optical flow), then rushes into the next cut,
where a short zoom and light blur carry the speed across. Every cut sits on a beat of the garage song, each shot keeps its
own length, and the reel ends on the usual fog and garage logo. Footage colours are not touched.

  garage_ramp.py JOB.json            write the video
  garage_ramp.py JOB.json --plan     print the source time each shot uses, without rendering

JOB.json: {"song": "song.wav", "out": "final_edit.mp4", "shots": [["clip.mp4", start_seconds, beats], ...]}"""
import json, os, subprocess, sys
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from garage_end import End
from garage_tour import BEAT, ENDING, FPS, H, W, mark, mix, stamp

SLOW, IN, OUT = .45, 2.4, 3.2      # speed in the middle of a shot, as it arrives, and at the cut
CUT = 7                            # frames on each side of a cut that carry the zoom and blur


def smooth(x):
    x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


def ramp(n, first, last):
    """source frames passed at each of n output frames"""
    u = (np.arange(n) + .5) / n; v = np.full(n, SLOW)
    if not first: v += (IN - SLOW) * (1 - smooth(u / .18))
    if not last: v += (OUT - SLOW) * smooth((u - .62) / .38) ** 1.6
    return v


def probe(p):
    o = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'format=duration', '-of', 'json', p], capture_output=True, check=True).stdout
    return float(json.loads(o)['format']['duration'])


class Source:
    def __init__(s, path, start, crop=1.):
        """crop over 1 enlarges the picture and keeps its left side, to leave out something at the right edge"""
        w, h = round(W * crop / 2) * 2, round(H * crop / 2) * 2
        vf = f'fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}:0:(ih-{H})/2' if crop > 1 else f'fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}'
        s.p = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-ss', str(start), '-i', path, '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
        s.buf, s.got, s.flows = {}, -1, {}
        s.dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        s.grid = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))

    def frame(s, i):
        while s.got < i:
            b = s.p.stdout.read(W * H * 3)
            if len(b) < W * H * 3: break
            s.got += 1; s.buf[s.got] = np.frombuffer(b, np.uint8).reshape(H, W, 3); s.buf.pop(s.got - 8, None)
        return s.buf[min(i, s.got)]

    def between(s, pos):
        """the picture at a fractional source frame, moved along the optical flow instead of repeated"""
        i = int(pos); a = pos - i
        A = s.frame(i); B = s.frame(i + 1)
        if a < .04 or A is B: return A
        if a > .96: return B
        if i not in s.flows:
            g = [cv2.cvtColor(cv2.resize(f, (W // 4, H // 4), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for f in (A, B)]
            s.flows = {i: (s.dis.calc(g[0], g[1], None), s.dis.calc(g[1], g[0], None))}
        out = []
        for img, fl, t in ((A, s.flows[i][0], a), (B, s.flows[i][1], 1 - a)):
            f = cv2.resize(fl, (W, H), interpolation=cv2.INTER_LINEAR) * 4
            out.append(cv2.remap(img, s.grid[0] - t * f[..., 0], s.grid[1] - t * f[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE))
        return cv2.addWeighted(out[0], 1 - a, out[1], a, 0)

    def close(s):
        s.p.kill(); s.p.wait()


def shot(path, start, n, first, last):
    v = ramp(n, first, last); pos = np.concatenate([[0], np.cumsum(v)[:-1]]); src = Source(path, start)
    for k in range(n):
        if v[k] > 1.15:                                   # fast: a light shutter across the frames passed
            m = int(min(4, np.ceil(v[k])))
            acc = sum(src.frame(int(pos[k] + v[k] * .6 * q / m)).astype(np.uint16) for q in range(m))
            f = (acc // m).astype(np.uint8)
        else:
            f = src.between(float(pos[k]))
        e_in = 0 if first else max(0, 1 - k / CUT)
        e_out = 0 if last else max(0, 1 - (n - 1 - k) / CUT)
        z = 1.015 + .03 * k / n + .14 * e_in ** 2 + .14 * e_out ** 2
        o = cv2.warpAffine(f, np.float32([[z, 0, W / 2 * (1 - z)], [0, z, H / 2 * (1 - z)]]), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        q = max(e_in, e_out)
        if q > .1: o = cv2.blur(o, (int(24 * q) | 1, int(70 * q) | 1))
        yield o
    src.close()


def main():
    job = json.load(open(sys.argv[1])); shots = job['shots']
    edges = [int(round(b * BEAT * FPS)) for b in np.cumsum([0] + [s[2] for s in shots])]; total = edges[-1] / FPS
    for i, (path, start, _) in enumerate(shots):
        n = edges[i + 1] - edges[i]; need = ramp(n, i == 0, i == len(shots) - 1).sum() / FPS; dur = probe(path)
        print(f'{i + 1:2d} {os.path.basename(path)[:34]:34s} out {n / FPS:.2f}s  uses {start:.2f}-{start + need:.2f} of {dur:.2f}s')
        if start + need > dur: sys.exit('the clip is too short for its shot')
    if '--plan' in sys.argv: return
    silent = job['out'] + '.video.mp4'; wav = job['out'] + '.wav'
    enc = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-maxrate', '110M', '-bufsize', '200M', '-pix_fmt', 'yuv420p', silent], stdin=subprocess.PIPE)
    end = End(badge_y=1240); end_from = total - ENDING; m = mark()
    for i, (path, start, _) in enumerate(shots):
        n = edges[i + 1] - edges[i]
        for k, f in enumerate(shot(path, start, n, i == 0, i == len(shots) - 1)):
            t = (edges[i] + k) / FPS
            if t >= end_from: o = end.draw(f, t - end_from)
            else: o = stamp(f, m)
            enc.stdin.write(o.tobytes())
    enc.stdin.close(); enc.wait()
    mix(job, [e / FPS for e in edges[:-1]], total, wav)
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', silent, '-i', wav, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', job['out']], check=True)
    os.remove(silent); os.remove(wav); print('wrote', job['out'], round(total, 2), 's')


if __name__ == '__main__':
    main()
