"""Expanded cover quads (design kept at 4.73:1) from fitted plate quads. python3 anchors.py ratio mv json..."""
import sys, json, re, numpy as np, cv2
r, mv = float(sys.argv[1]), float(sys.argv[2])
mu = ((1 + 2 * mv) * 4.73 / r - 1) / 2
out = []
for p in sys.argv[3:]:
    q = np.float32(json.load(open(p))['quad'])
    Hm = cv2.getPerspectiveTransform(np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]), q)
    e = cv2.perspectiveTransform(np.float32([[[-mu, -mv], [1 + mu, -mv], [1 + mu, 1 + mv], [-mu, 1 + mv]]]), Hm)[0]
    f = int(re.search(r'f_(\d+)\.json', p).group(1))
    out.append((f, f"f{f}," + ",".join(f"{v:.2f}" for v in e.ravel())))
print(" ".join(f'--quad "{s}"' for _, s in sorted(out)))
