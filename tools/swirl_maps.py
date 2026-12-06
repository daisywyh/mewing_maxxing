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
  assets/museum/head/<id>.jpg       the piece's surface wrapped onto the head
                                    (cylindrical, matching mewing.obj uv), so
                                    the solid head keeps its material
Pairing matches colours (sorted by brightness, then random swaps on colour +
a little distance) against the head texture times shading, so the piece's own
colours redraw the head and land as the solid head's material.
"""
import csv
import json
import os
import sys

import cv2
import numpy as np

from face_mesh import ROOT
from mewing_model import mog, USPAN

GRID = 160
N = GRID * GRID
CARD = 0.9
MUSEUM = 'assets/museum'
ITERS = 400
HEAD_W, HEAD_H = 1024, 512
HEAD_PTS = 4_000_000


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
    cyl = np.column_stack([np.arctan2(face[:, 0], face[:, 2]) / (2 * np.pi) + 0.5,
                           (face[:, 1] - v[:, 1].min()) / np.ptp(v[:, 1])])
    return col, uv, cyl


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


def head_tex(obj, tex, rng):
    """The piece's outermost surface seen from its vertical axis, unrolled to
    the head's cylindrical uv (u over 0..USPAN, v up)."""
    v, vt, f, ft = load_obj(obj)
    tri = v[f]
    area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    t = rng.choice(len(f), HEAD_PTS, p=area / area.sum())
    r1, r2 = np.sqrt(rng.random(HEAD_PTS)), rng.random(HEAD_PTS)
    bary = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], -1)[:, :, None]
    pos = (v[f[t]] * bary).sum(1)
    uv = (vt[ft[t]] * bary).sum(1) % 1.0
    img = cv2.imread(tex)
    h, w = img.shape[:2]
    col = img[((1 - uv[:, 1]) * (h - 1)).astype(int), (uv[:, 0] * (w - 1)).astype(int)]
    # drop samples from unscanned / black atlas areas, so they never show as holes
    lum = (col.astype(np.float32) * np.array([0.11, 0.59, 0.3], np.float32)).sum(-1)
    ok = lum > max(18.0, 0.3 * np.median(lum))
    pos, col = pos[ok], col[ok]
    w0 = int(round(HEAD_W / USPAN))
    u = np.arctan2(pos[:, 0], pos[:, 2]) / (2 * np.pi) + 0.5
    hh = (pos[:, 1] - v[:, 1].min()) / np.ptp(v[:, 1])
    x = np.minimum((u * w0).astype(int), w0 - 1)
    y = np.minimum(((1 - hh) * HEAD_H).astype(int), HEAD_H - 1)
    r = np.hypot(pos[:, 0], pos[:, 2])
    b = y * w0 + x
    o = np.lexsort((r, b))
    last = np.r_[b[o][1:] != b[o][:-1], True]
    base = np.zeros((HEAD_H * w0, 3), np.uint8)
    hole = np.full(HEAD_H * w0, 255, np.uint8)
    base[b[o][last]] = col[o][last]
    hole[b[o][last]] = 0
    base, hole = base.reshape(HEAD_H, w0, 3), hole.reshape(HEAD_H, w0)
    base = fill_holes(base, hole, rng)
    return np.hstack([base, base[:, :HEAD_W - w0]])


def fill_holes(img, hole, rng):
    """Smooth inpaint plus surface grain copied from elsewhere on the piece,
    so a big gap reads as more of the same material, not a flat patch."""
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    hole = cv2.dilate(hole, k)
    smooth = cv2.inpaint(img, hole, 9, cv2.INPAINT_TELEA).astype(np.float32)
    f = img.astype(np.float32)
    detail = f - cv2.GaussianBlur(f, (0, 0), 6)
    good = hole == 0
    out = smooth.copy()
    m = hole > 0
    for _ in range(12):
        if not m.any():
            break
        dy, dx = rng.integers(0, img.shape[0]), rng.integers(0, img.shape[1])
        d = np.roll(detail, (dy, dx), (0, 1))
        g = np.roll(good, (dy, dx), (0, 1))
        take = m & g
        out[take] += d[take]
        m &= ~take
    a = cv2.GaussianBlur((hole > 0).astype(np.float32), (0, 0), 2)[..., None]
    out = f * (1 - a) + out * a
    return np.clip(out, 0, 255).astype(np.uint8)


def sample_head(img, cyl):
    x = np.minimum((cyl[:, 0] * HEAD_W / USPAN).astype(int), HEAD_W - 1)
    y = np.minimum(((1 - cyl[:, 1]) * HEAD_H).astype(int), HEAD_H - 1)
    return img[y, x][:, ::-1].astype(np.float32) / 255.0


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
    shade, t_uv, cyl = target()
    rng = np.random.default_rng(7)
    out_dir = os.path.join(ROOT, MUSEUM, 'swirl')
    head_dir = os.path.join(ROOT, MUSEUM, 'head')
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(head_dir, exist_ok=True)
    with open(os.path.join(ROOT, MUSEUM, 'index.csv')) as f:
        rows = list(csv.DictReader(f))
    only = set(sys.argv[1:])  # optional ids; default all
    for r in rows:
        if only and r['id'] not in only:
            continue
        pos, col, pitch = sample_item(os.path.join(ROOT, MUSEUM, r['obj']),
                                      os.path.join(ROOT, MUSEUM, r['tex']), rng)
        ht = head_tex(os.path.join(ROOT, MUSEUM, r['obj']),
                      os.path.join(ROOT, MUSEUM, r['tex']), rng)
        cv2.imwrite(os.path.join(head_dir, r['id'] + '.jpg'), ht,
                    [cv2.IMWRITE_JPEG_QUALITY, 90])
        a = pair(pos, col, shade * sample_head(ht, cyl), t_uv, rng)
        m = np.column_stack([pos[a] * 0.5 + 0.5, np.full(N, pitch / 0.05)])
        m = m.reshape(GRID, GRID, 4).clip(0, 1)[:, :, [2, 1, 0, 3]]
        cv2.imwrite(os.path.join(out_dir, r['id'] + '.png'), (m * 65535).astype(np.uint16))
        c = (col[a][:, ::-1] * 255).astype(np.uint8).reshape(GRID, GRID, 3)
        cv2.imwrite(os.path.join(out_dir, r['id'] + '_col.png'), c)
        print(r['id'], round(pitch, 4))


if __name__ == '__main__':
    main()
