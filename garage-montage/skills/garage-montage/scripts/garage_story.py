#!/usr/bin/env python3
"""Thin-callout car reel, after the owner's PPF reference: a white dot pulses on a part, a fine line rises from it and runs
level, a few words are typed on the line and stay with the part; a gold light crosses the part's own shape; shots change on
a short blurred push. One reel per car, ending on the usual fog and garage logo. Footage colours are not touched.

  garage_story.py JOB.json            write the video
  garage_story.py JOB.json --sheet    stills through every shot, to check that the dots hold their parts

JOB.json: {"out": "bmw.mp4", "tick": "clip with a clean click.mov", "music": "song.wav" (optional), "badge_y": 1240 (height of the closing logo),
  "shots": [{"clip": "a.mov", "start": .1, "speed": .7, "beats": 5, "crop": 1.0, "ref": .5, "join": false, "title": "BMW",
             "calls": [["Roof Panel Painted", [x, y], [dx, dy], from_s, to_s]], "shine": [[[x, y], ...], from_s],
             "flash": [from_s, [x, y, w, h]], "sound": "a recording for a clip that came without sound.mov"}]}
Positions are pixels of the 2160x3840 picture at clip time "ref"; from_s and to_s count from the start of the shot.
"cut": "page" on a shot: the shot before it turns over like a page, and a camera flash and a hit land on the beat.
"cut": "flash": a plain quick cut, with the same camera flash and hit on it and no page (the owner's choice).
"hits": [s, ...]: a flash with a small kick inside the shot. "sfx": {"page","flash","hit","click"}: recorded sounds for them.
"join": this shot carries straight on from the one before, without a transition. Cover plates first, or crop them out."""
import gc, json, os, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from garage_end import End
from garage_ramp import Source, probe
from garage_tour import BEAT, ENDING, FPS, H, SR, W, audio

WHITE, YELLOW, MAROON, GOLD = (255, 255, 255), (0, 205, 255), (36, 14, 107), (150, 205, 245)     # BGR
SANS = '/usr/share/fonts/opentype/inter/InterDisplay-Medium.otf'; SERIF = '/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf'
CUT = 7
eo = lambda x: 1 - (1 - min(1, max(0, x))) ** 3


def grays(path, start, n, crop):
    w, h = round(1080 * crop / 2) * 2, round(1920 * crop / 2) * 2
    vf = f'fps={FPS},scale={w}:{h}:flags=area,crop=1080:1920:0:(ih-1920)/2,format=gray'
    o = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-ss', str(start), '-i', path, '-vf', vf, '-frames:v', str(n), '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(o, np.uint8).reshape(-1, 1920, 1080)


def follow(v, k0, area):
    """similarity from frame k0 to every frame, measured on the corners inside area (a mask at 1080x1920)"""
    out = [None] * len(v); out[k0] = np.eye(3); share = 1.
    P0 = cv2.goodFeaturesToTrack(v[k0], 400, .004, 7, mask=area)
    for d in (1, -1):
        q = P0.copy(); last = np.eye(3)
        for k in range(k0 + d, len(v) if d > 0 else -1, d):
            q1, _, _ = cv2.calcOpticalFlowPyrLK(v[k - d], v[k], q, None, winSize=(31, 31), maxLevel=4)
            q2, _, _ = cv2.calcOpticalFlowPyrLK(v[k0], v[k], P0, q1.copy(), winSize=(31, 31), maxLevel=2, flags=cv2.OPTFLOW_USE_INITIAL_FLOW)     # against the reference itself, so nothing drifts
            good = np.linalg.norm((q2 - q1)[:, 0], axis=1) < 4
            use = q2 if good.sum() > 12 else q1; sel = good if good.sum() > 12 else np.ones(len(P0), bool)
            M, inl = cv2.estimateAffinePartial2D(P0[sel], use[sel], method=cv2.RANSAC, ransacReprojThreshold=2., maxIters=4000)
            if M is not None: last = np.vstack([M, [0, 0, 1]]); share = min(share, float(inl.mean()) * sel.mean())
            out[k] = last; e = cv2.transform(P0, last[:2]).astype(np.float32); bad = np.linalg.norm((e - use)[:, 0], axis=1) > 5; q = use.copy(); q[bad] = e[bad]
    a = np.array(out); pad = np.pad(a, ((3, 3), (0, 0), (0, 0)), 'edge'); g = np.array([1, 3, 6, 8, 6, 3, 1]) / 28
    return np.array([(pad[i:i + 7] * g[:, None, None]).sum(0) for i in range(len(a))]), share


