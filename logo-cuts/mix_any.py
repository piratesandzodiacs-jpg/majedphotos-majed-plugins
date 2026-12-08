"""Sound for a logo reveal: python3 mix_any.py T_RISE RISE T_SHINE T_OUT DUR out.wav: effects from the skill's bank + a synthesised low boom. Writes sfx.wav (48 kHz stereo)."""
import numpy as np, wave
bank = np.load('/home/user/majedphotos-majed-plugins/majed-video/video-ad-editor/sfx/bank.npz')
SR = 48000; import sys; DUR = float(sys.argv[5])
out = np.zeros((int(SR * DUR) + SR, 2))
def put(key, t, g, pan=0.0):
    s = bank[key].astype(np.float64) / 32768 * g
    i = int(t * SR); s = s[:len(out) - i]
    out[i:i + len(s), 0] += s * (1 - max(0, pan)); out[i:i + len(s), 1] += s * (1 + min(0, pan))
def boom(t, g):
    n = int(1.6 * SR); x = np.arange(n) / SR
    f = 46 + 70 * np.exp(-x * 9)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x * 2.6) * g
    s[:200] *= np.linspace(0, 1, 200)
    i = int(t * SR); out[i:i + n] += s[:, None]
import sys
T_RISE, RISE, T_SHINE, T_OUT, DUR = map(float, sys.argv[1:6]); T_HIT = T_RISE + RISE * 0.55
put('air_1', T_RISE - 0.18, 0.55)
put('swish_7', T_RISE + 0.02, 0.8)
put('impact_3', T_HIT - 0.01, 0.9)
put('hit_2', T_HIT, 0.5)
boom(T_HIT, 0.85)
put('clink_1', T_SHINE + 0.15, 0.45, 0.3)
put('swish_3', T_OUT - 0.02, 0.8)
put('air_3', T_OUT + 0.05, 0.35)
put('hit_5', T_OUT + 0.30, 0.35)
out = out[:int(SR * DUR)]
out *= 0.89 / max(1e-6, np.abs(out).max())
w = wave.open(sys.argv[6], 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((out * 32767).astype(np.int16).tobytes()); w.close()
print('sfx.wav', round(DUR, 3), 's')
