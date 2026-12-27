"""Beat map for ferrari-phonk.m4a -> dot-film/beats.json (tempo, beat grid, onsets, kicks, strongest hits)."""
import json, os, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '../garage-reel/audio/ferrari-phonk.m4a')
SR, HOP, N = 22050, 256, 1024
pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', SRC, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                     capture_output=True, check=True).stdout
x = np.frombuffer(pcm, np.float32)
dur = len(x) / SR
frames = np.lib.stride_tricks.sliding_window_view(x, N)[::HOP] * np.hanning(N)
mag = np.abs(np.fft.rfft(frames, axis=1))
freqs = np.fft.rfftfreq(N, 1 / SR)
flux = np.maximum(np.diff(np.log1p(mag * 10), axis=0), 0)
def norm(v):
    v = np.maximum(v - np.convolve(v, np.ones(16) / 16, 'same'), 0)
    return v / (v.max() + 1e-9)
nf, nl = norm(flux.sum(1)), norm(flux[:, freqs < 150].sum(1))
t = (np.arange(len(nf)) + 1) * HOP / SR
def peaks(v, thr, gap):
    out = []
    for i in range(1, len(v) - 1):
        if v[i] >= thr and v[i] >= v[i - 1] and v[i] >= v[i + 1]:
            if out and t[i] - out[-1][0] < gap:
                if v[i] > out[-1][1]: out[-1] = (t[i], v[i])
            else:
                out.append((t[i], v[i]))
    return out
on, kicks = peaks(nf, 0.18, 0.09), peaks(nl, 0.25, 0.18)
ac = np.correlate(nf, nf, 'full')[len(nf) - 1:]
lags = np.arange(len(ac)) * HOP / SR
m = (lags > 60 / 180) & (lags < 60 / 70)
period = lags[m][np.argmax(ac[m])]
ph = max(np.linspace(0, period, 60, endpoint=False), key=lambda p: np.interp(np.arange(p, dur, period), t, nf).sum())
grid = [round(float(b), 3) for b in np.arange(ph, dur, period)]
strong = sorted(on, key=lambda p: -p[1])[:12]
r = lambda a: round(float(a), 3)
res = dict(duration=r(dur), bpm=round(60 / float(period), 2), period=r(period), grid=grid,
           onsets=[[r(a), round(float(b), 2)] for a, b in on], kicks=[[r(a), round(float(b), 2)] for a, b in kicks],
           strongest=sorted(r(a) for a, _ in strong))
json.dump(res, open(os.path.join(HERE, 'beats.json'), 'w'), indent=1)
print('dur', res['duration'], 'bpm', res['bpm'])
print('kicks', [k[0] for k in res['kicks']])
print('strongest', res['strongest'])
print('grid', grid)
# loudness per half second, to find drops
rms = [float(np.sqrt((x[int(i*SR):int((i+.5)*SR)]**2).mean())) for i in np.arange(0, dur, .5)]
print('rms', ' '.join('%.2f' % v for v in rms))
