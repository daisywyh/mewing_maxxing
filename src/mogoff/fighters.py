"""fighters plug-in: two catalogue items that morph into the mewing face.

Each head is a cloud of GRID x GRID points (instanced boxes). Point i flies
from its pixel on the catalogue cutout (a flat card) to target i on the
mewing face (assets/face/target.png); the pairing is precomputed per item
by tools/morph_maps.py (assets/catalogue/morph/<id>.png), so the item's own
colours rebuild the face (obamify). A textured back-of-head shell grows in
behind the face.

Driven by optional channels in director/fighters (0..1 unless noted):
  a_item b_item        row in assets/catalogue/index.csv (int, wraps)
  a_morph b_morph      0 catalogue item -> 1 mewing face
  a_grot b_grot        grotesque exaggeration (lips, brow, hollow cheeks, jaw)
  a_implode b_implode  crumple and collapse into a small ball
Without them it follows director/state (a_item, a_mog, a_wins -> grotesque,
a_vis, implode phase -> implode), and without that a built-in demo cycle.
"""
import csv
import math
import os
import random

import td

from . import config as C
from .lib import make_ps1_mat
from .util import create, geo, flag_out, setp, Expr, text_dat, log

GRID = 64
CARD_SIZE = 0.9
POINT_SIZE = 0.021
DEMO_PERIOD = 16.0
CAT = 'assets/catalogue/'

UPDATE_EXEC = '''import mogoff.fighters
def onFrameStart(frame):
\tmogoff.fighters.update(me.parent())
'''

_items = []


def load_items():
    del _items[:]
    path = os.path.join(td.project.folder, CAT, 'index.csv')
    with open(path) as f:
        for r in csv.DictReader(f):
            if os.path.exists(os.path.join(td.project.folder, CAT, 'morph', r['id'] + '.png')):
                _items.append(r)
    return _items


def build(comp, ctx):
    items = load_items()
    if not items:
        raise RuntimeError('no catalogue items in ' + CAT)
    chop = ctx['fighters_chop']
    pos_frag = text_dat(comp, 'pos_frag', file='src/shaders/fighter_pos.frag', x=-600, y=200)
    col_frag = text_dat(comp, 'col_frag', file='src/shaders/fighter_col.frag', x=-600, y=50)
    target = create(comp, 'moviefileinTOP', 'target', -400, 200,
                    file='assets/face/target.png', format='rgba16fixed',
                    premultrgbbyalpha='off')
    for i, who in enumerate('ab'):
        y = -300 * i
        W = who.upper()
        cut = create(comp, 'moviefileinTOP', 'cut_' + who, -400, y - 100,
                     file=CAT + items[0]['file'])
        mp = create(comp, 'moviefileinTOP', 'map_' + who, -400, y - 200,
                    file=CAT + 'morph/' + items[0]['id'] + '.png', format='rgba16fixed')
        pos = create(comp, 'glslTOP', 'pos_' + who, -200, y - 100, pixeldat=pos_frag.path,
                     format='rgba32float', outputresolution='custom',
                     resolutionw=GRID, resolutionh=GRID,
                     vec0name='uM', vec1name='uS', vec1valuex=17.0 * (i + 1),
                     vec1valuey=CARD_SIZE)
        pos.inputConnectors[0].connect(mp)
        pos.inputConnectors[1].connect(target)
        col = create(comp, 'glslTOP', 'col_' + who, -200, y - 200, pixeldat=col_frag.path,
                     format='rgba8fixed', outputresolution='custom',
                     resolutionw=GRID, resolutionh=GRID, vec0name='uM')
        col.inputConnectors[0].connect(mp)
        col.inputConnectors[1].connect(cut)

        m = make_ps1_mat(comp, 'mat_pts_' + who, (1, 1, 1), x=0, y=y - 200)
        g = geo(comp, 'fighter' + W, 200, y - 100, material=m)
        _bind(g, chop, who)
        box = create(g, 'boxSOP', 'pt', 0, 0, sizex=POINT_SIZE, sizey=POINT_SIZE,
                     sizez=POINT_SIZE)
        flag_out(box)
        setp(g, instancing=True, instanceop=pos.path, instancetx='r', instancety='g',
             instancetz='b', instancecolorop=col.path, instancecolormode='replace',
             instancer='r', instanceg='g', instanceb='b')

        sm = make_ps1_mat(comp, 'mat_shell_' + who, _rgb(items[0]), x=0, y=y - 300)
        s = geo(comp, 'shell' + W, 200, y - 250, material=sm)
        _bind(s, chop, who)
        sph = create(s, 'sphereSOP', 'shell', 0, 0, type='poly', freq=3,
                     radx=0.31, rady=0.43, radz=0.3, tz=-0.07)
        flag_out(sph)

    ex = create(comp, 'executeDAT', 'fighters_update', 400, 0)
    ex.text = UPDATE_EXEC
    setp(ex, framestart=True, active=True)
    comp.store('items', {'a': -1, 'b': -1})
    update(comp)


