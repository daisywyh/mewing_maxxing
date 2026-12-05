"""Stand-in implementations of the plug-in parts. Each plug-in module
(director, fighters, crowd, hud) starts as a thin wrapper around these and
is replaced by its own implementation."""
import math

import td

from . import config as C
from .lib import make_ps1_mat
from .util import create, geo, flag_out, setp, Expr

FIGHTER_CHANS = ('a_tx', 'a_ty', 'a_tz', 'a_ry', 'b_tx', 'b_ty', 'b_tz', 'b_ry', 'shake')

DIRECTOR_EXEC = '''import mogoff.placeholders
def onFrameStart(frame):
\tmogoff.placeholders.director_update(me.parent())
'''


def build_director(comp, ctx):
    chop = create(comp, 'constantCHOP', 'fighters', 0, 0)
    for i, name in enumerate(FIGHTER_CHANS):
        setp(chop, **{'const{}name'.format(i): name})
    ex = create(comp, 'executeDAT', 'director_update', 0, -150)
    ex.text = DIRECTOR_EXEC
    ex.par.framestart = True
    ex.par.active = True
    director_update(comp)


def director_update(comp):
    """Heads circle each other, bob, and lunge in now and then."""
    t = td.absTime.seconds
    chop = comp.op('fighters')
    ang = t * 0.55 + 0.35 * math.sin(t * 0.23)
    lunge = max(0.0, math.sin(t * 1.7)) ** 8
    r = C.ORBIT_RADIUS * (1.0 - 0.45 * lunge)
    ax, az = -r * math.cos(ang), -r * math.sin(ang)
    bx, bz = -ax, -az
    vals = (ax, C.HEAD_Y + 0.12 * math.sin(t * 2.1), az,
            math.degrees(math.atan2(bx - ax, bz - az)),
            bx, C.HEAD_Y + 0.12 * math.sin(t * 2.1 + 1.9), bz,
            math.degrees(math.atan2(ax - bx, az - bz)),
            lunge)
    for i, v in enumerate(vals):
        setattr(chop.par, 'const{}value'.format(i), v)


def build_fighters(comp, ctx):
    chop = ctx['fighters_chop']
    for who, color in (('a', (0.95, 0.35, 0.25)), ('b', (0.25, 0.55, 0.95))):
        m = make_ps1_mat(comp, 'mat_' + who, color, x=-200)
        g = geo(comp, 'fighter' + who.upper(), 0, 0 if who == 'a' else -200, material=m)
        for axis in ('tx', 'ty', 'tz', 'ry'):
            setp(g, **{axis: Expr("op('{}')['{}_{}']".format(chop, who, axis))})
        head = create(g, 'sphereSOP', 'head', 0, 0, type='poly', freq=2,
                      radx=C.HEAD_RADIUS * 0.85, rady=C.HEAD_RADIUS, radz=C.HEAD_RADIUS * 0.9)
        nose = create(g, 'boxSOP', 'nose', 0, -120, sizex=0.12, sizey=0.16, sizez=0.2,
                      tz=C.HEAD_RADIUS * 0.9)
        merge = create(g, 'mergeSOP', 'merge', 200, 0)
        merge.inputConnectors[0].connect(head)
        merge.inputConnectors[1].connect(nose)
        flag_out(merge)


def build_crowd(comp, ctx):
    """Grey boxes on every other seat; the catalogue crowd replaces this."""
    seats = td.op(ctx['seats'])
    m = make_ps1_mat(comp, 'mat_crowd', (0.55, 0.5, 0.6), x=-200)
    g = geo(comp, 'crowd_placeholder', 0, 0, material=m)
    merge = create(g, 'mergeSOP', 'merge', 400, 0)
    n = 0
    for r in range(1, seats.numRows, 2):
        tx, ty, tz = (float(seats[r, c].val) for c in ('tx', 'ty', 'tz'))
        b = create(g, 'boxSOP', 'item{}'.format(n), 0, -n * 30,
                   sizex=0.5, sizey=0.7, sizez=0.5, tx=tx, ty=ty + 0.35, tz=tz)
        merge.inputConnectors[n].connect(b)
        n += 1
    flag_out(merge)


def build_hud(comp, ctx):
    """Transparent overlays with a small side label for checking the cube
    mapping; the real HUD replaces this. Must provide hud/out1..out4."""
    res = ctx['side_res']
    for i in range(C.SIDES):
        k = i + 1
        t = create(comp, 'textTOP', 'label{}'.format(k), 0, -i * 150,
                   outputresolution='custom', resolutionw=res, resolutionh=res,
                   text='SIDE {}'.format(k), font='Arial Black', fontsizex=36,
                   alignx='left', aligny='bottom', positionx=40, positiony=40,
                   fontcolorr=1, fontcolorg=1, fontcolorb=1, bgalpha=0)
        setp(t, fontalpha=Expr("0.6 if op('{}').par.Guides else 0".format(ctx['root'])))
        n = create(comp, 'nullTOP', 'out{}'.format(k), 200, -i * 150)
        n.inputConnectors[0].connect(t)
