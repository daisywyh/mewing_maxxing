"""Dev tool: build the fighter face meshes from the mewing reference.

    python3 tools/face_mesh.py

Writes three OBJs with identical points and uvs (uv = assets/face/face_crop.png):
  assets/face/card.obj  flat card (catalogue item shown on it)
  assets/face/face.obj  sculpted mewing face (relief + nose, lips, brow, chin)
  assets/face/mog.obj   exaggerated mog: wide jaw, forward chin, hunter brow,
                        hollow cheeks, bigger pout
The fighters plug-in blends card -> face -> mog with a Blend SOP.
"""
import os

import cv2
import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
COLS, ROWS = 66, 100
W = 0.62                       # face width in metres (head space)
# feature centres in face_crop.png pixels (330 x 498)
EYES = ((68, 265), (192, 233))
NOSE, LIPS, CHIN = (140, 330), (160, 400), (185, 468)
BROW = ((80, 225), (185, 200))
CHEEKS = ((62, 335), (255, 322))
JAW = ((55, 425), (285, 405))


def g(x, y, c, s):
    return np.exp(-((x - c[0]) ** 2 + (y - c[1]) ** 2) / (2.0 * s * s))


def load_face():
    img = cv2.imread(os.path.join(ROOT, 'assets/face/face_crop.png'), cv2.IMREAD_UNCHANGED)
    return img, cv2.erode(img[:, :, 3], np.ones((5, 5), np.uint8))


def surfaces(img, px, py):
    """card, face, mog positions (..., 3) for face_crop pixel coords px, py."""
    h, w = img.shape[:2]
    H = W * h / w
    lum = cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    relief = cv2.GaussianBlur(lum, (0, 0), 6) - cv2.GaussianBlur(lum, (0, 0), 30)
    u, v = px / (w - 1), 1.0 - py / (h - 1)
    X, Y = (u - 0.5) * W, (v - 0.5) * H
    cx, cy = 0.0, -0.02
    e = 1.0 - ((X - cx) / (W * 0.5)) ** 2 - ((Y - cy) / (H * 0.52)) ** 2
    z = 0.27 * np.sign(e) * np.sqrt(np.abs(e))
    z = np.maximum(z, -0.16)
    rl = relief[py.astype(int), px.astype(int)]
    feat = (0.085 * g(px, py, NOSE, 22) + 0.03 * g(px, py, (138, 290), 16)
            + 0.05 * g(px, py, LIPS, 30) + 0.035 * g(px, py, CHIN, 28)
            + 0.03 * (g(px, py, BROW[0], 30) + g(px, py, BROW[1], 30))
            - 0.03 * (g(px, py, EYES[0], 18) + g(px, py, EYES[1], 18)))
    face = np.stack([X, Y, z + feat + 0.04 * rl], -1)

    card = np.stack([X * 0.95, Y * 0.95, 0.03 * np.cos(X * 4.0)], -1)

    mog = face.copy()
    jaw = np.clip((-Y - 0.05) / 0.3, 0, 1)
    mog[..., 0] *= 1.0 + 0.30 * jaw ** 1.5
    mog[..., 1] -= 0.05 * jaw
    mog[..., 1] *= 1.06
    mog[..., 2] += (0.08 * g(px, py, CHIN, 34) + 0.05 * g(px, py, LIPS, 32)
                    + 0.05 * (g(px, py, BROW[0], 28) + g(px, py, BROW[1], 28))
                    + 0.03 * g(px, py, NOSE, 20)
                    - 0.06 * (g(px, py, CHEEKS[0], 30) + g(px, py, CHEEKS[1], 30))
                    - 0.025 * (g(px, py, EYES[0], 16) + g(px, py, EYES[1], 16))
                    + 0.04 * (g(px, py, JAW[0], 36) + g(px, py, JAW[1], 36)))

    return card, face, mog


def main():
    img, mask = load_face()
    h, w = img.shape[:2]
    px, py = np.meshgrid(np.linspace(0, w - 1, COLS + 1), np.linspace(0, h - 1, ROWS + 1))
    u, v = px / (w - 1), 1.0 - py / (h - 1)
    card, face, mog = surfaces(img, px, py)

    inside = mask[py.astype(int), px.astype(int)] > 0
    quads = []
    idx = lambda r, c: r * (COLS + 1) + c + 1
    for r in range(ROWS):
        for c in range(COLS):
            if inside[r, c] and inside[r, c + 1] and inside[r + 1, c] and inside[r + 1, c + 1]:
                quads.append((idx(r + 1, c), idx(r + 1, c + 1), idx(r, c + 1), idx(r, c)))
    uv = np.stack([u, v], -1).reshape(-1, 2)
    for name, P in (('card', card), ('face', face), ('mog', mog)):
        with open(os.path.join(ROOT, 'assets/face', name + '.obj'), 'w') as f:
            f.write('# Mog Off fighter %s (tools/face_mesh.py)\n' % name)
            for p in P.reshape(-1, 3):
                f.write('v %.4f %.4f %.4f\n' % tuple(p))
            for t in uv:
                f.write('vt %.4f %.4f\n' % tuple(t))
            for q in quads:
                f.write('f ' + ' '.join('%d/%d' % (i, i) for i in q) + '\n')
    print(len(uv), 'points', len(quads), 'quads')


if __name__ == '__main__':
    main()
