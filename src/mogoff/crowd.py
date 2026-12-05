"""crowd plug-in: catalogue item cutouts as the audience.

Every seat in scene/seats gets one catalogue cutout (assets/catalogue,
RGBA PNGs listed in index.csv) on a camera-facing quad standing on the seat
top. One Geometry COMP per catalogue item instances its quads from a Script
CHOP; an Execute DAT animates all seats every frame: idle bobbing, a Mexican
wave that runs around the arena, and a jump when the director's `shake`
channel spikes (hits).

Without cutouts on disk the crowd falls back to tinted blank cards, so the
cube always has an audience. Seat-to-item assignment follows the root Seed.
"""
import csv
import math
import os
import random

import numpy as np
import td

from .util import create, geo, flag_out, setp, log

CATALOGUE_DIR = 'assets/catalogue'
MAX_ITEMS = 48
EMPTY_SEATS = 0.12        # fraction of seats left empty
CARD_SIZE = 0.95          # quad height/width in metres at scale 1
SCALE_RANGE = (0.8, 1.1)
CHANS = ('tx', 'ty', 'tz', 'rx', 'ry', 'rz', 's', 'cr', 'cg', 'cb')

EXEC_TEXT = '''import mogoff.crowd
def onFrameStart(frame):
\tmogoff.crowd.update(me.parent())
'''

CHOP_CB_TEXT = '''import mogoff.crowd
def onCook(scriptOp):
\tmogoff.crowd.cook_item(scriptOp)
def onSetupParameters(scriptOp):
\treturn
def onPulse(par):
\treturn
'''

# Per-crowd state shared between update() and cook_item(), keyed by COMP path.
_state = {}


def _project_folder():
    try:
        return td.project.folder
    except Exception:  # noqa: BLE001
        return os.getcwd()


def load_catalogue():
    """[(id, abs_png_path, (r, g, b))] from index.csv, else any PNGs."""
    base = os.path.join(_project_folder(), CATALOGUE_DIR)
    items = []
    index = os.path.join(base, 'index.csv')
    if os.path.isfile(index):
        with open(index, newline='') as f:
            for row in csv.DictReader(f):
                path = os.path.join(base, row.get('file', ''))
                if not os.path.isfile(path):
                    continue
                try:
                    rgb = tuple(float(row[k]) / 255.0 for k in ('r', 'g', 'b'))
                except (KeyError, ValueError):
                    rgb = (0.7, 0.7, 0.7)
                items.append((row.get('id') or os.path.splitext(os.path.basename(path))[0],
                              path, rgb))
    if not items:
        cut = os.path.join(base, 'cutouts')
        if os.path.isdir(cut):
            for n in sorted(os.listdir(cut)):
                if n.lower().endswith('.png'):
                    items.append((os.path.splitext(n)[0], os.path.join(cut, n), (0.7, 0.7, 0.7)))
    return items


def _seats(ctx):
    t = td.op(ctx['seats'])
    cols = [t[0, c].val for c in range(t.numCols)]
    out = []
    for r in range(1, t.numRows):
        d = {cols[c]: t[r, c].val for c in range(t.numCols)}
        out.append(tuple(float(d[k]) for k in ('tx', 'ty', 'tz', 'ry')) + (int(float(d.get('row', 0))),))
    return out


def _seed(ctx):
    try:
        return int(td.op(ctx['root']).par.Seed.eval())
    except Exception:  # noqa: BLE001
        return 0


