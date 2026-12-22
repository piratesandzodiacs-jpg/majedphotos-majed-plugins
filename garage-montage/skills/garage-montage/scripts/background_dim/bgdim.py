"""Light, even darkening of everything around the car. The car (paint, plastic, masking paper) is untouched.
Mask: tracked SAM car mask (bg/carmask.npz), snapped to the real edges of each frame with a guided filter, hard 0.8 px edge.
Darken grain-safe: f - K*blur(f), so the footage grain stays at full strength."""
import os, numpy as np, cv2
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = 0.30
_B = None
def _box(x, r): return cv2.boxFilter(x, -1, (2 * r + 1, 2 * r + 1), borderType=cv2.BORDER_REFLECT)
def alpha(i, f):
    global _B
    if _B is None: _B = np.unpackbits(np.load(os.path.join(HERE, 'bg', 'carmask.npz'))['m'], axis=-1)[..., :540]
    p = cv2.resize(_B[min(i, len(_B) - 1)].astype(np.float32), (1080, 1920), interpolation=cv2.INTER_LINEAR)
    p = cv2.GaussianBlur(p, (0, 0), 3.0)                       # soft band where the true edge may sit
    I = cv2.cvtColor(np.clip(f, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    r, eps = 8, 4e-4
    mI, mp = _box(I, r), _box(p, r)
    a = (_box(I * p, r) - mI * mp) / (_box(I * I, r) - mI * mI + eps); b = mp - a * mI
    q = _box(a, r) * I + _box(b, r)
    return cv2.GaussianBlur((q > 0.5).astype(np.float32), (0, 0), 0.8)
def dim(f, a, k=K):
    f = f.astype(np.float32)
    return f - k * (1 - a)[..., None] * cv2.GaussianBlur(f, (0, 0), 1.4)
