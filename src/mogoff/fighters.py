"""fighters plug-in: two museum pieces that become the mewing (mog) face.

Each item starts as a solid textured museum piece (assets/museum/<id>.obj +
.jpg), dissolves into a cloud of chunky PS1 voxels (one per VOXEL_STRIDE^2 of GRID x GRID dots) coloured from its
surface that reforms as the user's mewing head model (assets/face/mewing.obj;
start points and pairing from tools/swirl_maps.py -> assets/museum/swirl/),
which then turns solid wearing the item's own surface (assets/museum/head/<id>.jpg,
wrapped onto the head by tools/swirl_maps.py) and blends towards
assets/face/mewing_mog.obj with grotesque.

Driven by optional channels in director/fighters (0..1 unless noted):
  a_item b_item        row in assets/museum/index.csv (int, wraps)
  a_morph b_morph      0 object -> 1 mewing face
  a_grot b_grot        mog exaggeration (jaw, chin, brow, hollow cheeks)
  a_implode b_implode  collapse
  a_gry a_grx a_grz    gesture turn / nod / tilt in degrees (and b_), added to
                       facing the opponent; the film choreography uses them
Without them it follows director/state (a_item, a_mog, a_wins -> grotesque,
a_vis, implode phase -> implode), and without that a built-in demo cycle.
"""
import csv
import io
import json
import random

import td

from . import config as C
from .lib import make_ps1_mat
from .util import create, geo, flag_out, setp, Expr, text_dat, asset, read_text

DEMO_PERIOD = 16.0
OBJ_UNTIL = 0.04        # morph below which the item is the solid object
HEAD_AT = 0.92          # morph from which the head is solid
OBJECT_HOLD = 0.30      # keep the item a solid object until the morph passes
                        # this, then run the voxel dissolve over the rest
SIZE = C.FIGHTER_HEIGHT              # overall fighter size (grows up from its base)
VOXEL_STRIDE = 4        # one voxel per 4x4 dots (1600 voxels)
VOXEL = 0.04            # voxel grid pitch in head space
MUSEUM = 'assets/museum/'
FACE = 'assets/face/'

UPDATE_EXEC = '''import mogoff.fighters
def onFrameStart(frame):
\tmogoff.fighters.update(me.parent())
'''

_items = []


def load_items():
    del _items[:]
    _items.extend(csv.DictReader(io.StringIO(read_text(MUSEUM + 'index.csv'))))
    return _items


def build(comp, ctx):
    items = load_items()
    if not items:
        raise RuntimeError('no museum items in ' + MUSEUM)
    chop = ctx['fighters_chop']
    sw = json.loads(read_text(FACE + 'swirl.json'))
    grid = sw['grid']
    comp.store('card', sw['card'])
    dots_frag = text_dat(comp, 'dots_frag', file='src/shaders/fighter_dots.frag', x=-600, y=350)
    tgt = [create(comp, 'moviefileinTOP', n, -400, 350 - 100 * j, file=asset(FACE + n + '.png'),
                  format='rgba16fixed', premultrgbbyalpha='off')
           for j, n in enumerate(('target', 'target_mog'))]
    meshes = [create(comp, 'fileinSOP', 'mesh_' + n, -400, 50 - 100 * j, file=asset(FACE + n + '.obj'))
              for j, n in enumerate(('mewing', 'mewing_mog'))]
    for i, who in enumerate('ab'):
        y = -400 * i
        it = items[0]
        tex = create(comp, 'moviefileinTOP', 'tex_' + who, -200, y + 200,
                     file=asset(MUSEUM + it['tex']))
        mp = create(comp, 'moviefileinTOP', 'swirl_' + who, -200, y + 350,
                    file=asset(MUSEUM + 'swirl/' + it['id'] + '.png'), format='rgba16fixed',
                    premultrgbbyalpha='off')
        col = create(comp, 'moviefileinTOP', 'col_' + who, -200, y + 450,
                     file=asset(MUSEUM + 'swirl/' + it['id'] + '_col.png'))
        dpos = create(comp, 'glslTOP', 'dots_' + who, 0, y + 350, pixeldat=dots_frag.path,
                      format='rgba32float', outputresolution='custom',
                      resolutionw=grid, resolutionh=grid, vec0name='uM', vec1name='uS',
                      vec1valuex=17.0 * (i + 1), vec1valuey=sw['card'],
                      vec1valuez=sw['target_pitch'],
                      vec2name='uV', vec2valuex=VOXEL_STRIDE, vec2valuey=VOXEL)
        for j, src in enumerate((mp, tgt[0], tgt[1])):
            dpos.inputConnectors[j].connect(src)
        dm = make_ps1_mat(comp, 'mat_dots_' + who, (1, 1, 1), x=200, y=y + 400)
        d = geo(comp, 'dots' + who.upper(), 400, y + 300, material=dm)
        _bind(d, chop, who)
        flag_out(create(d, 'boxSOP', 'dot', 0, 0))
        setp(d, instancing=True, instanceop=dpos.path, instancetx='r', instancety='g',
             instancetz='b', instancesx='a', instancesy='a', instancesz='a',
             instancecolorop=col.path, instancecolormode='replace',
             instancer='r', instanceg='g', instanceb='b')

        W = who.upper()
        om = make_ps1_mat(comp, 'mat_obj_' + who, (1, 1, 1), tex=tex, x=200, y=y + 550)
        o = geo(comp, 'obj' + W, 400, y + 450, material=om)
        _bind(o, chop, who)
        so = create(o, 'fileinSOP', 'obj', 0, 0, file=asset(MUSEUM + it['obj']))
        nm = create(o, 'facetSOP', 'normals', 200, 0, postnml=True)
        nm.inputConnectors[0].connect(so)
        flag_out(nm)

        ht = create(comp, 'moviefileinTOP', 'headtex_' + who, -200, y + 100,
                    file=asset(MUSEUM + 'head/' + it['id'] + '.jpg'))
        fm = make_ps1_mat(comp, 'mat_face_' + who, (1, 1, 1), tex=ht, x=200, y=y + 200)
        f = geo(comp, 'fighter' + W, 400, y, material=fm)
        _bind(f, chop, who)
        ins = [create(f, 'selectSOP', 'in_' + src.name[5:], 0, -100 * j, sop=src.path)
               for j, src in enumerate(meshes)]
        blend = create(f, 'blendSOP', 'blend', 200, -100, diff=True)
        for j, s_ in enumerate(ins):
            blend.inputConnectors[j].connect(s_)
        facet = create(f, 'facetSOP', 'normals', 400, -100, postnml=True)
        facet.inputConnectors[0].connect(blend)
        flag_out(facet)

    ex = create(comp, 'executeDAT', 'fighters_update', 600, 0)
    ex.text = UPDATE_EXEC
    setp(ex, framestart=True, active=True)
    comp.store('items', {'a': -1, 'b': -1})
    update(comp)


