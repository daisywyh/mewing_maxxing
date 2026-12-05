"""Dev tool: obamify pairing of catalogue pixels to the mewing face.

    python3 tools/swirl_maps.py

Every fighter is GRID x GRID dots. Dot i starts on a pixel of the catalogue
cutout and ends on face pixel i, so the target is shared:
  assets/face/target.png   16-bit RGB, rgb = end position on the sculpted face
                           (p * 0.5 + 0.5, metres, head space, +Z facing)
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


def target():
    img, mask = load_face()
    h, w = img.shape[:2]
    px, py, step = grid_points(mask, N)
    _, face, mog = surfaces(img, px, py)
    for name, P in (('target_mog.png', mog),):
        q = (P * 0.5 + 0.5).clip(0, 1)
        cv2.imwrite(os.path.join(ROOT, 'assets/face', name),
                    (q.reshape(GRID, GRID, 3)[:, :, ::-1] * 65535).astype(np.uint16))
    col = cv2.GaussianBlur(img[:, :, :3], (0, 0), 1.2)[py.astype(int), px.astype(int)][:, ::-1]
    pos = (face * 0.5 + 0.5).clip(0, 1)
    out = (pos.reshape(GRID, GRID, 3)[:, :, ::-1] * 65535).astype(np.uint16)
    cv2.imwrite(os.path.join(ROOT, 'assets/face/target.png'), out)
    pitch = 0.62 * step / (w - 1)
    with open(os.path.join(ROOT, 'assets/face/swirl.json'), 'w') as f:
        json.dump({'grid': GRID, 'target_pitch': round(pitch, 5), 'card': CARD}, f)
    uv = np.stack([px / (w - 1), 1 - py / (h - 1)], -1)
    return col.astype(np.float32) / 255.0, uv, face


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
