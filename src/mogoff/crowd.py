"""crowd plug-in: museum objects as the audience.

Every seat in scene/seats gets one museum model (assets/museum/index.csv:
id,obj,tex,r,g,b; OBJs about 1 unit tall, facing +Z, with a JPG texture),
standing on the seat top and facing the ring; the models repeat to fill the
arena. Without museum models it falls back to the catalogue cutouts
(assets/catalogue) on quads. One Geometry COMP per item instances it from a
Script CHOP; an Execute DAT animates all seats every frame: idle bobbing, a Mexican
wave that runs around the arena, and a jump when the director's `shake`
channel spikes (hits).

Without models or cutouts on disk the crowd falls back to tinted blank cards, so the
cube always has an audience. Seat-to-item assignment follows the root Seed.
"""
import csv
import io
import math
import os
import random

import numpy as np
import td

from .util import create, geo, flag_out, setp, log, wire, Expr, asset, exists, read_text

CATALOGUE_DIR = 'assets/catalogue'
MUSEUM_DIR = 'assets/museum'
SATURATION = 0.35          # texture saturation multiplier (muted crowd)
BRIGHTNESS = 0.72          # texture value multiplier (darker crowd)
MODEL_HEIGHT = 1.25        # museum model height in metres at scale 1
MAX_ITEMS = 48
EMPTY_SEATS = 0.12        # fraction of seats left empty
CARD_SIZE = 0.95          # quad height/width in metres at scale 1
SCALE_RANGE = (0.8, 1.1)
HOP_HEIGHT = 0.35         # metres a seat jumps on a hit
HOP_RISE = 0.14           # seconds from the hit to the top of the jump
HOP_FALL = 0.4            # seconds back down
HOP_SPREAD = 0.05         # seconds of take-off spread across the crowd
WAVE_LAP = 9.0            # seconds per Mexican-wave lap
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


def load_catalogue():
    """[(id, png_file_par, (r, g, b))] from index.csv."""
    items = []
    index = CATALOGUE_DIR + '/index.csv'
    if exists(index):
        for row in csv.DictReader(io.StringIO(read_text(index))):
            rel = CATALOGUE_DIR + '/' + row.get('file', '')
            if not row.get('file') or not exists(rel):
                continue
            try:
                rgb = tuple(float(row[k]) / 255.0 for k in ('r', 'g', 'b'))
            except (KeyError, ValueError):
                rgb = (0.7, 0.7, 0.7)
            items.append((row.get('id') or os.path.splitext(os.path.basename(rel))[0],
                          asset(rel), rgb))
    return items


def load_museum():
    """[(id, obj_file_par, jpg_file_par or None, (r, g, b))] from index.csv."""
    items = []
    index = MUSEUM_DIR + '/index.csv'
    if not exists(index):
        return items
    for row in csv.DictReader(io.StringIO(read_text(index))):
        obj = MUSEUM_DIR + '/' + (row.get('obj') or '')
        if not row.get('obj') or not exists(obj):
            continue
        tex = MUSEUM_DIR + '/' + (row.get('tex') or '')
        try:
            rgb = tuple(float(row[k]) / 255.0 for k in ('r', 'g', 'b'))
        except (KeyError, ValueError):
            rgb = (0.8, 0.8, 0.8)
        items.append((row.get('id') or os.path.splitext(os.path.basename(obj))[0], asset(obj),
                      asset(tex) if row.get('tex') and exists(tex) else None, rgb))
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
    museum = load_museum()
    if museum:
        catalogue = [(i, tex, rgb, obj) for i, obj, tex, rgb in museum]
    else:
        catalogue = [(i, png, rgb, None) for i, png, rgb in load_catalogue()]
    rnd.shuffle(catalogue)
    catalogue = catalogue[:MAX_ITEMS]
    if not catalogue:
        log('WARN crowd: no catalogue cutouts in', CATALOGUE_DIR, '- using blank cards')
        catalogue = [('blank{}'.format(i), None,
                      (0.4 + 0.5 * rnd.random(), 0.3 + 0.5 * rnd.random(), 0.4 + 0.5 * rnd.random()), None)
                     for i in range(6)]
    n_items = len(catalogue)

    # Seat -> item: shuffled round-robin so every item appears about equally.
    # Entrance wall seats (far below the arena) are always full.
    seats = [s for s in _seats(ctx) if rnd.random() >= EMPTY_SEATS or s[1] < C.WALL_Y / 2]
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
    for k, (item_id, path, rgb, model) in enumerate(catalogue):
        group = groups[k]
        if not group:
            continue
        name = 'item{:02d}'.format(k)
        y = -k * 160
        tex = None
        if path is not None:
            tex = create(textures, 'moviefileinTOP', name, 0, -k * 120, file=path)
            setp(tex, filtertype='nearest')
            tex = create(textures, 'hsvadjustTOP', name + '_mute', 200, -k * 120,
                         saturationmult=SATURATION, valuemult=BRIGHTNESS)
            wire(textures.op(name), tex)
        mat = ctx['make_mat'](comp, 'mat_' + name, (1, 1, 1), tex=tex, affine=True, x=-200, y=y)
        setp(mat, cullface='neither')
        if model is None:
            setp(mat, alphatest=True, alphafunc='greater', alphathreshold=0.5)

        n = len(group)
        base = np.zeros((n, 6), dtype=np.float32)   # tx ty tz ry scale phase
        tint = np.ones((n, 3), dtype=np.float32)
        for i, (tx, ty, tz, ry, row) in enumerate(group):
            base[i] = (tx, ty, tz, ry, rnd.uniform(*SCALE_RANGE), rnd.uniform(0, math.tau))
            shade = 0.85 + 0.15 * rnd.random() - 0.04 * row
            if path is not None:
                tint[i] = (shade, shade, shade)
            else:
                grey = sum(rgb) / 3.0
                tint[i] = tuple(BRIGHTNESS * (grey + SATURATION * (c - grey)) * shade for c in rgb)
        ang = np.arctan2(base[:, 0], base[:, 2])     # seat angle around the ring
        st['items'][name] = {'base': base, 'tint': tint, 'ang': ang,
                             'speed': np.array([rnd.uniform(1.6, 3.2) for _ in range(n)],
                                               dtype=np.float32)}

        g = geo(comp, name, 0, y, material=mat)
        if model is not None:
            create(g, 'fileinSOP', 'model', 0, 0, file=model)
            # Stand the model on the seat: bottom of its bounds at y = 0.
            fit = create(g, 'transformSOP', 'fit', 200, 0, scale=MODEL_HEIGHT)
            wire(g.op('model'), fit)
            setp(fit, ty=Expr("-op('model').min[1] * {}".format(MODEL_HEIGHT)))
            flag_out(fit)
        else:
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
    log('crowd:', len(seats), 'seats,', n_items, 'museum models' if museum else 'catalogue items')