class Call:
    """the dot, the line and the typed words"""
    def __init__(s, text, off, size=104):
        s.off = np.float64(off); f = ImageFont.truetype(SANS, size); s.n = len(text); s.w = int(f.getlength(text)) + 1; s.x = [f.getlength(text[:i]) for i in range(s.n + 1)]
        im = Image.new('L', (s.w + 8, int(size * 1.4)), 0); ImageDraw.Draw(im).text((0, size), text, font=f, fill=255, anchor='ls'); s.m = np.asarray(im, np.float32) / 255; s.base = size

    def draw(s, o, P, t, left):
        if t < 0 or left <= 0: return o
        out = eo(left / .22); d = 1 if s.off[0] >= 0 else -1; E = P + s.off; run = s.w + 46
        E[0] = np.clip(E[0], 80 + (run if d < 0 else 0), W - 80 - (run if d > 0 else 0)); F = E + [d * run, 0]; n = t * FPS
        lo = np.minimum(np.minimum(P, E), F) - [150, 190]; hi = np.maximum(np.maximum(P, E), F) + 150
        x0, y0, x1, y1 = max(0, int(lo[0])), max(0, int(lo[1])), min(W, int(hi[0])), min(H, int(hi[1]))
        if x1 - x0 < 9 or y1 - y0 < 9: return o
        A = np.zeros((y1 - y0, x1 - x0), np.uint8); R = A.copy(); q = lambda v: tuple(int(round(z * 16)) for z in np.float64(v) - [x0, y0])
        pop = eo(n / 7); beat = .5 + .5 * np.sin((n - 7) / 60 * 2 * np.pi * 1.3)
        cv2.circle(R, q(P), int(50 * pop * 16), 255, 7, cv2.LINE_AA, 4)                                    # maroon ring
        halo = np.zeros_like(A); cv2.circle(halo, q(P), int((26 + 15 * beat) * pop * 16), 105, -1, cv2.LINE_AA, 4); A = np.maximum(A, halo)
        cv2.circle(A, q(P), int(19 * pop * 16), 255, -1, cv2.LINE_AA, 4)
        g = eo((n - 6) / 12); h = eo((n - 16) / 20)
        if g > 0: cv2.line(A, q(P), q(P + (E - P) * g), 255, 6, cv2.LINE_AA, 4)
        if h > 0: cv2.line(A, q(E), q(E + (F - E) * h), 255, 6, cv2.LINE_AA, 4)
        a = A.astype(np.float32) / 255; c = (n - 20) * .62                                                  # letters typed so far
        if c > 0:
            tx = int((E[0] if d > 0 else F[0]) + 23 - x0); ty = int(E[1] - 34 - s.base - y0); m = s.m.copy(); i = int(min(c, s.n)); e = s.x[min(s.n, i + 1)]
            if c < s.n: m[:, int(s.x[i]):int(e) + 1] *= c - i; m[:, int(e) + 1:] = 0
            yy0, xx0 = max(0, ty), max(0, tx); hh, ww = min(m.shape[0], a.shape[0] - yy0), min(m.shape[1], a.shape[1] - xx0); a[yy0:yy0 + hh, xx0:xx0 + ww] = np.maximum(a[yy0:yy0 + hh, xx0:xx0 + ww], m[:hh, :ww])
        a *= out; r = R.astype(np.float32) / 255 * out; z = o[y0:y1, x0:x1].astype(np.float32); u = np.maximum(a, r)
        sh = np.clip(cv2.GaussianBlur(u, (0, 0), 7) * 1.5 + cv2.GaussianBlur(u, (0, 0), 30) * 1.1, 0, .72); z *= 1 - sh[..., None]   # black edge, so white reads on a bright floor
        z = z * (1 - r[..., None]) + np.float32(MAROON) * r[..., None]; z = z * (1 - a[..., None]) + np.float32(WHITE) * a[..., None]
        o[y0:y1, x0:x1] = np.clip(z + .5, 0, 255).astype(np.uint8); return o