def _rgb(r):
    return tuple((int(r[c]) / 255.0) ** 1.6 * 0.8 for c in 'rgb')


def _bind(g, chop, who):
    for axis in ('tx', 'ty', 'tz', 'ry'):
        setp(g, **{axis: Expr("op('{}')['{}_{}']".format(chop, who, axis))})


def _demo(t, who, seed):
    """Fallback cycle: item, morph in, grotesque, implode, next item."""
    t = t + (DEMO_PERIOD * 0.45 if who == 'b' else 0.0)
    n = int(t // DEMO_PERIOD)
    u = (t % DEMO_PERIOD) / DEMO_PERIOD * 16.0

    def ramp(a, b):
        return min(1.0, max(0.0, (u - a) / (b - a)))
    item = random.Random(hash((n, who, seed))).randrange(1 << 30)
    return item, ramp(2.0, 6.0), ramp(7.0, 11.0), ramp(12.0, 14.5)


def _from_state(st, who, t):
    """Map director/state (fight loop) to item, morph, grot, implode, vis."""
    def ch(n, d=0.0):
        c = st[n]
        return float(c.eval()) if c is not None else d
    item = ch(who + '_item', -1)
    if item < 0:
        return 0, 0.0, 0.0, 0.0, 0.0
    grot = min(1.0, ch(who + '_wins') / 3.0)
    implode = 0.0
    if int(ch('phase_id')) == 4:
        pt, left = ch('phase_time'), ch('phase_left')
        implode = min(1.0, pt / max(0.01, pt + left) * 1.2)
        grot = 1.0
    return item, ch(who + '_mog'), grot, implode, ch(who + '_vis', 1.0)


def update(comp):
    root = td.op(C.ROOT_PATH)
    chop = td.op(C.ROOT_PATH + '/director/fighters')
    state = td.op(C.ROOT_PATH + '/director/state')
    if state is not None and state['a_item'] is None:
        state = None
    t = td.absTime.seconds
    seed = int(root.par.Seed) if root is not None and hasattr(root.par, 'Seed') else 0
    if not _items:
        load_items()
    current = comp.fetch('items', {'a': -1, 'b': -1})
    for who in 'ab':
        if state is not None:
            vals = list(_from_state(state, who, t))
        else:
            vals = list(_demo(t, who, seed)) + [1.0]
        for j, name in enumerate(('item', 'morph', 'grot', 'implode')):
            c = chop[who + '_' + name] if chop is not None else None
            if c is not None:
                vals[j] = float(c.eval())
        item, morph, grot, implode, vis = vals
        idx = int(item) % len(_items)
        if idx != current.get(who):
            r = _items[idx]
            comp.op('cut_' + who).par.file = CAT + r['file']
            comp.op('map_' + who).par.file = CAT + 'morph/' + r['id'] + '.png'
            m = comp.op('mat_shell_' + who)
            m.par.vec0valuex, m.par.vec0valuey, m.par.vec0valuez = _rgb(r)
            current[who] = idx
        for name in ('pos_', 'col_'):
            o = comp.op(name + who)
            o.par.vec0valuex, o.par.vec0valuey = morph, grot
            o.par.vec0valuez, o.par.vec0valuew = implode, t
        comp.op('fighter' + who.upper()).par.scale = vis
        k = min(1.0, max(0.0, (morph - 0.35) / 0.5))
        k = k * k * (3 - 2 * k) * (1.0 - min(1.0, implode * 2.5)) * vis
        s = comp.op('shell' + who.upper())
        s.par.sx = k * (1.0 + 0.2 * grot)
        s.par.sy = s.par.sz = k
    comp.store('items', current)


def item_count():
    return len(_items) or len(load_items())
