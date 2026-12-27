import sys, numpy as np, cv2
from PIL import Image
from rembg import new_session, remove
S = new_session('sam')
def seg(path, pts):
    im = Image.open(path).convert('RGB')
    pr = [{'type': 'point', 'data': [x, y], 'label': l} for x, y, l in pts]
    m = remove(im, session=S, sam_prompt=pr, only_mask=True)
    return np.asarray(m, np.float32) / 255
if __name__ == '__main__':
    pts = [(410, 400, 1), (200, 660, 1), (500, 720, 1), (200, 120, 1), (150, 400, 0), (300, 560, 0)]
    out = []
    for n in 'abc':
        p = f'sam/6449_{n}.png'
        m = seg(p, pts)
        f = cv2.imread(p)
        ov = (f * 0.5 + np.dstack([m * 0, m * 255, m * 0]) * 0.5).astype(np.uint8)
        for x, y, l in pts: cv2.circle(ov, (x, y), 8, (0, 0, 255) if l else (255, 0, 0), -1)
        out.append(cv2.resize(ov, (270, 480)))
    cv2.imwrite('samtest.jpg', np.hstack(out))


def seg_arr(rgb, pts):
    pr = [{'type': 'point', 'data': [x, y], 'label': l} for x, y, l in pts]
    m = remove(Image.fromarray(rgb), session=S, sam_prompt=pr, only_mask=True)
    return np.asarray(m, np.float32) / 255
