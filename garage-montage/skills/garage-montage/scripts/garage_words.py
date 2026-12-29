#!/usr/bin/env python3
"""The owner gives the words, this puts them on his clips: a light zoom on every shot, the car or the job in yellow, the work under it in
white, each line on a beat, then the fixed ending. No other effect, so a customer reads the job at a glance.
  python3 garage_words.py SPEC.json OUT.jpg --sheet          one frame per shot, all words up
  python3 garage_words.py SPEC.json OUT.mp4 [--part A B]     4K 60 fps (A, B: frames)
SPEC.json: {"beat": 0.4, "phase": 0.0, "song": "song.wav",
 "shots": [{"clip": "covered.mp4", "start": 0.5, "beats": 6, "zoom": 1.0, "cx": 1080, "cy": 1920, "words": ["SUPRA", "WING FITTED", "PARTS PAINTED"]}]}
The first line of words is yellow, the others white; at most three lines. Clips must already have their plates covered (garage_plate.py)."""
import sys, os, json, subprocess; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, cv2, garage_plate as g, garage_year as Y
from garage_end import End
W, H = 2160, 3840; TAIL = 2.4; YELLOW, WHITE = (0, 205, 255), (255, 255, 255); LINES = ((290, 3040), (205, 3300), (205, 3530))   # cap height, middle
eo = lambda x: 1 - (1 - min(1, max(0, x))) ** 3
class Line:
    def __init__(s, text, cap, cy, col, t):
        q = sum(Y.fit(text.upper(), cap, 1900), []); q = [p + [0, cy - Y.CY] for p in q]; a = np.concatenate(q); s.t, s.col = t, np.float32(col); s.x, s.y = max(0, int(a[:, 0].min() - 60)), int(a[:, 1].min() - 60)
        m = np.zeros((int(a[:, 1].max() + 80) - s.y, min(W, int(a[:, 0].max() + 70)) - s.x), np.uint8); cv2.fillPoly(m, [np.round((p - [s.x, s.y]) * 16).astype(np.int32) for p in q], 255, cv2.LINE_AA, 4); m = m.astype(np.float32) / 255
        s.m = m[..., None]; s.sh = np.clip(cv2.GaussianBlur(np.roll(m, (8, 5), (0, 1)), (0, 0), 9) * .62 + cv2.GaussianBlur(np.roll(m, (4, 3), (0, 1)), (0, 0), 2.5) * .35, 0, .8)[..., None]
    def draw(s, f, t, left):
        if t < s.t or left <= 0: return
        a = min(1, (t - s.t) / .07) * min(1, left / .10); y = s.y + int(round(34 * (1 - eo((t - s.t) / .16)))); h, w = s.m.shape[:2]; h = min(h, H - y); z = f[y:y + h, s.x:s.x + w].astype(np.float32) * (1 - s.sh[:h] * a); m = s.m[:h] * a; f[y:y + h, s.x:s.x + w] = (z * (1 - m) + s.col * m + .5).astype(np.uint8)
class Film:
    def __init__(s, spec, base):
        s.p = lambda n: n if os.path.isabs(n) else os.path.join(base, n); b, ph = spec['beat'], spec.get('phase', 0.); s.S = []; k = 0
        for i, q in enumerate(spec['shots']):
            t0 = 0. if i == 0 else ph + b * k; k += q['beats']; L = [Line(w, *LINES[j], WHITE if j else YELLOW, 0. if i == j == 0 else t0 + (.5 + j) * b) for j, w in enumerate(q.get('words', [])[:3])]; s.S.append((t0, ph + b * k, q, L))
        s.T = s.S[-1][1] + TAIL; s.N = int(round(s.T * 60)); s.k = None; s.E = End(badge_y=spec.get('badge_y', 1240)); s.spec = spec
    def frame(s, n, still=None):
        t = n / 60 + 1e-4; i = max(j for j, x in enumerate(s.S) if x[0] <= t); t0, t1, q, L = s.S[i]; last = i == len(s.S) - 1; end = s.T if last else t1
        if s.k != i:
            s.k = i; c = g.Clip(s.p(q['clip'])); d = float(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=duration', '-of', 'csv=p=0', s.p(q['clip'])], capture_output=True, text=True).stdout.strip().strip(',')); st = q.get('start', 0.); s.v = min(1., max(.3, (d - st - .05) / (end - t0))); s.fps = c.fps; s.it = c.read(w=W, h=H, start=int(st * c.fps)); s.i = -1; s.f = None
        k = int((t - t0) * s.v * s.fps + 1e-6)
        while s.i < k:
            try: _, s.f = next(s.it)
            except StopIteration: pass
            s.i += 1
        p = (t - t0) / (end - t0); z = q.get('zoom', 1.) * (1.004 + .08 * (p if i % 2 == 0 else 1 - p)); cx = min(max(q.get('cx', 1080), W / 2 / z), W - W / 2 / z); cy = min(max(q.get('cy', 1920), H / 2 / z), H - H / 2 / z)
        f = cv2.warpAffine(s.f, np.float32([[z, 0, W / 2 - z * cx], [0, z, H / 2 - z * cy]]), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        for x in L: x.draw(f, t, t1 - t if still is None else 1.)
        return s.E.draw(f, t - t1) if last and t >= t1 else f
if __name__ == '__main__':
    j = json.load(open(sys.argv[1])); F = Film(j, os.path.dirname(os.path.abspath(sys.argv[1]))); out = sys.argv[2]
    if '--sheet' in sys.argv:
        R = [cv2.resize(F.frame(int((a + (b - a) * .85) * 60)), (360, 640), interpolation=cv2.INTER_AREA) for a, b, _, _ in F.S] + [cv2.resize(F.frame(F.N - 12), (360, 640), interpolation=cv2.INTER_AREA)]; cv2.imwrite(out, np.hstack(R)); print(F.N, 'frames', round(F.T, 2), 's'); sys.exit()
    k = sys.argv.index('--part') if '--part' in sys.argv else 0; a, b = (int(sys.argv[k + 1]), int(sys.argv[k + 2])) if k else (0, F.N); song = ['-ss', f'{a/60:.4f}', '-i', F.p(j['song'])] if j.get('song') and not k else []
    e = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', '60', '-i', '-', *song, '-map', '0:v', *(['-map', '1:a', '-c:a', 'aac', '-b:a', '320k', '-t', f'{F.T:.4f}'] if song else []), '-vf', 'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p', '-c:v', 'libx265', '-preset', 'fast', '-crf', '12', '-tag:v', 'hvc1', '-x265-params', 'log-level=error:open-gop=0:keyint=60:rc-lookahead=15:pools=2:frame-threads=1:aq-mode=3:vbv-maxrate=70000:vbv-bufsize=70000:colorprim=bt709:transfer=bt709:colormatrix=bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    for n in range(a, b): e.stdin.write(F.frame(n).tobytes())
    e.stdin.close(); print(b - a, 'frames, rc', e.wait())
