"""Dev tool: obamify pairing of catalogue pixels to the mewing face.

    python3 tools/swirl_maps.py

Every fighter is GRID x GRID dots. Dot i starts on a pixel of the catalogue
cutout and ends on face pixel i, so the target is shared:
  assets/face/target.png   16-bit RGBA, rgb = end position on an egg-shaped head
                           (p * 0.5 + 0.5, metres, head space, +Z facing): the
                           sculpted face in front, N_SHELL dots on the back, sides
                           and scalp; a = end dot size / 0.05
  assets/face/swirl.json   grid size and dot pitch on the face
Per catalogue item:
  assets/face/target_mog.png  same, on the exaggerated mog face
  assets/catalogue/swirl/<id>.png  16-bit RGBA: rg = cutout uv (v up) of the
                           pixel that ends on face pixel i, b = guessed depth of
                           the object there / 0.3, a = start pitch / 0.05
Pairing matches colours (sorted by brightness, then random swaps on colour +
a little distance), so the item's own pixels redraw the face.
"""
import csv
import json
import os

import cv2
import numpy as np

from face_mesh import ROOT, load_face, surfaces

GRID = 96
N = GRID * GRID
CARD = 0.9
ITERS = 400
N_SHELL = 3000          # dots on the back/sides/scalp of the egg head
HAIR = (0.16, 0.10, 0.07)


def grid_points(mask, n):
    """n pixel coords on an even grid inside mask (row-major)."""
    ys, xs = np.nonzero(mask)
    step = max(1.0, np.sqrt(len(xs) / n) * 0.98)
    while True:
        gy, gx = np.mgrid[0:mask.shape[0]:step, 0:mask.shape[1]:step]
        gx, gy = gx.ravel(), gy.ravel()
        keep = mask[gy.astype(int), gx.astype(int)] > 0
        if keep.sum() >= n or step <= 0.5:
            break
        step *= 0.97
    gx, gy = gx[keep], gy[keep]
    sel = np.linspace(0, len(gx) - 1, n).astype(int)
    return gx[sel], gy[sel], step


def shell(mask, h, w, n):
    """n dots on the rest of an egg-shaped head: back, sides and scalp (not the face)."""
    H = 0.62 * h / w
    A, B, Cf, Cb, cy = 0.31, H * 0.52, 0.27, 0.34, -0.02
    m = n * 6
    k = np.arange(m) + 0.5
    phi = np.arccos(1 - 2 * k / m)
    th = np.pi * (1 + 5 ** 0.5) * k
    sx, sy, sz = np.cos(th) * np.sin(phi), np.cos(phi), np.sin(th) * np.sin(phi)
    X, Y = A * sx, cy + B * sy
    Z = np.where(sz > 0, Cf, Cb) * sz
    u, v = X / 0.62 + 0.5, (Y / H) + 0.5
    px = np.clip(u * (w - 1), 0, w - 1).astype(int)
    py = np.clip((1 - v) * (h - 1), 0, h - 1).astype(int)
    grown = cv2.erode(mask, np.ones((9, 9), np.uint8))
    keep = (sz < 0.05) | (grown[py, px] == 0)
    X, Y, Z = X[keep], Y[keep], Z[keep]
    area = 4 * np.pi * ((A * B) ** 1.6 / 3 + (A * (Cf + Cb) / 2) ** 1.6 / 3
                        + (B * (Cf + Cb) / 2) ** 1.6 / 3) ** (1 / 1.6) * keep.mean()
    sel = np.linspace(0, len(X) - 1, n).astype(int)
    pos = np.stack([X[sel], Y[sel], Z[sel]], -1)
    return pos, np.sqrt(area / n) * 0.9


