"""Script SOP callback: the catalogue cutout as a solid 3D object.

The silhouette is puffed out like a pillow (depth grows with distance from
the edge, as in tools/swirl_maps.py) with a front and a back skin, both
textured with the cutout. Lives in fighters/obj<A|B>/obj; cooks when the
cutout TOP changes.
"""
import numpy as np

G = 48
DEPTH = 0.16


def onCook(scriptOp):
    scriptOp.clear()
    g = scriptOp.parent()
    comp = g.parent()
    top = comp.op('cut_' + g.name[-1].lower())
    card = float(comp.fetch('card', 0.9))
    a = top.numpyArray()[:, :, 3]
    idx_r = np.linspace(0, a.shape[0] - 1, G + 1).astype(int)
    idx_c = np.linspace(0, a.shape[1] - 1, G + 1).astype(int)
    inside = a[np.ix_(idx_r, idx_c)] > 0.5
    dist = np.zeros(inside.shape)
    cur = inside.copy()
    for _ in range(G):
        if not cur.any():
            break
        dist += cur
        p = np.pad(cur, 1)
        cur = cur & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    dist = np.maximum(dist - 1, 0)
    depth = DEPTH * np.sqrt(dist / max(dist.max(), 1.0))
    if not scriptOp.vertexAttribs['uv']:
        scriptOp.vertexAttribs.create('uv')
    pts = {}

    def pt(r, c, side):
        key = (r, c, side)
        if key not in pts:
            u, v = c / G, r / G
            p = scriptOp.appendPoint()
            p.P = ((u - 0.5) * card, (v - 0.5) * card, side * depth[r, c])
            pts[key] = p
        return pts[key]
    cells = inside[:-1, :-1] & inside[1:, :-1] & inside[:-1, 1:] & inside[1:, 1:]
    for r, c in zip(*np.nonzero(cells)):
        for side in (1, -1):
            corners = [(r, c), (r, c + 1), (r + 1, c + 1), (r + 1, c)]
            if side < 0:
                corners.reverse()
            poly = scriptOp.appendPoly(4, closed=True, addPoints=False)
            for k, (rr, cc) in enumerate(corners):
                poly[k].point = pt(rr, cc, side)
                poly[k].uv = (cc / G, rr / G, 0.0)