class Title:
    """the car's name, yellow, low in the picture"""
    def __init__(s, text):
        f = ImageFont.truetype(SERIF, 190); gap = 22; w = sum(f.getlength(c) + gap for c in text); k = min(1, 1860 / w); f = ImageFont.truetype(SERIF, int(190 * k)); gap = 22 * k; w = int(sum(f.getlength(c) + gap for c in text)); im = Image.new('L', (w + 120, 330), 0); d = ImageDraw.Draw(im); x = 60
        for c in text: d.text((x, 225), c, font=f, fill=255, anchor='ls'); x += f.getlength(c) + gap
        s.a = np.asarray(im, np.float32) / 255; s.sh = np.clip(cv2.GaussianBlur(s.a, (0, 0), 9) * 1.5, 0, .8)

    def draw(s, o, t, y=3060):
        v = eo((t - .25) / .4) * eo((2.3 - t) / .35)
        if v <= 0: return o
        h, w = s.a.shape; x = (W - w) // 2; z = o[y:y + h, x:x + w].astype(np.float32); z *= 1 - (s.sh * v)[..., None]; a = (s.a * v)[..., None]
        o[y:y + h, x:x + w] = np.clip(z * (1 - a) + np.float32(YELLOW) * a + .5, 0, 255).astype(np.uint8); return o


