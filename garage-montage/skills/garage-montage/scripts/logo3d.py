"""Extruded 3D logo: a flat RGBA logo turned into a thick plate (stacked side layers + lit face with bevel and a
moving gloss band), drawn with real perspective for any yaw/pitch. Returns colour + alpha for the canvas."""
import numpy as np, cv2

F = 1900.0                      # focal length in px (camera at distance F => scale 1 at z=0)


def prep(rgba, side=(0.35, 0.35, 0.35), bevel=1.0):
    """rgba float32 0..1 (BGR + A). side: colour scale for the extruded sides."""
    a = rgba[..., 3]
    s = max(rgba.shape[:2]) / 600.0
    ab = cv2.GaussianBlur(a, (0, 0), 4 * s)
    gy, gx = np.gradient(ab)
    emb = (-gx - gy) * 18 * bevel / s                        # light from the top-left
    lum = cv2.GaussianBlur(rgba[..., :3].mean(2), (0, 0), 2.5 * s)
    ly, lx = np.gradient(lum)
    emb += (-lx - ly) * 6 * bevel / s
    return dict(rgba=rgba, emb=np.clip(emb, -0.45, 0.45).astype(np.float32), side=np.float32(side))


def _proj(pts, yaw, pitch, cx, cy):
    cy_, sy_ = np.cos(yaw), np.sin(yaw); cp, sp = np.cos(pitch), np.sin(pitch)
    x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
    x1, z1 = x * cy_ + z * sy_, -x * sy_ + z * cy_
    y2, z2 = y * cp - z1 * sp, y * sp + z1 * cp
    d = F + z2
    return np.stack([cx + F * x1 / d, cy + F * y2 / d], 1).astype(np.float32)


def render(L, W, H, cx, cy, width, yaw, pitch=0.0, depth=0.08, layers=18, gloss=9.0):
    """Draw logo L (from prep) centred at (cx, cy), `width` px wide at rest, rotated by yaw/pitch (rad).
    depth: thickness as a fraction of width. gloss: position of the shine band (-1..1; outside = off).
    Returns (img float32 HxWx3 0..255, alpha HxW) full canvas."""
    tex = L['rgba']; th, tw = tex.shape[:2]
    s = width / tw; hw, hh = tw * s / 2, th * s / 2
    src = np.float32([[0, 0], [tw, 0], [tw, th], [0, th]])
    img = np.zeros((H, W, 3), np.float32); al = np.zeros((H, W), np.float32)
    dz = depth * width
    facing = np.cos(yaw) * np.cos(pitch)
    zs = np.linspace(dz, 0, layers + 1)
    order = list(zs) if facing >= 0 else list(zs[::-1])          # painter's order: far layers first
    corners = np.float32([[-hw, -hh], [hw, -hh], [hw, hh], [-hw, hh]])
    for z in order:
        is_face = (z == 0) if facing >= 0 else (z == dz)
        q = _proj(np.c_[corners, np.full(4, z)], yaw, pitch, cx, cy)
        x0, y0 = np.floor(q.min(0)).astype(int) - 2; x1, y1 = np.ceil(q.max(0)).astype(int) + 2
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
        if x1 <= x0 or y1 <= y0: continue
        Hm = cv2.getPerspectiveTransform(src, q - np.float32([x0, y0]))
        wa = cv2.warpPerspective(tex[..., 3], Hm, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
        if is_face:
            col = tex[..., :3].copy()
            if facing < 0:                                     # back of the plate: plain, no mirrored letters
                a = tex[..., 3:4]; m = (col * a).sum((0, 1)) / max(1e-6, a.sum())
                col = np.broadcast_to(m * 0.55, col.shape).copy()
            shade = 0.82 + 0.18 * abs(facing)
            col = col * shade + L['emb'][..., None] * abs(facing)
            if -1.2 < gloss < 1.2:                              # diagonal shine band across the face
                yy, xx = np.mgrid[0:th, 0:tw].astype(np.float32)
                u = (xx / tw + yy / th) / 2 - (gloss + 1) / 2
                col = col + 0.45 * np.exp(-(u / 0.05) ** 2)[..., None]
            wc = cv2.warpPerspective(np.clip(col, 0, 1.1), Hm, (x1 - x0, y1 - y0), flags=cv2.INTER_CUBIC)
        else:
            lit = 0.55 + 0.45 * abs(np.sin(yaw))                 # sides catch light when turned
            base = tex[..., :3] * L['side'] * lit
            wc = cv2.warpPerspective(base, Hm, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
        r = img[y0:y1, x0:x1]; ra = al[y0:y1, x0:x1]
        r[:] = r * (1 - wa[..., None]) + wc * 255 * wa[..., None]
        ra[:] = ra + wa * (1 - ra)
    return img, al
