"""Dev tool: extract product cutouts from the shopping catalogue PDF.

    pip install pymupdf opencv-python-headless numpy
    python3 tools/catalogue_cutouts.py catalog.pdf [--pick p00_123,p05_456,...]

Catalogue: https://g.christianbook.com/ns/responsive-catalog-viewer/pdf/1001879-NU.pdf
Writes assets/catalogue/cutouts/<id>.png (512x512 RGBA, item centred on a
transparent background) and assets/catalogue/index.csv. Items already in
index.csv keep their hand-written id (file name) and name, matched by the
`source` column (p<page>_<xref>). Without --pick it
keeps every image whose background could be removed (PDF soft mask, or a
flat border colour keyed out).
"""
import argparse
import csv
import os

import cv2
import fitz
import numpy as np

OUT = os.path.join(os.path.dirname(__file__), '..', 'assets', 'catalogue')
SIZE = 512


def _image(doc, img):
    xref, smask = img[0], img[1]
    pix = fitz.Pixmap(doc, xref)
    if pix.alpha:
        pix = fitz.Pixmap(pix, 0)
    if pix.n != 3:
        pix = fitz.Pixmap(fitz.csRGB, pix)
    rgb = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, 3).copy()
    alpha = None
    if smask:
        m = fitz.Pixmap(doc, smask)
        alpha = np.frombuffer(m.samples, np.uint8).reshape(m.h, m.w)
        alpha = cv2.resize(alpha, (pix.w, pix.h))
    return rgb, alpha


def _key_background(rgb):
    h, w = rgb.shape[:2]
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]]).astype(float)
    bg = np.median(border, 0)
    if np.mean(np.linalg.norm(border - bg, axis=1) < 30) < 0.85:
        return None
    mask = (np.linalg.norm(rgb.astype(float) - bg, axis=2) > 28).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask)
    if n < 2:
        return None
    keep = np.zeros_like(mask)
    big = st[1:, 4].max()
    for i in range(1, n):
        if st[i, 4] > 0.1 * big:
            keep[lab == i] = 255
    ff = keep.copy()
    cv2.floodFill(ff, np.zeros((h + 2, w + 2), np.uint8), (0, 0), 255)
    return keep | cv2.bitwise_not(ff)


def _square(rgb, mask):
    ys, xs = np.nonzero(mask > 128)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    rgba = np.dstack([rgb[y0:y1, x0:x1, ::-1], mask[y0:y1, x0:x1]])
    s = (SIZE - 16) / max(rgba.shape[:2])
    rgba = cv2.resize(rgba, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    out = np.zeros((SIZE, SIZE, 4), np.uint8)
    oy, ox = (SIZE - rgba.shape[0]) // 2, (SIZE - rgba.shape[1]) // 2
    out[oy:oy + rgba.shape[0], ox:ox + rgba.shape[1]] = rgba
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pdf')
    ap.add_argument('--pick', default='')
    args = ap.parse_args()
    pick = [p for p in args.pick.split(',') if p]
    doc = fitz.open(args.pdf)
    known = {}
    index = os.path.join(OUT, 'index.csv')
    if os.path.exists(index):
        with open(index, newline='') as f:
            known = {r.get('source') or r['id']: (r['id'], r.get('name') or r['id'])
                     for r in csv.DictReader(f)}
    os.makedirs(os.path.join(OUT, 'cutouts'), exist_ok=True)
    rows, seen = [], set()
    for pi, page in enumerate(doc):
        for img in page.get_images(full=True):
            xref, w, h = img[0], img[2], img[3]
            source = 'p{:02d}_{}'.format(pi, xref)
            if xref in seen or w < 200 or h < 200 or (pick and source not in pick):
                continue
            seen.add(xref)
            rgb, alpha = _image(doc, img)
            mask = alpha if alpha is not None else _key_background(rgb)
            if mask is None or not 0.12 < (mask > 128).mean() < 0.85:
                continue
            out = _square(rgb, mask)
            name, title = known.get(source, (source, source))
            cv2.imwrite(os.path.join(OUT, 'cutouts', name + '.png'), out)
            fg = out[:, :, 3] > 128
            b, g, r = (int(out[:, :, c][fg].mean()) for c in range(3))
            rows.append((name, title, 'cutouts/{}.png'.format(name), r, g, b, pi + 1, source))
    if pick:
        rows.sort(key=lambda r: pick.index(r[-1]))
    with open(index, 'w', newline='') as f:
        wr = csv.writer(f)
        wr.writerow(['id', 'name', 'file', 'r', 'g', 'b', 'page', 'source'])
        wr.writerows(rows)
    print(len(rows), 'cutouts')


if __name__ == '__main__':
    main()
