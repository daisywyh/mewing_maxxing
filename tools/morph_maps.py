"""Dev tool: precompute the catalogue -> mewing face point morph.

    python3 tools/morph_maps.py

Every head is N x N points (GRID). Point i always ends at target i on the
mewing face, so the target is shared:
  assets/face/target.png   16-bit RGBA, GRID x GRID. rgb = end position
                           (p * 0.5 + 0.5, metres, head space, +Z = facing),
                           a = grotesque push along the normal (g*0.5+0.5).
  assets/face/face_crop.png  the masked reference face, for checking.
Per catalogue item (assets/catalogue/index.csv):
  assets/catalogue/morph/<id>.png  16-bit RGB, GRID x GRID. rg = uv of the
                           cutout pixel that flies to target i (v up), b = 0.
Pairing is obamify-style: sources and targets sorted by brightness, then
refined by random swaps on brightness + distance, so the item's own pixels
rebuild the face.
"""
import csv
import os

import cv2
import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
GRID = 64
N = GRID * GRID
FACE_W, FACE_H = 0.70, 0.98      # head-space size of the face crop
DEPTH = 0.34                     # ellipsoid depth of the face
# Reference photo geometry (assets/face/mewing_ref.png, 360x640)
CROP = (10, 92, 340, 590)        # x0 y0 x1 y1
ELLIPSE = ((175, 342), (162, 248))
NOSE, LIPS = (150, 405), (168, 492)
CHEEKS = ((70, 430), (270, 430))
BROW, JAW = (205, 270), ((60, 530), (300, 530))


def _gauss(xx, yy, c, s):
    return np.exp(-((xx - c[0]) ** 2 + (yy - c[1]) ** 2) / (2 * s * s))


