"""Per-frame SAM masks for shots where rembg can't separate the car part the words hide behind.
Points are picked on the shot's middle frame (540x960) and tracked with optical flow to every frame.
Usage: python3 sam16.py ../p10/list.txt   -> writes mattes_sam16.npz"""
import sys, os
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import story16 as S
from samtest import seg_arr

PTS = {  # (x, y, label) on the middle frame: 1 = car part that hides the word, 0 = keep out
    '6449': [(410, 400, 1), (470, 300, 1), (500, 720, 1), (200, 400, 0), (300, 560, 0), (300, 60, 0), (150, 820, 0)],
}


def track(frames, mid, pts):
    g = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames]
    P = {mid: np.array([[x, y] for x, y, _ in pts], np.float32)}
    for rng in (range(mid + 1, len(g)), range(mid - 1, -1, -1)):
        prev = mid
        for j in rng:
            nxt, st, _ = cv2.calcOpticalFlowPyrLK(g[prev], g[j], P[prev].reshape(-1, 1, 2), None,
                                                  winSize=(41, 41), maxLevel=4)
            nxt = nxt.reshape(-1, 2)
            bad = st.ravel() == 0
            nxt[bad] = P[prev][bad]
            P[j] = np.clip(nxt, [2, 2], [537, 957]).astype(np.float32)
            prev = j
    return [[(float(P[j][k][0]), float(P[j][k][1]), pts[k][2]) for k in range(len(pts))] for j in range(len(g))]


def main():
    src = dict(l.strip().split(' ', 1) for l in open(sys.argv[1]) if l.strip())
    out = {}
    for sid, ss, f0, f1 in S.full_spans(src):
        if sid not in PTS:
            continue
        fs = S.B.ffread(src[sid], ss, f1 - f0, size=(540, 960))
        mid = len(fs) // 2
        tp = track(fs, mid, PTS[sid])
        ms = np.stack([seg_arr(np.ascontiguousarray(f[..., ::-1]), p) for f, p in zip(fs, tp)])
        y = ms.copy()
        for j in range(len(ms)):
            y[j] = ms[max(0, j - 1):j + 2].mean(0)
        out[sid] = (y * 255).astype(np.uint8)
        print('sam', sid, len(fs), round(float(y.mean()), 2), flush=True)
    np.savez_compressed(os.path.join(S.HERE, 'mattes_sam16.npz'), **out)


if __name__ == '__main__':
    main()
