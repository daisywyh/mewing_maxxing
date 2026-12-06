"""Rim light per fighter, in the colour of the museum object it is.

Every frame it reads the fighters' current items (fighters comp storage
'items') and writes uRim (rgb, strength) on each PS1 MAT in fighters/ whose
name ends in _a or _b, so the solid object, the morph cloud and the mog face
all get it. Two close hues are pushed apart."""
import colorsys

import td

from .util import create

STRENGTH = 1.6
MIN_HUE_GAP = 0.18          # turns of the colour wheel
RIM = {
    'zeus': (1.0, 0.70, 0.25),
    'xiuhcoatl': (0.10, 0.90, 0.80),
    'nefertiti': (0.20, 0.55, 1.00),
    'jennings_dog': (1.0, 0.45, 0.15),
    'roy_priest': (0.70, 0.35, 1.00),
    'cesar': (0.60, 0.85, 1.00),
    'lewis_queen': (1.0, 0.30, 0.55),
    'lewis_king': (0.60, 1.00, 0.30),
    'mass_chalice': (1.0, 0.85, 0.20),
    'amenemhat': (0.20, 1.00, 0.50),
    'horus_falcon': (0.30, 0.80, 1.00),
    'hoa_hakananaia': (1.0, 0.25, 0.15),
}

EXEC_TEXT = '''import mogoff.rim
def onFrameStart(frame):
\tmogoff.rim.update(me.parent())
'''


def _colour(row):
    rgb = RIM.get(row.get('id'))
    if rgb is not None:
        return rgb
    try:
        h, _, _ = colorsys.rgb_to_hsv(*(float(row[k]) / 255.0 for k in ('r', 'g', 'b')))
    except (KeyError, ValueError):
        h = 0.1
    return colorsys.hsv_to_rgb(h, 0.8, 1.0)


def pair(row_a, row_b):
    a, b = _colour(row_a), _colour(row_b)
    ha, sa, va = colorsys.rgb_to_hsv(*a)
    hb, sb, vb = colorsys.rgb_to_hsv(*b)
    d = (hb - ha + 0.5) % 1.0 - 0.5
    if abs(d) < MIN_HUE_GAP:
        hb = (ha + (MIN_HUE_GAP * 2.5 if d >= 0 else -MIN_HUE_GAP * 2.5)) % 1.0
        b = colorsys.hsv_to_rgb(hb, max(sb, 0.7), max(vb, 0.9))
    return a, b


def build(root):
    s = root.op('scene') or root
    ex = create(s, 'executeDAT', 'rim_update', 1200, 0)
    ex.text = EXEC_TEXT
    ex.par.framestart = True
    ex.par.active = True


def update(scene):
    from . import fighters as F
    root = scene.parent()
    comp = root.op('fighters')
    if comp is None:
        return
    if not F._items:
        try:
            F.load_items()
        except Exception:  # noqa: BLE001
            return
    items = F._items
    cur = comp.fetch('items', None, search=False)
    if not items or not cur or cur.get('a', -1) < 0 or cur.get('b', -1) < 0:
        return
    cols = dict(zip('ab', pair(items[cur['a'] % len(items)], items[cur['b'] % len(items)])))
    for m in comp.findChildren(type=td.glslMAT):
        who = m.name.rsplit('_', 1)[-1].lower()
        if who not in cols or not m.name.lower().endswith('_' + who):
            continue
        r, g, b = cols[who]
        p = m.par
        if p.vec3name.eval() != 'uRim':
            p.vec3name = 'uRim'
        p.vec3valuex, p.vec3valuey, p.vec3valuez, p.vec3valuew = r, g, b, STRENGTH
