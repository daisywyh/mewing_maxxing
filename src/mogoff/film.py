"""Film mode: Mog Off as a 16:9 film (root parameter Film).

The statues are the dancers. The director plays one finite, repeatable
tournament whose fights are duets (mirror, canon, unison, clash; see
director.py), and this module shoots it with one broadcast camera that cuts
with the choreography.

rig/cam_film      the film camera, moved every frame by update()
film/render       the scene at FILM_PIX (16:9, low res for the PS1 look)
film/post         PS1 post, upscaled to 1920x1080 with nearest filtering
film/frame        scene + HUD + the cube faces as a multiview strip + fade
film/out          the film frame (1920x1080)
film/rec          Movie File Out at 25 fps, driven by the Film Record parameter
film/window       preview window of film/out, opened by the Open Film Window toggle

Render Film (root pulse) renders the whole film offline: it turns Film on,
restarts the tournament, switches realtime off so no frame is dropped,
records until the director reports the film is done, then puts realtime back.
"""
import math

import td

from . import config as C
from . import director as D
from .util import create, setp, Expr, wire, log

FILM_W, FILM_H = 1920, 1080
FILM_PIX = (480, 270)      # render size, upscaled x4
FILM_FPS = 25.0
FILM_FILE = 'renders/mogoff_film.mov'
HUD_RES = 1280             # hud/out1 is square; the film shows it at full height
MULTIVIEW = 1.6            # seconds the unfolded cube opens the film
FADE = 1.5                 # seconds of fade to black at the very end
CAM_RADIUS = 6.2           # ringside dolly track: between the pit and the stands
MID_Y = C.CAM_Y            # the statues' mid height

EXEC_TEXT = '''import mogoff.film
def onFrameStart(frame):
\tmogoff.film.update(me.parent())
'''

_mem = {}


