"""Dev tool: obamify pairing of catalogue pixels to the mewing face.

    python3 tools/swirl_maps.py

Every fighter is GRID x GRID dots. Dot i starts on a pixel of the catalogue
cutout and ends on face pixel i, so the target is shared:
  assets/face/target.png   16-bit RGBA, rgb = end position on the mewing head
                           model (tools/mewing_model.py; p * 0.5 + 0.5, head
                           space, +Z facing), spread evenly by area; a = end
                           dot size / 0.05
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

from face_mesh import ROOT
from mewing_model import mog

GRID = 160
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
    """N dots spread evenly over the mewing head model (tools/mewing_model.py)."""
    d = np.load(os.path.join(ROOT, 'tools/.mewing_cache.npz'))
    v, f = d['v'], d['f']
    vm = mog(v)
    tri = v[f]
    cr = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area = np.linalg.norm(cr, axis=1)
    nrm = cr / np.maximum(area[:, None], 1e-12)
    rng = np.random.default_rng(5)
    t = rng.choice(len(f), N, p=area / area.sum())
    r1, r2 = np.sqrt(rng.random(N)), rng.random(N)
    bary = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], -1)[:, :, None]
    face = (v[f[t]] * bary).sum(1)
    mg = (vm[f[t]] * bary).sum(1)
    pitch = np.sqrt(area.sum() / 2 / N)
    size = np.full(N, pitch / 0.05)
    for name, P in (('target.png', face), ('target_mog.png', mg)):
        q = np.column_stack([(P * 0.5 + 0.5).clip(0, 1), size])
        q = q.reshape(GRID, GRID, 4)[:, :, [2, 1, 0, 3]]
        cv2.imwrite(os.path.join(ROOT, 'assets/face', name), (q * 65535).astype(np.uint16))
    with open(os.path.join(ROOT, 'assets/face/swirl.json'), 'w') as fo:
        json.dump({'grid': GRID, 'target_pitch': round(pitch, 5), 'card': CARD}, fo)
    light = np.array([0.3, 0.5, 1.0]) / np.linalg.norm([0.3, 0.5, 1.0])
    lum = 0.15 + 0.8 * np.clip((nrm[t] * light).sum(-1), 0, 1)
    col = np.repeat(lum[:, None], 3, 1).astype(np.float32)
    uv = face[:, :2] / 0.95 + 0.5
    return col, uv, face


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
            x = ((face[:, 0] / 0.95 + 0.5) * 199).astype(int).clip(0, 199)
            y = ((0.5 - face[:, 1] / 0.95) * 299).astype(int).clip(0, 299)
            for xx, yy, c in zip(x, y, (col[:, ::-1] * 255).astype(np.uint8)):
                img[yy:yy + 3, xx:xx + 3] = c
            src = cv2.resize(item, (200, 200))
            src = (src[:, :, :3] * (src[:, :, 3:] / 255.0)).astype(np.uint8)
            previews.append(np.vstack([np.vstack([src, np.zeros((100, 200, 3), np.uint8)]), img]))
        print(r['id'], round(pitch, 4))
    cv2.imwrite('/Users/devin/work/swirl_preview.png', np.hstack(previews))


if __name__ == '__main__':
    main()
