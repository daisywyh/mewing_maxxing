"""Dev tool: obamify pairing of museum-piece surface dots to the mewing head.

    python3 tools/swirl_maps.py

Every fighter is GRID x GRID dots. Dot i starts on a point of the museum
piece's surface and ends on head point i, so the target is shared:
  assets/face/target.png   16-bit RGBA, rgb = end position on the mewing head
                           model (tools/mewing_model.py; p * 0.5 + 0.5, head
                           space, +Z facing), spread evenly by area; a = end
                           dot size / 0.05
  assets/face/swirl.json   grid size and dot pitch on the face
  assets/face/target_mog.png  same, on the exaggerated mog face
Per museum piece (assets/museum/index.csv: id,obj,tex,...; obj Y up, +Z front,
max extent 1, uv v up):
  assets/museum/swirl/<id>.png      16-bit RGBA: rgb = start point on the piece
                                    * 0.5 + 0.5 for head point i, a = pitch / 0.05
  assets/museum/swirl/<id>_col.png  8-bit: its texture colour there
Pairing matches colours (sorted by brightness, then random swaps on colour +
a little distance), so the piece's own colours redraw the head.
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
MUSEUM = 'assets/museum'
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


def load_obj(path):
    v, vt, f, ft = [], [], [], []
    for line in open(path):
        t = line.split()
        if not t:
            continue
        if t[0] == 'v':
            v.append([float(x) for x in t[1:4]])
        elif t[0] == 'vt':
            vt.append([float(x) for x in t[1:3]])
        elif t[0] == 'f':
            c = [x.split('/') for x in t[1:]]
            for k in range(1, len(c) - 1):
                tri = (c[0], c[k], c[k + 1])
                f.append([int(x[0]) - 1 for x in tri])
                ft.append([int(x[1]) - 1 if len(x) > 1 and x[1] else 0 for x in tri])
    return np.array(v), np.array(vt or [[0, 0]]), np.array(f), np.array(ft)


def sample_item(obj, tex, rng):
    """N area-weighted points on the item's surface with their texture colour."""
    v, vt, f, ft = load_obj(obj)
    tri = v[f]
    area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    t = rng.choice(len(f), N, p=area / area.sum())
    r1, r2 = np.sqrt(rng.random(N)), rng.random(N)
    bary = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], -1)[:, :, None]
    pos = (v[f[t]] * bary).sum(1)
    uv = (vt[ft[t]] * bary).sum(1) % 1.0
    img = cv2.imread(tex)
    h, w = img.shape[:2]
    col = img[((1 - uv[:, 1]) * (h - 1)).astype(int), (uv[:, 0] * (w - 1)).astype(int)]
    return pos, col[:, ::-1].astype(np.float32) / 255.0, np.sqrt(area.sum() / N)


def pair(s_pos, s_col, t_col, t_uv, rng):
    """assign[i] = item dot that flies to target dot i: like colours, nearby places."""
    lw = np.array([0.3, 0.59, 0.11])
    sl, tl = (s_col * lw).sum(-1), (t_col * lw).sum(-1)
    assign = np.empty(N, int)
    assign[np.argsort(tl)] = np.argsort(sl)
    tcen = t_uv - t_uv.mean(0)
    scen = s_pos[:, :2] - s_pos[:, :2].mean(0)

    def cost(i, j):
        return ((s_col[j] - t_col[i]) ** 2).sum(-1) + 0.08 * ((scen[j] - tcen[i]) ** 2).sum(-1)
    for _ in range(ITERS):
        p = rng.permutation(N)
        i, k = p[:N // 2], p[N // 2:]
        a1, a2 = assign[i], assign[k]
        d = cost(i, a2) + cost(k, a1) - cost(i, a1) - cost(k, a2)
        sw = d < 0
        assign[i[sw]], assign[k[sw]] = a2[sw], a1[sw]
    return assign


def main():
    t_col, t_uv, face = target()
    rng = np.random.default_rng(7)
    out_dir = os.path.join(ROOT, MUSEUM, 'swirl')
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(ROOT, MUSEUM, 'index.csv')) as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        pos, col, pitch = sample_item(os.path.join(ROOT, MUSEUM, r['obj']),
                                      os.path.join(ROOT, MUSEUM, r['tex']), rng)
        a = pair(pos, col, t_col, t_uv, rng)
        m = np.column_stack([pos[a] * 0.5 + 0.5, np.full(N, pitch / 0.05)])
        m = m.reshape(GRID, GRID, 4).clip(0, 1)[:, :, [2, 1, 0, 3]]
        cv2.imwrite(os.path.join(out_dir, r['id'] + '.png'), (m * 65535).astype(np.uint16))
        c = (col[a][:, ::-1] * 255).astype(np.uint8).reshape(GRID, GRID, 3)
        cv2.imwrite(os.path.join(out_dir, r['id'] + '_col.png'), c)
        print(r['id'], round(pitch, 4))


if __name__ == '__main__':
    main()
