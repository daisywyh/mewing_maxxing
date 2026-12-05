"""fighters plug-in: two catalogue items that become the mewing (mog) face.

Each head is one sculpted face mesh (assets/face/*.obj from
tools/face_mesh.py) blended card -> face -> mog with a Blend SOP. The skin
(GLSL TOP) starts as the catalogue cutout on a flat card and becomes the
mewing face photo with the item's colours and pattern soaked in. A shell
grows in as the back of the head.

Driven by optional channels in director/fighters (0..1 unless noted):
  a_item b_item        row in assets/catalogue/index.csv (int, wraps)
  a_morph b_morph      0 catalogue item -> 1 mewing face
  a_grot b_grot        mog exaggeration (jaw, chin, brow, hollow cheeks)
  a_implode b_implode  crumple and collapse
Without them it follows director/state (a_item, a_mog, a_wins -> grotesque,
a_vis, implode phase -> implode), and without that a built-in demo cycle.
"""
import csv
import os
import random

import td

from . import config as C
from .lib import make_ps1_mat
from .util import create, geo, flag_out, setp, Expr, text_dat

DEMO_PERIOD = 16.0
CAT = 'assets/catalogue/'
FACE = 'assets/face/'
HAIR = (0.16, 0.10, 0.07)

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
    skin_frag = text_dat(comp, 'skin_frag', file='src/shaders/fighter_skin.frag', x=-600, y=200)
    photo = create(comp, 'moviefileinTOP', 'face_photo', -400, 200,
                   file=FACE + 'face_crop.png', premultrgbbyalpha='off')
    meshes = [create(comp, 'fileinSOP', 'mesh_' + n, -400, 50 - 100 * j, file=FACE + n + '.obj')
              for j, n in enumerate(('card', 'face', 'mog'))]
    for i, who in enumerate('ab'):
        y = -400 * i
        W = who.upper()
        cut = create(comp, 'moviefileinTOP', 'cut_' + who, -200, y + 200,
                     file=CAT + items[0]['file'])
        skin = create(comp, 'glslTOP', 'skin_' + who, 0, y + 200, pixeldat=skin_frag.path,
                      format='rgba8fixed', outputresolution='custom',
                      resolutionw=512, resolutionh=768, vec0name='uM', vec1name='uC')
        skin.inputConnectors[0].connect(cut)
        skin.inputConnectors[1].connect(photo)
        m = make_ps1_mat(comp, 'mat_face_' + who, (1, 1, 1), tex=skin, affine=True,
                         x=200, y=y + 200)

        g = geo(comp, 'fighter' + W, 400, y, material=m)
        _bind(g, chop, who)
        ins = []
        for j, src in enumerate(meshes):
            s = create(g, 'selectSOP', 'in_' + src.name[5:], 0, -100 * j, sop=src.path)
            ins.append(s)
        blend = create(g, 'blendSOP', 'blend', 200, -100, diff=True)
        for j, s in enumerate(ins):
            blend.inputConnectors[j].connect(s)
        facet = create(g, 'facetSOP', 'normals', 400, -100, postnml=True)
        facet.inputConnectors[0].connect(blend)
        flag_out(facet)

        sm = make_ps1_mat(comp, 'mat_shell_' + who, HAIR, x=200, y=y + 50)
        s = geo(comp, 'shell' + W, 400, y - 150, material=sm)
        _bind(s, chop, who)
        sph = create(s, 'sphereSOP', 'shell', 0, 0, type='poly', freq=4,
                     radx=0.29, rady=0.42, radz=0.3, tz=-0.08, ty=0.03)
        flag_out(sph)

    ex = create(comp, 'executeDAT', 'fighters_update', 600, 0)
    ex.text = UPDATE_EXEC
    setp(ex, framestart=True, active=True)
    comp.store('items', {'a': -1, 'b': -1})
    update(comp)


def _rgb(r):
    return tuple(int(r[c]) / 255.0 for c in 'rgb')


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
        skin = comp.op('skin_' + who)
        if idx != current.get(who):
            r = _items[idx]
            comp.op('cut_' + who).par.file = CAT + r['file']
            skin.par.vec1valuex, skin.par.vec1valuey, skin.par.vec1valuez = _rgb(r)
            current[who] = idx
        skin.par.vec0valuex, skin.par.vec0valuey = morph, grot
        W = who.upper()
        g = comp.op('fighter' + W)
        b = g.op('blend')
        b.par.input1weight = morph * (1.0 - grot)
        b.par.input2weight = morph * grot
        im = implode * implode
        g.par.scale = vis * (1.0 - im)
        g.par.rz = 900.0 * im
        g.par.rx = 30.0 * implode * (1.0 - im) * ((t * 7.0) % 2.0 - 1.0)
        k = min(1.0, max(0.0, (morph - 0.4) / 0.45))
        k = k * k * (3 - 2 * k) * vis * (1.0 - im)
        s = comp.op('shell' + W)
        s.par.sx = k * (1.0 + 0.25 * grot)
        s.par.sy = s.par.sz = k
        s.par.rz = g.par.rz.eval()
    comp.store('items', current)