def _shake(st):
    chop = td.op(st['fighters'])
    if chop is None:
        return 0.0
    c = chop.chan('shake')
    return float(c[0]) if c is not None else 0.0


def _hop(tau):
    """One jump per seat, tau seconds after a hit: fast take-off, eased landing."""
    rise = np.sin(0.5 * math.pi * np.clip(tau / HOP_RISE, 0.0, 1.0))
    fall = 0.5 + 0.5 * np.cos(math.pi * np.clip((tau - HOP_RISE) / HOP_FALL, 0.0, 1.0))
    return np.where(tau < 0.0, 0.0, np.where(tau < HOP_RISE, rise, fall))


def _ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def update(comp):
    """Per frame: compute every seat's transform, then cook the item CHOPs."""
    st = _state.get(comp.path)
    if st is None:
        return
    t = td.absTime.seconds
    dt = max(0.0, min(0.1, t - st.get('t', t)))
    st['t'] = t
    # A hit is the frame the director's shake spikes; the crowd jumps on that frame.
    hit = _shake(st)
    if hit >= 0.99 > st.get('prev', 0.0) or hit > st.get('prev', 0.0) + 0.5:
        st['hits'] = (st.get('hits', []) + [t])[-3:]
    st['prev'] = hit
    # Excitement (sway, brightness) eases in on a hit and calms down over ~0.5 s.
    level = max(hit, st.get('level', 0.0) * math.exp(-dt / 0.3))
    st['level'] = level
    k = 1.0 - math.exp(-dt / (0.05 if level > st['shake'] else 0.25))
    st['shake'] += (level - st['shake']) * k
    excite = st['shake']
    # Mexican wave: a crest circling the arena every 9 s, on for 2 of every 3 laps,
    # fading in and out at the ends so no seat pops.
    cyc = t % (3 * WAVE_LAP)
    wave_on = _ease(cyc / 1.5) * _ease((2 * WAVE_LAP - cyc) / 1.5)
    wave_ang = (t * math.tau / WAVE_LAP) % math.tau - math.pi
    hits = st.get('hits', [])
    for name, it in st['items'].items():
        b = it['base']
        ph = b[:, 5]
        idle = 0.04 * np.sin(0.5 * (t * it['speed'] + ph)) ** 2
        jump = np.zeros(len(b), dtype=np.float32)
        lag = ph * (HOP_SPREAD / math.tau)
        for h in hits:
            jump = np.maximum(jump, _hop(t - h - lag))
        jump *= HOP_HEIGHT * (0.8 + 0.4 * (b[:, 4] - SCALE_RANGE[0]) / (SCALE_RANGE[1] - SCALE_RANGE[0]))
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
