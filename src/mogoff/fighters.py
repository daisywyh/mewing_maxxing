"""fighters plug-in: two catalogue items that become the mewing (mog) face.

Obamify: each item starts as a 3D object (its cutout puffed out like a
pillow, built from GRID x GRID dots of its own pixels); the dots swirl into
the mewing face, paired by colour (tools/swirl_maps.py) so the item's pixels
redraw the face, then push towards the exaggerated mog face and finally
implode. Dots only: no head mesh, no sphere.

Driven by optional channels in director/fighters (0..1 unless noted):
  a_item b_item        row in assets/catalogue/index.csv (int, wraps)
  a_morph b_morph      0 object -> 1 mewing face
  a_grot b_grot        mog exaggeration (jaw, chin, brow, hollow cheeks)
  a_implode b_implode  collapse
Without them it follows director/state (a_item, a_mog, a_wins -> grotesque,
a_vis, implode phase -> implode), and without that a built-in demo cycle.
"""
import csv
import json
import os
import random

import td

from . import config as C
from .lib import make_ps1_mat
from .util import create, geo, flag_out, setp, Expr, text_dat

DEMO_PERIOD = 16.0
CAT = 'assets/catalogue/'
FACE = 'assets/face/'

UPDATE_EXEC = '''import mogoff.fighters
def onFrameStart(frame):
\tmogoff.fighters.update(me.parent())
'''

_items = []


def load_items():
    del _items[:]
    with open(os.path.join(td.project.folder, CAT, 'index.csv')) as f:
        _items.extend(csv.DictReader(f))
    return _items


def build(comp, ctx):
    items = load_items()
    if not items:
        raise RuntimeError('no catalogue items in ' + CAT)
    chop = ctx['fighters_chop']
    with open(os.path.join(td.project.folder, FACE, 'swirl.json')) as f:
        sw = json.load(f)
    grid = sw['grid']
    dots_frag = text_dat(comp, 'dots_frag', file='src/shaders/fighter_dots.frag', x=-600, y=350)
    dotcol_frag = text_dat(comp, 'dotcol_frag', file='src/shaders/fighter_dotcol.frag',
                           x=-600, y=500)
    tgt = [create(comp, 'moviefileinTOP', n, -400, 350 - 100 * j, file=FACE + n + '.png',
                  format='rgba16fixed', premultrgbbyalpha='off') for j, n in enumerate(('target', 'target_mog'))]
    for i, who in enumerate('ab'):
        y = -400 * i
        cut = create(comp, 'moviefileinTOP', 'cut_' + who, -200, y + 200,
                     file=CAT + items[0]['file'])
        mp = create(comp, 'moviefileinTOP', 'swirl_' + who, -200, y + 350,
                    file=CAT + 'swirl/' + items[0]['id'] + '.png', format='rgba16fixed',
                    premultrgbbyalpha='off')
        dpos = create(comp, 'glslTOP', 'dots_' + who, 0, y + 350, pixeldat=dots_frag.path,
                      format='rgba32float', outputresolution='custom',
                      resolutionw=grid, resolutionh=grid, vec0name='uM', vec1name='uS',
                      vec1valuex=17.0 * (i + 1), vec1valuey=sw['card'],
                      vec1valuez=sw['target_pitch'])
        for j, src in enumerate((mp, tgt[0], tgt[1])):
            dpos.inputConnectors[j].connect(src)
        dcol = create(comp, 'glslTOP', 'dotcol_' + who, 0, y + 450, pixeldat=dotcol_frag.path,
                      format='rgba8fixed', outputresolution='custom',
                      resolutionw=grid, resolutionh=grid)
        dcol.inputConnectors[0].connect(mp)
        dcol.inputConnectors[1].connect(cut)
        dm = make_ps1_mat(comp, 'mat_dots_' + who, (1, 1, 1), x=200, y=y + 400)
        d = geo(comp, 'fighter' + who.upper(), 400, y + 300, material=dm)
        _bind(d, chop, who)
        flag_out(create(d, 'boxSOP', 'dot', 0, 0))
        setp(d, instancing=True, instanceop=dpos.path, instancetx='r', instancety='g',
             instancetz='b', instancesx='a', instancesy='a', instancesz='a',
             instancecolorop=dcol.path, instancecolormode='replace',
             instancer='r', instanceg='g', instanceb='b')

    ex = create(comp, 'executeDAT', 'fighters_update', 600, 0)
    ex.text = UPDATE_EXEC
    setp(ex, framestart=True, active=True)
    comp.store('items', {'a': -1, 'b': -1})
    update(comp)


def _bind(g, chop, who):
    for axis in ('tx', 'ty', 'tz'):
        setp(g, **{axis: Expr("op('{}')['{}_{}']".format(chop, who, axis))})
    # always face the opponent (ignores the director's spins on a_ry / b_ry)
    o = 'b' if who == 'a' else 'a'
    c = "op('{}')".format(chop)
    setp(g, ry=Expr("math.degrees(math.atan2({c}['{o}_tx'] - {c}['{w}_tx'], "
                    "{c}['{o}_tz'] - {c}['{w}_tz']))".format(c=c, o=o, w=who)))


def _demo(t, who, seed):
    """Fallback cycle: object, swirl into the face, mog, implode, next item."""
    t = t + (DEMO_PERIOD * 0.45 if who == 'b' else 0.0)
    n = int(t // DEMO_PERIOD)
    u = (t % DEMO_PERIOD) / DEMO_PERIOD * 16.0

    def ramp(a, b):
        return min(1.0, max(0.0, (u - a) / (b - a)))
    item = random.Random(hash((n, who, seed))).randrange(1 << 30)
    return item, ramp(2.0, 6.0), ramp(7.0, 11.0), ramp(12.0, 14.5)


def _from_state(st, who):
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
    override = comp.fetch('override', None, search=False)
    for who in 'ab':
        if override is not None:
            vals = list(override) + [1.0]
        elif state is not None:
            vals = list(_from_state(state, who))
        else:
            vals = list(_demo(t, who, seed)) + [1.0]
        for j, name in enumerate(('item', 'morph', 'grot', 'implode')):
            c = chop[who + '_' + name] if chop is not None else None
            if c is not None:
                vals[j] = float(c.eval())
        item, morph, grot, implode, vis = vals
        if override is not None and who == 'b':
            item += 7
        idx = int(item) % len(_items)
        if idx != current.get(who):
            r = _items[idx]
            comp.op('cut_' + who).par.file = CAT + r['file']
            comp.op('swirl_' + who).par.file = CAT + 'swirl/' + r['id'] + '.png'
            current[who] = idx
        dp = comp.op('dots_' + who)
        dp.par.vec0valuex, dp.par.vec0valuey = morph, grot
        dp.par.vec0valuez, dp.par.vec0valuew = implode, t
        g = comp.op('fighter' + who.upper())
        g.par.scale = vis
        g.par.rz = 540.0 * implode * implode
    comp.store('items', current)