def build(comp, ctx):
    C = ctx['config']
    rnd = random.Random(_seed(ctx) * 7919 + 17)
    catalogue = load_catalogue()
    rnd.shuffle(catalogue)
    catalogue = catalogue[:MAX_ITEMS]
    if not catalogue:
        log('WARN crowd: no catalogue cutouts in', CATALOGUE_DIR, '- using blank cards')
        catalogue = [('blank{}'.format(i), None,
                      (0.4 + 0.5 * rnd.random(), 0.3 + 0.5 * rnd.random(), 0.4 + 0.5 * rnd.random()))
                     for i in range(6)]
    n_items = len(catalogue)

    # Seat -> item: shuffled round-robin so every item appears about equally.
    seats = [s for s in _seats(ctx) if rnd.random() >= EMPTY_SEATS]
    order = list(range(n_items))
    groups = [[] for _ in range(n_items)]
    for i, s in enumerate(seats):
        if i % n_items == 0:
            rnd.shuffle(order)
        groups[order[i % n_items]].append(s)

    textures = create(comp, 'baseCOMP', 'textures', -400, 0, clear=True)
    st = _state[comp.path] = {'items': {}, 'shake': 0.0,
                              'fighters': ctx['fighters_chop'],
                              'max_y': C.CANVAS_Y}
    for k, (item_id, path, rgb) in enumerate(catalogue):
        group = groups[k]
        if not group:
            continue
        name = 'item{:02d}'.format(k)
        y = -k * 160
        tex = None
        if path is not None:
            tex = create(textures, 'moviefileinTOP', name, 0, -k * 120, file=path)
            setp(tex, filtertype='nearest')
        mat = ctx['make_mat'](comp, 'mat_' + name, (1, 1, 1), tex=tex, affine=True, x=-200, y=y)
        setp(mat, cullface='neither', alphatest=True, alphafunc='greater', alphathreshold=0.5)

        n = len(group)
        base = np.zeros((n, 6), dtype=np.float32)   # tx ty tz ry scale phase
        tint = np.ones((n, 3), dtype=np.float32)
        for i, (tx, ty, tz, ry, row) in enumerate(group):
            base[i] = (tx, ty, tz, ry, rnd.uniform(*SCALE_RANGE), rnd.uniform(0, math.tau))
            shade = 0.85 + 0.15 * rnd.random() - 0.04 * row
            tint[i] = rgb if path is None else (shade, shade, shade)
        ang = np.arctan2(base[:, 0], base[:, 2])     # seat angle around the ring
        st['items'][name] = {'base': base, 'tint': tint, 'ang': ang,
                             'speed': np.array([rnd.uniform(1.6, 3.2) for _ in range(n)],
                                               dtype=np.float32)}

        g = geo(comp, name, 0, y, material=mat)
        card = create(g, 'rectangleSOP', 'card', 0, 0, sizex=CARD_SIZE, sizey=CARD_SIZE,
                      ty=CARD_SIZE * 0.5, texture='face')
        flag_out(card)
        cb = create(comp, 'textDAT', 'xf_cb_' + name, 200, y - 60)
        cb.text = CHOP_CB_TEXT
        chop = create(comp, 'scriptCHOP', 'xf_' + name, 200, y, callbacks=cb.path)
        setp(g, instancing=True, instanceop=chop.path,
             instancetx='tx', instancety='ty', instancetz='tz',
             instancerx='rx', instancery='ry', instancerz='rz',
             instancesx='s', instancesy='s', instancesz='s',
             instancecolormode='replace',
             instancer='cr', instanceg='cg', instanceb='cb')

    ex = create(comp, 'executeDAT', 'crowd_update', 400, 0)
    ex.text = EXEC_TEXT
    ex.par.framestart = True
    ex.par.active = True
    update(comp)
    log('crowd:', len(seats), 'seats,', n_items, 'catalogue items')


def _shake(st):
    chop = td.op(st['fighters'])
    if chop is None:
        return 0.0
    c = chop.chan('shake')
    return float(c[0]) if c is not None else 0.0


def update(comp):
    """Per frame: compute every seat's transform, then cook the item CHOPs."""
    st = _state.get(comp.path)
    if st is None:
        return
    t = td.absTime.seconds
    # Excitement follows hits fast and calms down slowly.
    hit = _shake(st)
    st['shake'] = max(hit, st['shake'] * 0.96)
    excite = st['shake']
    # Mexican wave: a crest circling the arena every 9 s, active 2 of every 3 laps.
    wave_ang = (t * math.tau / 9.0) % math.tau - math.pi
    wave_on = 1.0 if (int(t / 9.0) % 3) != 2 else 0.0
    for name, it in st['items'].items():
        b = it['base']
        ph = b[:, 5]
        idle = 0.04 * np.abs(np.sin(t * it['speed'] + ph))
        jump = excite * 0.35 * np.abs(np.sin(t * 9.0 + ph))
        d = np.angle(np.exp(1j * (it['ang'] - wave_ang)))
        wave = wave_on * 0.45 * np.exp(-(d / 0.35) ** 2)
        out = np.empty((len(CHANS), len(b)), dtype=np.float32)
        out[0] = b[:, 0]
        out[1] = b[:, 1] + idle + jump + wave
        out[2] = b[:, 2]
        out[3] = 0.0
        out[4] = b[:, 3]
        out[5] = (4.0 + 6.0 * excite) * np.sin(t * 1.3 * it['speed'] + ph)
        out[6] = b[:, 4] * (1.0 + 0.08 * wave)
        out[7:10] = it['tint'].T * (1.0 + 0.25 * excite)
        it['out'] = out
        chop = comp.op('xf_' + name)
        if chop is not None:
            chop.cook(force=True)


def cook_item(scriptOp):
    st = _state.get(scriptOp.parent().path)
    scriptOp.clear()
    if st is None:
        return
    it = st['items'].get(scriptOp.name[3:])
    if it is None or 'out' not in it:
        return
    out = it['out']
    scriptOp.numSamples = out.shape[1]
    for i, name in enumerate(CHANS):
        scriptOp.appendChan(name).vals = out[i].tolist()