def shine(o, poly, u):
    """a soft gold band crosses the part once; only inside its outline"""
    if u <= 0 or u >= 1: return o
    x, y, w, h = cv2.boundingRect(np.int32(poly)); x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 - x0 < 9 or y1 - y0 < 9: return o
    m = np.zeros((y1 - y0, x1 - x0), np.uint8); cv2.fillPoly(m, [np.round((poly - [x0, y0]) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4); m = cv2.GaussianBlur(m, (0, 0), 4).astype(np.float32) / 255
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); p = (xx - x) + (yy - y) * .8; L = w + h * .8; c = -.25 + 1.5 * u; b = np.exp(-((p / L - c) / .11) ** 2)
    z = o[y0:y1, x0:x1].astype(np.float32); a = (m * b * .78)[..., None]; o[y0:y1, x0:x1] = np.clip(z * (1 - a) + (np.float32(GOLD) * .86 + z * .22) * a + .5, 0, 255).astype(np.uint8); return o


def flash(f, box, v):
    """the person in the box goes bright for a moment; no outline"""
    s = cv2.resize(f, (540, 960), interpolation=cv2.INTER_AREA); m = np.zeros((960, 540), np.uint8); bg, fg = np.zeros((1, 65)), np.zeros((1, 65))
    cv2.grabCut(s, m, tuple(int(c / 4) for c in box), bg, fg, 5, cv2.GC_INIT_WITH_RECT); m = np.uint8((m == 1) | (m == 3)) * 255; n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n > 1: m = np.uint8(lab == 1 + np.argmax(st[1:, 4])) * 255
    a = (cv2.GaussianBlur(cv2.resize(m, (W, H)), (0, 0), 6).astype(np.float32) / 255 * v)[..., None]; return np.clip(f + (255 - f.astype(np.float32)) * a + .5, 0, 255).astype(np.uint8)


def push(o, q, side):
    """the blurred push at a cut: q 0 .. 1 grows towards the cut"""
    if q <= 0: return o
    z = 1 + .16 * q * q; dx = side * 260 * q * q
    o = cv2.warpAffine(o, np.float32([[z, 0, W / 2 * (1 - z) + dx], [0, z, H / 2 * (1 - z)]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return cv2.blur(o, (int(190 * q * q) | 1, int(16 * q) | 1))


TURN = 17                                     # frames the page takes to turn, ending on the beat


def page(a, b, u):
    """a turns over from right to left and uncovers b; the curl shows the back of the page"""
    u = u * u * (3 - 2 * u); R = 520; yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); d = xx - (W + 420 - u * (W + 900) + (yy - H / 2) * -.22)
    o = b.astype(np.float32) * (1 - .62 * np.exp(-np.clip(d, 0, None) / 190))[..., None]
    left = d <= -R; sh = 1 - .5 * np.exp(-np.clip(-R - d, 0, None) / 120); o[left] = a[left] * sh[left][:, None]
    c = (d <= 0) & ~left; q = np.clip(-d / R, 0, 1); back = cv2.remap(a, np.clip(xx - 2 * d, 0, 2 * W - 2 - xx), yy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.float32) * .16 + 205
    light = .62 + .5 * np.clip(np.sin(np.pi * np.clip(q * 1.06, 0, 1)), 0, 1) ** .8; o[c] = (back * light[..., None])[c]; return np.clip(o, 0, 255).astype(np.uint8)


def kick(o, k, power=1.):
    """the flash and its kick, k frames after the beat"""
    if k < 0 or k > 26: return o
    z = 1 + .085 * power * np.exp(-k / 5.5) * np.cos(k / 3.2); v = .95 * power * np.exp(-k / 3.6)
    o = cv2.warpAffine(o, np.float32([[z, 0, W / 2 * (1 - z)], [0, z, H / 2 * (1 - z)]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return np.clip(o + (255 - o.astype(np.float32)) * min(1, v) + .5, 0, 255).astype(np.uint8) if v > .01 else o


def shot(c, n, head, tail, side, only=None, pre=0):
    """frames of one shot with everything drawn on it; head and tail: whether a transition opens and closes it"""
    speed, crop, start = c.get('speed', 1.), c.get('crop', 1.), c['start']; need = int(np.ceil((n + pre) * speed)) + 2; ref = c.get('ref', .5)
    conv = lambda p: np.float64(p) * crop - [0, (H * crop - H) / 2]
    marks = [conv(k[1]) for k in c.get('calls', [])]; poly = conv(c['shine'][0]) if 'shine' in c else None; tracks = []; v = None
    first = min(start, ref); shift = int(round((start - first) * FPS))
    if marks or poly is not None:
        v = grays(c['clip'], first, max(need + shift, int((ref - first) * FPS) + 2), crop); k0 = min(int(round((ref - first) * FPS)), len(v) - 1)
        for g in marks + ([poly] if poly is not None else []):
            area = np.zeros((1920, 1080), np.uint8)
            if g.ndim == 1: cv2.circle(area, tuple(int(a / 2) for a in g), c.get('reach', 190), 255, -1)
            else: cv2.fillPoly(area, [np.int32(g / 2)], 255); area = cv2.dilate(area, np.ones((41, 41), np.uint8))
            M, w = follow(v, k0, area); tracks.append(M); print('   ', 'dot' if g.ndim == 1 else 'part', 'held by', f'{w:.0%}', 'of its corners', flush=True)

    def at(M, g, p):
        i = int(p) + shift; a = p - int(p); m = M[min(i, len(M) - 1)] * (1 - a) + M[min(i + 1, len(M) - 1)] * a
        return (np.atleast_2d(g) / 2 @ m[:2, :2].T + m[:2, 2]) * 2
    calls = [Call(k[0], k[2], c.get('size', 120)) for k in c.get('calls', [])]; title = Title(c['title']) if 'title' in c else None; src = Source(c['clip'], start, crop)
    del v
    try:
        for k in range(-pre, n):
            t = k / FPS; p = (k + pre) * speed
            if only is not None and k not in only: src.frame(int(p)); continue
            f = src.frame(int(round(p))) if speed >= .97 else src.between(p)
            u = max(k, 0) / n; z = 1.01 + .05 * (u if side > 0 else 1 - u); S = np.float32([[z, 0, W / 2 * (1 - z)], [0, z, H / 2 * (1 - z)]])
            if 'flash' in c and 0 <= t - c['flash'][0] < .34: f = flash(f, c['flash'][1], .62 * np.sin(np.pi * (t - c['flash'][0]) / .34) ** 2)
            o = cv2.warpAffine(f, S, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT); cam = lambda q: q @ S[:, :2].T + S[:, 2]
            if poly is not None: o = shine(o, cam(at(tracks[-1], poly, p)), (t - c['shine'][1]) / .85)
            for q, d, g, M in zip(c.get('calls', []), calls, marks, tracks): o = d.draw(o, cam(at(M, g, p))[0], t - q[3], q[4] - t)
            for q in c.get('hits', []): o = kick(o, k - int(round(q * FPS)), .62)
            if title: o = title.draw(o, t)
            closing = tail and n - 1 - k < CUT; opening = head and k < 4
            yield push(o, 1 - (n - 1 - k) / CUT if closing else 1 - k / 4 if opening else 0, side if closing else -side)
    finally: src.close()


def sound(job, edges, total, out):
    """real garage sound only: each clip's own recording under its shot, its loudest moment on the cut, and a recorded click
    for the dot and the typing"""
    L = int(total * SR); Y = np.zeros((L, 2)); x = audio(job['tick']); e = np.abs(np.diff(x.max(1), prepend=0)); e[:SR // 10] = 0; i = max(0, int(np.argmax(e)) - int(.004 * SR)); tick = x[i:i + int(.09 * SR)].copy(); tick *= np.linspace(1, 0, len(tick))[:, None] ** 2; tick /= max(np.abs(tick).max(), 1e-6)

    def put(s, t, g):
        k = max(0, int(t * SR)); m = min(len(s), L - k)
        if m > 0: Y[k:k + m] += s[:m] * g
    fx = {}
    for n_, f in job.get('sfx', {}).items():
        z = audio(f); i = int(np.argmax(np.abs(z).max(1))); z = z / max(np.abs(z).max(), 1e-6); fx[n_] = (z, i / SR)     # placed by their loudest moment

    def land(name, t, g):
        if name in fx: z, at = fx[name]; w = z[max(0, int((at - .5) * SR)):int((at + 1.6) * SR)]; put(w, t - min(at, .5), g)
    for j, c in enumerate(job['shots']):
        for q in c.get('hits', []): land('flash', edges[j] + q, .5); land('click', edges[j] + q, .55); land('hit', edges[j] + q, .3)
        if c.get('cut') == 'page': land('page', edges[j] - .13, .8)
        if c.get('cut') in ('page', 'flash'): land('flash', edges[j] + .01, .55); land('hit', edges[j], .85)
        t0, t1 = edges[j], edges[j + 1]; x = audio(c.get('sound', c['clip']))
        if len(x) > SR // 2:
            n = int((t1 - t0) * SR); b = x[int(c['start'] * SR):]; b = np.concatenate([b] + [b[::-1], b] * (n // max(1, len(b)) + 1))[:n].copy() if len(b) > SR // 4 else np.zeros((n, 2)); r = np.sqrt((b ** 2).mean()); a = int(.05 * SR); b[:a] *= np.linspace(0, 1, a)[:, None]; b[-a:] *= np.linspace(1, 0, a)[:, None]; put(b, t0, min(3., .05 / max(r, 1e-5)))
            if j and not c.get('join') and not ('hit' in fx and c.get('cut') in ('page', 'flash')):
                env = np.convolve(np.abs(x).max(1), np.ones(480) / 480, 'same'); i = max(0, int(np.argmax(env)) - int(.1 * SR)); s = x[i:i + int(.45 * SR)].copy(); a = min(int(.08 * SR), len(s)); s[:a] *= np.linspace(0, 1, a)[:, None]; s[-a:] *= np.linspace(1, 0, a)[:, None]; put(s, t0 - .1, .5 / max(np.abs(s).max(), 1e-6))
        for q in c.get('calls', []):
            put(tick, t0 + q[3], .42)
            for m in range(0, len(q[0]), 3): put(tick, t0 + q[3] + (20 + m / .62) / FPS, .13)
    if job.get('music'): s = audio(job['music'])[int(.25 * SR):]; m = min(L, len(s)); Y *= .8; Y[:m] += s[:m] * .7 / np.abs(s).max()
    Y = np.tanh(Y); n = int(.05 * SR); Y[-n:] *= np.linspace(1, 0, n)[:, None]
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-', out], input=Y.astype(np.float32).tobytes(), check=True)


def main():
    job = json.load(open(sys.argv[1])); S = job['shots']; edges = [int(round(b * BEAT * FPS)) for b in np.cumsum([0] + [c['beats'] for c in S])]; total = edges[-1] / FPS; sheet = '--sheet' in sys.argv
    for c, a, b in zip(S, edges, edges[1:]):
        need, dur = c['start'] + ((b - a) + (TURN if c.get('cut') == 'page' else 0)) / FPS * c.get('speed', 1.), probe(c['clip'])
        if need > dur + .03: sys.exit(f"{c['clip']}: needs {need:.2f} s of {dur:.2f} s")
    print(job['out'], round(total, 2), 's'); end = End(badge_y=job.get('badge_y', 1240)); end_from = total - ENDING; rows = []
    if not sheet:
        silent, wav = job['out'] + '.video.mp4', job['out'] + '.wav'
        enc = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-c:v', 'libx264', '-preset', 'medium', '-threads', '3', '-rc-lookahead', '12', '-b:v', '68M', '-minrate', '52M', '-maxrate', '90M', '-bufsize', '90M', '-pix_fmt', 'yuv420p', silent], stdin=subprocess.PIPE)
    for i, c in enumerate(S):
        n = edges[i + 1] - edges[i]; print(' ', os.path.basename(c['clip']), flush=True); turn = i > 0 and c.get('cut') == 'page'; snap = i > 0 and c.get('cut') == 'flash'; off = i + 1 < len(S) and S[i + 1].get('cut') == 'page'; tail = i + 1 < len(S) and not S[i + 1].get('join') and S[i + 1].get('cut') not in ('page', 'flash'); head = i > 0 and not c.get('join') and not turn and not snap
        only = sorted({int(n * q) for q in (.02, .14, .26, .38, .5, .62, .74, .86)} | {n - 2}) if sheet else None; row = []
        pre = TURN if turn and not sheet else 0; gen = shot(c, n, head, tail, -1 if i % 2 else 1, only, pre); keep = []
        for k in only or range(-pre, n):
            o = next(gen)
            if k < 0: enc.stdin.write(page(held[k + pre], o, (k + pre + .5) / pre).tobytes()); continue
            if turn or snap: o = kick(o, k)
            t = (edges[i] + k) / FPS
            if t >= end_from: o = end.draw(o, t - end_from)
            if sheet: row.append(cv2.resize(o, (270, 480), interpolation=cv2.INTER_AREA))
            elif off and k >= n - TURN: keep.append(o)
            else: enc.stdin.write(o.tobytes())
        held = keep
        gen.close(); del gen, o; gc.collect()
        if sheet: rows.append(np.hstack(row))
    if sheet: cv2.imwrite(os.path.splitext(job['out'])[0] + '-sheet.jpg', np.vstack(rows)); return
    enc.stdin.close()
    if enc.wait(): sys.exit('the encoder stopped')
    sound(job, [e / FPS for e in edges], total, wav)
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', silent, '-i', wav, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', job['out']], check=True); os.remove(silent); os.remove(wav); print('wrote', job['out'])


if __name__ == '__main__':
    main()