def _bind(g, chop, who):
    setp(g, py=-0.48)    # scale about the base so bigger fighters stay on the canvas
    for axis in ('tx', 'ty', 'tz'):
        setp(g, **{axis: Expr("op('{}')['{}_{}']".format(chop, who, axis))})
    # always face the opponent (ignores the director's spins on a_ry / b_ry)
    o = 'b' if who == 'a' else 'a'
    c = "op('{}')".format(chop)
    setp(g, ry=Expr("math.degrees(math.atan2({c}['{o}_tx'] - {c}['{w}_tx'], "
                    "{c}['{o}_tz'] - {c}['{w}_tz'])) + {g}".format(
                        c=c, o=o, w=who, g=_gest(chop, who, 'gry'))))
    # film choreography: nod and tilt (optional channels, 0 without them)
    setp(g, rx=Expr(_gest(chop, who, 'grx')), rz=Expr(_gest(chop, who, 'grz')))


def _gest(chop, who, name):
    return "(lambda c: c.eval() if c is not None else 0.0)(op('{}').chan('{}_{}'))".format(
        chop, who, name)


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
    root = comp.parent()
    chop = root.op('director/fighters')
    state = root.op('director/state')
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
            comp.op('tex_' + who).par.file = asset(MUSEUM + r['tex'])
            comp.op('obj' + who.upper()).op('obj').par.file = asset(MUSEUM + r['obj'])
            comp.op('swirl_' + who).par.file = asset(MUSEUM + 'swirl/' + r['id'] + '.png')
            comp.op('col_' + who).par.file = asset(MUSEUM + 'swirl/' + r['id'] + '_col.png')
            comp.op('headtex_' + who).par.file = asset(MUSEUM + 'head/' + r['id'] + '.jpg')
            current[who] = idx
        # Hold the solid object longer, then remap the remaining morph so the
        # voxel dissolve starts at the object's surface and still lands on the
        # face (no pop-in).
        morph_eff = 0.0 if morph <= OBJECT_HOLD else (morph - OBJECT_HOLD) / (1.0 - OBJECT_HOLD)
        dp = comp.op('dots_' + who)
        dp.par.vec0valuex, dp.par.vec0valuey = morph_eff, grot
        dp.par.vec0valuez, dp.par.vec0valuew = implode, t
        W = who.upper()
        im = implode * implode
        obj = morph_eff < OBJ_UNTIL
        head = morph_eff >= HEAD_AT
        card = float(comp.fetch('card', 0.9))
        comp.op('obj' + W).par.scale = SIZE * vis * card if obj else 0.0
        comp.op('dots' + W).par.scale = SIZE * vis if not (obj or head) else 0.0
        comp.op('fighter' + W).op('blend').par.input1weight = grot
        for n in ('fighter',):
            g = comp.op(n + W)
            g.par.scale = SIZE * vis * (1.0 - im) if head else 0.0
            tilt = chop[who + '_grz'] if chop is not None else None
            g.par.rz = 540.0 * im + (float(tilt.eval()) if tilt is not None else 0.0)
    comp.store('items', current)