def target():
    img, mask = load_face()
    h, w = img.shape[:2]
    px, py, step = grid_points(mask, N - N_SHELL)
    _, face, mog = surfaces(img, px, py)
    sh, sh_pitch = shell(mask, h, w, N_SHELL)
    face_pitch = 0.62 * step / (w - 1)
    size = np.r_[np.full(len(px), face_pitch), np.full(N_SHELL, sh_pitch)] / 0.05
    for name, P in (('target.png', face), ('target_mog.png', mog)):
        q = np.column_stack([(np.vstack([P, sh]) * 0.5 + 0.5).clip(0, 1), size])
        q = q.reshape(GRID, GRID, 4)[:, :, [2, 1, 0, 3]]
        cv2.imwrite(os.path.join(ROOT, 'assets/face', name), (q * 65535).astype(np.uint16))
    with open(os.path.join(ROOT, 'assets/face/swirl.json'), 'w') as f:
        json.dump({'grid': GRID, 'target_pitch': round(face_pitch, 5), 'card': CARD}, f)
    col = cv2.GaussianBlur(img[:, :, :3], (0, 0), 1.2)[py.astype(int), px.astype(int)][:, ::-1]
    col = col.astype(np.float32) / 255.0
    rng = np.random.default_rng(3)
    hair = np.array(HAIR) * (0.7 + 0.6 * rng.random((N_SHELL, 1)))
    uv = np.stack([px / (w - 1), 1 - py / (h - 1)], -1)
    sh_uv = np.stack([sh[:, 0] / 0.62 + 0.5, sh[:, 1] / (0.62 * h / w) + 0.5], -1)
    return np.vstack([col, hair]), np.vstack([uv, sh_uv]), np.vstack([face, sh])


def pair(item, t_col, t_uv, rng):
    a = item[:, :, 3]
    px, py, step = grid_points(a > 128, N)
    s_col = item[py.astype(int), px.astype(int), :3][:, ::-1].astype(np.float32) / 255.0
    s_uv = np.stack([px / 511.0, 1 - py / 511.0], -1)
    # guess a 3D volume: puff the silhouette out like a pillow
    dist = cv2.distanceTransform((a > 128).astype(np.uint8), cv2.DIST_L2, 5)
    dist = np.sqrt(dist / max(dist.max(), 1.0))
    s_dep = 0.16 * dist[py.astype(int), px.astype(int)]
    lw = np.array([0.3, 0.59, 0.11])
    # contrast-stretch the item so its brightness range covers the face's
    sl, tl = (s_col * lw).sum(-1), (t_col * lw).sum(-1)
    order = np.empty(N, int)
    order[np.argsort(tl)] = np.argsort(sl)
    assign = order                          # assign[i] = source index for target i
    tcen = t_uv - t_uv.mean(0)
    scen = (s_uv - s_uv.mean(0)) * 0.8

    def cost(i, j):
        return ((s_col[j] - t_col[i]) ** 2).sum(-1) + 0.08 * ((scen[j] - tcen[i]) ** 2).sum(-1)
    for _ in range(ITERS):
        p = rng.permutation(N)
        i, k = p[:N // 2], p[N // 2:]
        a1, a2 = assign[i], assign[k]
        d = cost(i, a2) + cost(k, a1) - cost(i, a1) - cost(k, a2)
        sw = d < 0
        assign[i[sw]], assign[k[sw]] = a2[sw], a1[sw]
    return s_uv[assign], s_col[assign], s_dep[assign], CARD * step / 511.0


def main():
    t_col, t_uv, face = target()
    rng = np.random.default_rng(7)
    out_dir = os.path.join(ROOT, 'assets/catalogue/swirl')
    os.makedirs(out_dir, exist_ok=True)
    previews = []
    with open(os.path.join(ROOT, 'assets/catalogue/index.csv')) as f:
        rows = list(csv.DictReader(f))
    for n, r in enumerate(rows):
        item = cv2.imread(os.path.join(ROOT, 'assets/catalogue', r['file']), cv2.IMREAD_UNCHANGED)
        uv, col, dep, pitch = pair(item, t_col, t_uv, rng)
        m = np.column_stack([uv, dep / 0.3, np.full(N, pitch / 0.05)])
        m = m.reshape(GRID, GRID, 4).clip(0, 1)[:, :, [2, 1, 0, 3]]
        cv2.imwrite(os.path.join(out_dir, r['id'] + '.png'), (m * 65535).astype(np.uint16))
        if n < 8:
            img = np.zeros((300, 200, 3), np.uint8)
            x = ((face[:, 0] / 0.62 + 0.5) * 199).astype(int).clip(0, 199)
            y = ((0.5 - face[:, 1] / 0.94) * 299).astype(int).clip(0, 299)
            for xx, yy, c in zip(x, y, (col[:, ::-1] * 255).astype(np.uint8)):
                img[yy:yy + 3, xx:xx + 3] = c
            src = cv2.resize(item, (200, 200))
            src = (src[:, :, :3] * (src[:, :, 3:] / 255.0)).astype(np.uint8)
            previews.append(np.vstack([np.vstack([src, np.zeros((100, 200, 3), np.uint8)]), img]))
        print(r['id'], round(pitch, 4))
    cv2.imwrite('/Users/devin/work/swirl_preview.png', np.hstack(previews))


if __name__ == '__main__':
    main()
