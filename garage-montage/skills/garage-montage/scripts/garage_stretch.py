#!/usr/bin/env python3
"""The owner's pixel stretch style, step for step from his tutorial: the car cut out clean on top; a copy of the cut-out under it is
smeared sideways from one column (CC Scale Wipe, the line moving from the car's right edge into it), rippled (Wave Warp, triangle) and
given an added glow; the place behind goes darker so the streaks read; the car's name in the garage yellow.
  python3 garage_stretch.py IN.mp4 OUT.mp4 [NAME]     IN: 2160x3840, 60 fps, plates already covered
  python3 garage_stretch.py IN.mp4 OUT.jpg --sheet    six frames, to look before rendering"""
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2
W, H = 2160, 3840
DIM = .5                       # how much light the background keeps while the streaks are out
WAVE_W, WAVE_H, SPEED = 420, 16, 1.0
GLOW, EXPOSURE = 60, .55
IN_S, OUT_S = .15, 1.1         # the streaks start at IN_S and are fully out at OUT_S

def read(p):
    q = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-i', p, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
    try:
        while True:
            b = q.stdout.read(W * H * 3)
            if len(b) < W * H * 3: return
            yield np.frombuffer(b, np.uint8).reshape(H, W, 3)
    finally: q.kill(); q.wait()

_session = None
def mattes(clip):
    """one soft matte of the car per frame, steadied over its neighbours, kept at quarter size"""
    global _session
    from rembg import new_session, remove
    _session = _session or new_session('isnet-general-use'); M = []
    for i, f in enumerate(read(clip)):
        if i % 2 and M: M.append(M[-1]); continue                  # every second frame is enough, the matte is steadied anyway
        m = remove(cv2.cvtColor(cv2.resize(f, (W // 2, H // 2), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB), session=_session, only_mask=True)
        n, lab, st, _ = cv2.connectedComponentsWithStats((m > 128).astype(np.uint8))
        if n > 1: m = m * cv2.dilate((lab == 1 + st[1:, 4].argmax()).astype(np.uint8), np.ones((15, 15), np.uint8))
        M.append(cv2.resize(m, (W // 4, H // 4), interpolation=cv2.INTER_AREA))
    M = np.float32(M) / 255
    return [M[max(0, i - 2):i + 3].mean(0) for i in range(len(M))]

def ease(u): u = min(1., max(0., u)); return u * u * (3 - 2 * u)

def span_of(M):
    """the car's left and right edge over the whole shot, in full-size pixels"""
    xs = [np.flatnonzero((m > .5).sum(0) > 12) for m in M]; xs = [c for c in xs if len(c)]
    return int(np.median([c[0] for c in xs])) * 4, int(np.median([c[-1] for c in xs])) * 4

def frame(f, m, t, span, t_in=IN_S, t_out=OUT_S):
    """f: the clean frame, m: its matte (quarter size), t: seconds into the shot, span: from span_of"""
    u = ease((t - t_in) / (t_out - t_in))
    if u <= 0: return f.copy()
    a = cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR); a = np.clip((a - .5) * 2.2 + .5, 0, 1)
    x = f.astype(np.float32) * (1 - (1 - DIM) * u * (1 - a[..., None]))
    l, r = span; line = max(4, min(W - 4, int(r + (l + .56 * (r - l) - r) * u))); n = W - line
    col = cv2.blur(f[:, line - 2:line + 3], (1, 3)).mean(1).astype(np.float32)                    # the pixels of that one column
    ca = a[:, line - 2:line + 3].mean(1)
    xs = np.arange(n, dtype=np.float32); tri = 2 / np.pi * np.arcsin(np.sin(2 * np.pi * (xs / WAVE_W - SPEED * t)))
    ramp = np.clip(xs / 120, 0, 1)
    my = np.arange(H, dtype=np.float32)[:, None] + (tri * ramp * WAVE_H)[None, :]; mx = np.zeros_like(my)
    sc = cv2.remap(col[:, None, :], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    sa = cv2.remap(ca[:, None], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    sa = (sa * min(1., u * 3))[..., None]
    x[:, line:] = x[:, line:] * (1 - sa) + sc * sa
    g = np.zeros((H, W, 3), np.float32); g[:, line:] = sc * sa
    g = cv2.resize(cv2.GaussianBlur(cv2.resize(g, (W // 8, H // 8), interpolation=cv2.INTER_AREA), (0, 0), GLOW / 8), (W, H))
    x = x + g * EXPOSURE * u                                                                       # Add
    x = x * (1 - a[..., None]) + f * a[..., None]                                                  # the clean cut-out on top
    return np.clip(x + .5, 0, 255).astype(np.uint8)

def render(clip, name=None, want=None):
    import garage_words as GW
    M = mattes(clip); span = span_of(M)
    title = GW.Line(name, 88, 3330, (0, 205, 255), .55) if name else None
    for i, f in enumerate(read(clip)):
        if want is not None and i not in want: continue
        o = frame(f, M[i], i / 60, span)
        if title: title.draw(o, i / 60, 9.)
        yield i, o

if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]; rest = sys.argv[3:]; name = next((a for a in rest if a != '--sheet'), None)
    if '--sheet' in rest:
        n = int(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=nb_frames', '-of', 'csv=p=0', src], capture_output=True, text=True).stdout.strip().strip(','))
        want = {int(v) for v in np.linspace(8, n - 1, 6)}
        cv2.imwrite(dst, np.hstack([cv2.resize(o, (432, 768), interpolation=cv2.INTER_AREA) for _, o in render(src, name, want)]))
    else:
        out = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', '60', '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-c:v', 'libx265', '-preset', 'fast', '-b:v', '60M', '-x265-params', 'log-level=error:rc-lookahead=12:frame-threads=2', '-pix_fmt', 'yuv420p', '-tag:v', 'hvc1', dst], stdin=subprocess.PIPE)
        for _, o in render(src, name): out.stdin.write(o.tobytes())
        out.stdin.close(); out.wait()
