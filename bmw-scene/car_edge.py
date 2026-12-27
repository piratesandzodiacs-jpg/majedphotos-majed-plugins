import numpy as np, cv2, sys
def car_top(frame_bgr, mask, x0=250, x1=950, y_in=760):
    rgb = frame_bgr.astype(np.int32)
    L = rgb.mean(2); sat = rgb.max(2) - rgb.min(2)
    wall = (sat < 16) & (L > 150) & (mask < 128)
    H, W = L.shape; top = np.full(W, np.nan)
    # walk up from inside the car until 8 wall-like rows in a row
    run = np.zeros(W, int); found = np.zeros(W, bool)
    for y in range(y_in, 300, -1):
        w = wall[y]; run = np.where(w, run + 1, 0)
        hit = (run >= 8) & ~found
        top[hit] = y + 8; found |= hit
    t = top.copy(); t[:x0] = np.nan; t[x1:] = np.nan
    return t
if __name__ == "__main__":
    n = sys.argv[1]
    f = cv2.imread(f"frames/{n}.png"); m = cv2.imread(f"masks/{n}.png", 0)
    t = car_top(f, m)
    vis = f.copy()
    for x in range(len(t)):
        if not np.isnan(t[x]): cv2.circle(vis, (x, int(t[x])), 1, (255, 0, 255), -1)
    cv2.imwrite("edge_vis.jpg", vis[380:820, 200:1000])
