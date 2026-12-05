"""Dev tool: the user's mewing head model -> TouchDesigner meshes.

    python3 tools/mewing_model.py [path/to/mewingmodel.glb]

Reads the glTF (positions + indices only), decimates it by vertex
clustering, turns it to face +Z with +Y up, scales it to HEIGHT and writes
  assets/face/mewing.obj      the mewing face (final head)
  assets/face/mewing_mog.obj  same topology, mog exaggeration (wider jaw,
                              chin and brow forward, hollow cheeks)
Both carry a front-projected uv so the catalogue cutout wraps the head.
"""
import json
import os
import struct
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.expanduser('~/work/glb/model.glb')
RES = 84
HEIGHT = 0.95
TILT = 15.0
USPAN = 1.05            # u range of the head texture (seam overlap)


def load_glb(path):
    f = open(path, 'rb').read()
    n = struct.unpack('<I', f[12:16])[0]
    j = json.loads(f[20:20 + n])
    b0 = 20 + n + 8

    def acc(i, dt, k):
        a = j['accessors'][i]
        bv = j['bufferViews'][a['bufferView']]
        o = b0 + bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        return np.frombuffer(f, dt, a['count'] * k, o).reshape(-1, k)
    pr = j['meshes'][0]['primitives'][0]
    ct = {5125: np.uint32, 5123: np.uint16}[j['accessors'][pr['indices']]['componentType']]
    v = acc(pr['attributes']['POSITION'], np.float32, 3).astype(np.float64)
    return v, acc(pr['indices'], ct, 1).reshape(-1, 3).astype(np.int64)


def cluster(v, f, res):
    lo = v.min(0)
    s = (v.max(0) - lo).max() / res
    key = np.floor((v - lo) / s).astype(np.int64)
    k = (key[:, 0] * (res + 2) + key[:, 1]) * (res + 2) + key[:, 2]
    u, inv = np.unique(k, return_inverse=True)
    nv = np.zeros((len(u), 3))
    np.add.at(nv, inv, v)
    nv /= np.bincount(inv)[:, None]
    nf = inv[f]
    ok = (nf[:, 0] != nf[:, 1]) & (nf[:, 1] != nf[:, 2]) & (nf[:, 0] != nf[:, 2])
    nf = nf[ok]
    _, first = np.unique(np.sort(nf, 1), axis=0, return_index=True)
    nf = nf[np.sort(first)]
    used = np.unique(nf)
    remap = np.full(len(nv), -1)
    remap[used] = np.arange(len(used))
    return nv[used], remap[nf]


def g(p, c, r):
    return np.exp(-((p - np.array(c)) ** 2).sum(-1) / (2 * r * r))


def mog(v):
    m = v.copy()
    x, y, z = v[:, 0], v[:, 1], v[:, 2]
    front = np.clip(z / 0.25, 0, 1)
    jaw = np.clip((-y - 0.05) / 0.3, 0, 1)
    m[:, 0] *= 1.0 + 0.25 * jaw ** 1.5
    m[:, 1] -= 0.04 * jaw
    p = v[:, :2]
    m[:, 2] += front * (0.07 * g(p, (0, -0.36), 0.08) + 0.04 * g(p, (0, 0.12), 0.1)
                        - 0.05 * (g(p, (-0.13, -0.08), 0.06) + g(p, (0.13, -0.08), 0.06)))
    return m


def cyl_uv(v, f):
    """Cylindrical uv around +Y (front +Z at u = 0.5 / USPAN, seam at the back).
    Faces across the seam get extra vt with u + 1, so the texture spans USPAN."""
    u = np.arctan2(v[:, 0], v[:, 2]) / (2 * np.pi) + 0.5
    h = (v[:, 1] - v[:, 1].min()) / np.ptp(v[:, 1])
    vt, ft = [np.column_stack([u, h])], f.copy()
    cu = u[f]
    wrap = (cu.max(1) - cu.min(1)) > 0.5
    lo = wrap[:, None] & (cu < 0.5)
    idx = np.nonzero(lo)
    extra = np.column_stack([u[f[idx]] + 1.0, h[f[idx]]])
    ft[idx] = len(v) + np.arange(len(extra))
    vt = np.vstack(vt + [extra])
    vt[:, 0] /= USPAN
    return vt, ft


def write_obj(path, v, f, vt, ft):
    with open(path, 'w') as o:
        o.write(''.join('v %.5f %.5f %.5f\n' % tuple(p) for p in v))
        o.write(''.join('vt %.5f %.5f\n' % tuple(t) for t in vt))
        o.write(''.join('f %d/%d %d/%d %d/%d\n' % tuple(x) for x in
                        np.column_stack([f[:, 0], ft[:, 0], f[:, 1], ft[:, 1],
                                         f[:, 2], ft[:, 2]]) + 1))


def main():
    v, f = load_glb(sys.argv[1] if len(sys.argv) > 1 else SRC)
    v, f = cluster(v, f, RES)
    v = np.stack([v[:, 0], -v[:, 2], v[:, 1]], -1)       # model lies face up (+y)
    t = np.radians(TILT)                                 # chin down a little
    y, z = v[:, 1].copy(), v[:, 2].copy()
    v[:, 1], v[:, 2] = np.cos(t) * y - np.sin(t) * z, np.sin(t) * y + np.cos(t) * z
    v -= (v.min(0) + v.max(0)) / 2
    v *= HEIGHT / (v[:, 1].max() - v[:, 1].min())
    vt, ft = cyl_uv(v, f)
    write_obj(os.path.join(ROOT, 'assets/face/mewing.obj'), v, f, vt, ft)
    write_obj(os.path.join(ROOT, 'assets/face/mewing_mog.obj'), mog(v), f, vt, ft)
    np.savez(os.path.join(ROOT, 'tools/.mewing_cache.npz'), v=v, f=f)
    print(len(v), 'points', len(f), 'tris', v.min(0).round(3), v.max(0).round(3))


if __name__ == '__main__':
    main()