def build_target():
    img = cv2.imread(os.path.join(ROOT, 'assets/face/mewing_ref.png'))
    h, w = img.shape[:2]
    mask = np.zeros((h, w), np.uint8)
    cv2.ellipse(mask, ELLIPSE[0], ELLIPSE[1], 0, 0, 360, 255, -1)
    gc = np.where(mask > 0, cv2.GC_PR_FGD, cv2.GC_BGD).astype(np.uint8)
    inner = np.zeros_like(mask)
    cv2.ellipse(inner, (175, 380), (110, 170), 0, 0, 360, 255, -1)
    gc[inner > 0] = cv2.GC_FGD
    bgd, fgd = np.zeros((1, 65)), np.zeros((1, 65))
    cv2.grabCut(img, gc, None, bgd, fgd, 4, cv2.GC_INIT_WITH_MASK)
    mask = np.where((gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask)
    mask = np.where(lab == 1 + np.argmax(st[1:, 4]), 255, 0).astype(np.uint8)

    x0, y0, x1, y1 = CROP
    crop = img[y0:y1, x0:x1].copy()
    cm = mask[y0:y1, x0:x1]
    cv2.imwrite(os.path.join(ROOT, 'assets/face/face_crop.png'), np.dstack([crop, cm]))

    lum = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    lum = cv2.equalizeHist((lum * 255).astype(np.uint8)).astype(np.float32) / 255.0
    relief = cv2.GaussianBlur(lum, (0, 0), 9) - 0.5
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    bump = 0.09 * _gauss(xx, yy, NOSE, 22) + 0.06 * _gauss(xx, yy, LIPS, 28)
    grot = (1.0 * _gauss(xx, yy, LIPS, 30) + 0.6 * _gauss(xx, yy, BROW, 26)
            + 0.5 * _gauss(xx, yy, NOSE, 18)
            - 0.8 * (_gauss(xx, yy, CHEEKS[0], 34) + _gauss(xx, yy, CHEEKS[1], 34))
            + 0.7 * (_gauss(xx, yy, JAW[0], 40) + _gauss(xx, yy, JAW[1], 40)))

    # Target points: even grid inside the mask, trimmed to N.
    ys, xs = np.nonzero(mask[y0:y1, x0:x1] > 0)
    step = np.sqrt(len(xs) / N) * 0.97
    gy, gx = np.mgrid[0:y1 - y0:step, 0:x1 - x0:step]
    gx, gy = gx.ravel(), gy.ravel()
    inside = cm[gy.astype(int).clip(0, y1 - y0 - 1), gx.astype(int).clip(0, x1 - x0 - 1)] > 0
    gx, gy = gx[inside], gy[inside]
    keep = np.linspace(0, len(gx) - 1, N).astype(int)
    px, py = gx[keep] + x0, gy[keep] + y0
    ix, iy = px.astype(int), py.astype(int)
    u = (px - x0) / (x1 - x0)
    v = 1.0 - (py - y0) / (y1 - y0)
    x = (u - 0.5) * FACE_W
    y = (v - 0.5) * FACE_H
    e = np.sqrt(np.clip(1 - (2 * x / (FACE_W * 1.02)) ** 2 - (2 * y / (FACE_H * 1.02)) ** 2, 0, 1))
    z = DEPTH * e ** 0.8 + 0.05 * relief[iy, ix] + bump[iy, ix] - 0.08
    g = np.clip(grot[iy, ix], -1, 1)
    pos = np.stack([x, y, z], 1)
    tgt = np.zeros((N, 4), np.float32)
    tgt[:, :3] = pos * 0.5 + 0.5
    tgt[:, 3] = g * 0.5 + 0.5
    img16 = (tgt.reshape(GRID, GRID, 4)[::-1] * 65535).round().astype(np.uint16)
    cv2.imwrite(os.path.join(ROOT, 'assets/face/target.png'), img16[:, :, [2, 1, 0, 3]])
    return lum[iy, ix], np.stack([u, v], 1)


def _rank(a):
    r = np.empty(len(a))
    r[np.argsort(a, kind='stable')] = np.linspace(0, 1, len(a))
    return r


def pair(item_png, t_lum, t_uv, rng):
    a = cv2.imread(item_png, cv2.IMREAD_UNCHANGED)
    a = cv2.resize(a, (128, 128), interpolation=cv2.INTER_AREA)
    ys, xs = np.nonzero(a[:, :, 3] > 128)
    idx = rng.choice(len(xs), N, replace=len(xs) < N)
    xs, ys = xs[idx], ys[idx]
    lum = cv2.cvtColor(a[:, :, :3], cv2.COLOR_BGR2GRAY)[ys, xs].astype(np.float32)
    lum = lum + rng.random(N) * 0.5
    s_uv = np.stack([(xs + 0.5) / 128, 1 - (ys + 0.5) / 128], 1)
    span = s_uv.max(0) - s_uv.min(0) + 1e-6
    s_n = (s_uv - s_uv.min(0)) / span
    s_l, t_l = _rank(lum), _rank(t_lum)
    order_s = np.argsort(s_l)
    assign = np.empty(N, int)               # target j <- source assign[j]
    assign[np.argsort(t_l)] = order_s
    lam = 0.15

    def cost(j, s):
        return (s_l[s] - t_l[j]) ** 2 + lam * ((s_n[s] - t_uv[j]) ** 2).sum(-1)
    for _ in range(300):
        j1 = rng.permutation(N)
        j2 = np.roll(j1, 1 + rng.integers(N - 1))
        s1, s2 = assign[j1], assign[j2]
        better = cost(j1, s2) + cost(j2, s1) < cost(j1, s1) + cost(j2, s2)
        better &= j1 < j2
        assign[j1[better]], assign[j2[better]] = s2[better], s1[better]
    src = s_uv[assign]
    out = np.zeros((GRID, GRID, 3), np.float32)
    out[:, :, :2] = src.reshape(GRID, GRID, 2)
    return (out[::-1] * 65535).round().astype(np.uint16)


def main():
    t_lum, t_uv = build_target()
    rng = np.random.default_rng(7)
    cat = os.path.join(ROOT, 'assets/catalogue')
    os.makedirs(os.path.join(cat, 'morph'), exist_ok=True)
    with open(os.path.join(cat, 'index.csv')) as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        m = pair(os.path.join(cat, r['file']), t_lum, t_uv, rng)
        cv2.imwrite(os.path.join(cat, 'morph', r['id'] + '.png'), m[:, :, ::-1])
    print(len(rows), 'morph maps')


if __name__ == '__main__':
    main()