def build(root):
    lib = root.op('lib')
    R = "op('{}').par".format(root.path)
    cam = create(root.op('rig'), 'cameraCOMP', 'cam_film', 150, -150, clear=True,
                 far=300, near=0.1, viewanglemethod='horzfov')
    comp = create(root, 'baseCOMP', 'film', 600, 0, clear=True)
    from .output import geometry_pattern
    r = create(comp, 'renderTOP', 'render', 0, 0, camera=cam.path,
               geometry=geometry_pattern(root),
               lights='{0}/scene/key_light {0}/scene/ambient_light'.format(root.path),
               outputresolution='custom', resolutionw=FILM_PIX[0], resolutionh=FILM_PIX[1],
               antialias='aa1')
    p = create(comp, 'glslTOP', 'post', 160, 0, pixeldat=lib.op('ps1_post_frag').path,
               outputresolution='custom', resolutionw=FILM_W, resolutionh=FILM_H,
               vec0name='uLook')
    setp(p, vec0valuex=Expr(R + '.Colorlevels'), vec0valuey=Expr(R + '.Dither'))
    wire(r, p)
    hud = create(comp, 'selectTOP', 'hud', 160, -120, top=root.path + '/hud/out1')
    f = create(comp, 'glslmultiTOP', 'frame', 400, 0, pixeldat=lib.op('film_frag').path,
               outputresolution='custom', resolutionw=FILM_W, resolutionh=FILM_H,
               vec0name='uFilm')
    p.outputConnectors[0].connect(f)
    hud.outputConnectors[0].connect(f)
    for k in range(1, C.SIDES + 1):
        s = create(comp, 'selectTOP', 'side{}'.format(k), 160, -120 - k * 120,
                   top='{}/output/side{}'.format(root.path, k))
        s.outputConnectors[0].connect(f)
    out = create(comp, 'nullTOP', 'out', 560, 0)
    wire(f, out)
    rec = create(comp, 'moviefileoutTOP', 'rec', 720, 0, file=FILM_FILE, fps=FILM_FPS)
    setp(rec, record=Expr(R + '.Filmrecord'))
    wire(out, rec)
    # Preview window at half size; opened by the Open Film Window toggle.
    create(comp, 'windowCOMP', 'window', 720, -150, winop=out.path, title='Mog Off film', size='custom',
           winw=FILM_W // 2, winh=FILM_H // 2, borders=True, closeescape=True)
    ex = create(comp, 'executeDAT', 'film_update', 0, 200)
    ex.text = EXEC_TEXT
    ex.par.framestart = True
    ex.par.active = True
    _mem.clear()
    update(comp)
    return comp


# ---------------------------------------------------------------- shots

def _polar(ang, radius, y):
    """Point on a circle round the ring centre; ang is the director's line
    angle convention (x = cos, z = sin)."""
    return (radius * math.cos(ang), y, radius * math.sin(ang))


def _lerp(a, b, u):
    return tuple(x + (y - x) * u for x, y in zip(a, b))


def _ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def shot(info, durs):
    """The camera for this moment: (name, position, look-at point, horizontal
    fov). A pure function of the director's film_info, so the cut is the same
    on every render. Shots change only when the phase or the phrase does."""
    phase = D.PHASES[info['phase']]
    pt = info['pt']
    u = min(1.0, pt / max(0.01, durs[info['phase']]))
    line = info['line']
    side = line + math.pi / 2.0          # the side the unison chorus faces
    pa, pb = info['pose']['a'], info['pose']['b']
    mid = ((pa[0] + pb[0]) / 2.0, MID_Y, (pa[2] + pb[2]) / 2.0)
    rnd = info['round']
    if phase == 'title':
        if rnd == 1:
            # Crane down from the roof into the ring.
            pos = _lerp(_polar(side, 9.5, 8.0), _polar(side, CAM_RADIUS, MID_Y + 0.6), _ease(u))
            return 'crane', pos, (0.0, MID_Y, 0.0), 58.0
        # The challenger drops in: low and wide from behind the champion.
        champ = pa if info.get('last_winner', 0) == 0 else pb
        a = math.atan2(champ[2], champ[0])
        return 'entrance', _polar(a + 0.25, CAM_RADIUS, 1.7), (0.0, MID_Y + 0.5, 0.0), 62.0
    if phase == 'fight':
        phrase, lb = info['phrase'], info['beat']
        v = lb / D.PHRASE_BEATS
        if phrase == 'mirror':
            # Dead side-on and still: the mirror plane is the centre of frame.
            return 'mirror', _polar(side, CAM_RADIUS, MID_Y), mid, 54.0
        if phrase == 'canon':
            # Slow track from behind the follower, so the echo reads in depth.
            fol = pb if info['leader'] == 0 else pa
            a = math.atan2(fol[2], fol[0]) + (0.75 - 0.3 * v) * (1 if info['leader'] == 0 else -1)
            return 'canon', _polar(a, CAM_RADIUS, MID_Y + 0.9), mid, 56.0
        if phrase == 'unison':
            # Front on: both turn out to this camera. Slow push in.
            return 'unison', _polar(side, CAM_RADIUS - 1.2 * _ease(v), MID_Y - 0.3), mid, 56.0
        # clash: low ringside, drifting against the fighters' circling
        a = side + 0.5 * math.sin(pt * 0.45 + rnd)
        return 'clash', _polar(a, CAM_RADIUS - 0.4, 1.5), (mid[0], MID_Y - 0.2, mid[2]), 60.0
    w = info['winner'] if info['winner'] >= 0 else 0
    win = pa if w == 0 else pb
    if phase == 'ko':
        # Push in on the winner, low angle.
        a = math.atan2(win[2], win[0]) + 0.9
        pos = _polar(a, CAM_RADIUS - 1.6 * _ease(u), 1.6)
        return 'winner', pos, (win[0], MID_Y + 0.2, win[2]), 52.0
    if phase == 'countdown':
        # The crowd: from the ropes, pan along the stands.
        a = line + math.pi * (0.2 + 0.6 * u) + rnd
        return 'crowd', _polar(a, C.RING_HALF - 0.4, MID_Y + 1.2), \
            _polar(a, C.BLEACHER_START + 2.0, 2.2), 70.0
    if phase == 'implode':
        # Circle the champion, closing in as it collapses.
        a = side + 1.4 * u
        return 'implode', _polar(a, CAM_RADIUS - 2.0 * _ease(u), MID_Y + 0.4), \
            (win[0], MID_Y, win[2]), 54.0
    # end: the empty ring from above
    return 'end', _polar(side + 1.4, 8.0 + 1.5 * u, 6.5), (0.0, C.CANVAS_Y, 0.0), 58.0


def look_at(pos, target):
    """(rx, ry) in degrees for a TouchDesigner camera (looks down -Z) at pos
    to face target."""
    dx, dy, dz = (t - p for t, p in zip(target, pos))
    ry = math.degrees(math.atan2(-dx, -dz))
    rx = math.degrees(math.atan2(dy, math.hypot(dx, dz)))
    return rx, ry


def project(pt):
    """World point -> (x, y) film pixels with the current shot; None if behind
    the camera."""
    cam = _mem.get('cam')
    if cam is None:
        return None
    pos, rx, ry, fov = cam
    yaw, pitch = math.radians(ry), math.radians(rx)
    dx, dy, dz = (a - b for a, b in zip(pt, pos))
    # undo yaw, then pitch
    x = dx * math.cos(yaw) - dz * math.sin(yaw)
    z = dx * math.sin(yaw) + dz * math.cos(yaw)
    y = dy * math.cos(pitch) - (-z) * math.sin(pitch)
    depth = dy * math.sin(pitch) + (-z) * math.cos(pitch)
    if depth < 0.1:
        return None
    half_w = math.tan(math.radians(fov) / 2.0) * depth
    half_h = half_w * FILM_H / FILM_W
    return (0.5 + 0.5 * x / half_w) * FILM_W, (0.5 + 0.5 * y / half_h) * FILM_H


def hud_point(pt):
    """World point -> pixels on the square HUD as the film shows it."""
    xy = project(pt)
    if xy is None:
        return None
    k = float(HUD_RES) / FILM_H
    return (xy[0] - (FILM_W - FILM_H) / 2.0) * k, xy[1] * k


def set_shake(sx, sy):
    """HUD screen shake in HUD pixels; the film camera follows it."""
    _mem['shake'] = (sx, sy)


# ---------------------------------------------------------------- update

def active(root):
    p = getattr(root.par, 'Film', None)
    return bool(p.eval()) if p is not None else False


def update(comp):
    root = comp.parent()
    director = root.op('director')
    info = D.film_info(director) if director is not None else None
    cam = root.op('rig/cam_film')
    if info is None or cam is None or not info.get('pose'):
        return
    durs = D._durations(director)
    name, pos, target, fov = shot(info, durs)
    rx, ry = look_at(pos, target)
    sx, sy = _mem.get('shake', (0.0, 0.0))
    deg = fov / FILM_W * (float(FILM_H) / HUD_RES)
    ry += sx * deg
    rx -= sy * deg
    p = cam.par
    p.tx, p.ty, p.tz = pos
    p.rx, p.ry, p.rz = rx, ry, 0.0
    p.fov = fov
    _mem['cam'] = (pos, rx, ry, fov)
    _mem['shot'] = name

    phase = D.PHASES[info['phase']]
    multi = 1.0 if (phase == 'title' and info['round'] == 1 and info['pt'] < MULTIVIEW) else 0.0
    fade = 0.0
    hud_a = 1.0
    if phase == 'end':
        fade = 1.0 - max(0.0, min(1.0, (durs[info['phase']] - info['pt']) / FADE))
        hud_a = 0.0
    f = comp.op('frame')
    if f is not None:
        f.par.vec0valuex, f.par.vec0valuey, f.par.vec0valuez = multi, fade, hud_a
    if _mem.get('rendering') and info['done']:
        finish(root)


def render(root):
    """Render Film: record the whole film offline at FILM_FPS."""
    _mem['restore'] = (td.project.realTime, td.project.cookRate)
    td.project.cookRate = FILM_FPS
    td.project.realTime = False
    root.par.Film = True
    D.restart(root.op('director'))
    root.par.Filmrecord = True
    _mem['rendering'] = True
    log('film: rendering to', FILM_FILE)


def finish(root):
    root.par.Filmrecord = False
    _mem['rendering'] = False
    real, rate = _mem.pop('restore', (True, 60.0))
    td.project.realTime = real
    td.project.cookRate = rate
    log('film: done,', FILM_FILE)
