"""Base scene: boxing ring, arena, bleachers, canopy and sky dome."""
import math

from . import config as C
from .lib import make_ps1_mat
from .util import create, geo, flag_out, setp, asset


def _boxes(g, specs, prefix='box'):
    """specs: list of (cx, cy, cz, sx, sy, sz). Merged into one output."""
    merge = create(g, 'mergeSOP', 'merge', 400, 0)
    for i, (cx, cy, cz, sx, sy, sz) in enumerate(specs):
        b = create(g, 'boxSOP', '{}{}'.format(prefix, i), 0, -i * 110,
                   sizex=sx, sizey=sy, sizez=sz, tx=cx, ty=cy, tz=cz)
        merge.inputConnectors[i].connect(b)
    return flag_out(merge)


def _tubes(g, specs, cols=6):
    """specs: list of (cx, cy, cz, axis, length, radius)."""
    merge = create(g, 'mergeSOP', 'merge', 400, 0)
    for i, (cx, cy, cz, axis, length, rad) in enumerate(specs):
        t = create(g, 'tubeSOP', 'tube{}'.format(i), 0, -i * 110,
                   orient=axis, rad1=rad, rad2=rad, height=length,
                   rows=2, cols=cols, tx=cx, ty=cy, tz=cz)
        merge.inputConnectors[i].connect(t)
    return flag_out(merge)


def _text_tex(parent, name, text, bg, fg, size=256, fontsize=60, x=0, y=0):
    return create(parent, 'textTOP', name, x, y,
                  outputresolution='custom', resolutionw=size, resolutionh=size,
                  text=text, font='Arial Black', fontsizex=fontsize,
                  fontcolorr=fg[0], fontcolorg=fg[1], fontcolorb=fg[2],
                  bgcolorr=bg[0], bgcolorg=bg[1], bgcolorb=bg[2], bgalpha=1)


def seat_rows():
    """Seat positions on the bleachers: (tx, ty, tz, ry), facing the ring."""
    rows = []
    n = int(C.BLEACHER_LENGTH / C.SEAT_SPACING)
    for side in range(4):
        ang = side * 90.0
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        for r in range(C.BLEACHER_ROWS):
            dist = C.BLEACHER_START + (r + 0.5) * C.BLEACHER_STEP_DEPTH
            top = (r + 1) * C.BLEACHER_STEP_RISE
            for k in range(n):
                along = (k - (n - 1) / 2.0) * C.SEAT_SPACING
                # local: x along the row, z = distance from centre
                x = along * ca + dist * sa
                z = -along * sa + dist * ca
                ry = math.degrees(math.atan2(-x, -z))  # face +Z toward centre
                rows.append((x, top, z, ry, side + 1, r))
    return rows


def pit_rows():
    """Ringside pit seats: (tx, ty, tz, ry), a sunken trench of spectators just
    outside the apron on all four sides, below the canvas, facing the ring. Each
    cube face sees the far and side arcs filling the band under the ring."""
    rows = []
    n = int(C.PIT_LENGTH / C.PIT_SPACING)
    for side in range(4):
        ang = side * 90.0
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        for r in range(C.PIT_ROWS):
            dist = C.PIT_START + r * C.PIT_STEP_DEPTH
            top = C.PIT_TOP + r * C.PIT_STEP_RISE
            for k in range(n):
                along = (k - (n - 1) / 2.0) * C.PIT_SPACING
                x = along * ca + dist * sa
                z = -along * sa + dist * ca
                ry = math.degrees(math.atan2(-x, -z))  # face +Z toward centre
                rows.append((x, top, z, ry, side + 1, r))
    return rows


def build(root):
    s = create(root, 'baseCOMP', 'scene', 0, 200, clear=True)
    mats = create(s, 'baseCOMP', 'mats', 800, 0, clear=True)
    texs = create(s, 'baseCOMP', 'textures', 800, -200, clear=True)

    # Circular MOG OFF logo, baked by tools/ring_logo.py
    canvas_tex = create(texs, 'moviefileinTOP', 'canvas_logo', 0, 0,
                        file=asset('assets/ring/logo.png'))
    floor_tex = create(texs, 'noiseTOP', 'floor_noise', 0, -300,
                       outputresolution='custom', resolutionw=64, resolutionh=64,
                       mono=True, amp=0.25, offset=0.85)

    def mat(name, color, **kw):
        return make_ps1_mat(mats, name, color, **kw)

    # The ring sits on the glass of the cube, so it gets no PS1 jitter: its
    # edges would flicker along the screen borders and seams.
    m_canvas = mat('canvas', (1, 1, 1), tex=canvas_tex, affine=True, snap=False)
    m_apron = mat('apron', C.COL_APRON, unlit=True, snap=False)
    apron_tex = create(texs, 'moviefileinTOP', 'apron_logo', 0, -150,
                       file=asset('assets/ring/apron.png'))
    m_apron_logo = mat('apron_logo', (1, 1, 1), tex=apron_tex, unlit=True, snap=False)
    m_post = mat('post', C.COL_POST, snap=False)
    m_ropes = [mat('rope{}'.format(i), c, snap=False) for i, c in enumerate(C.COL_ROPES)]
    m_red = mat('pad_red', C.COL_PAD_RED, snap=False)
    m_blue = mat('pad_blue', C.COL_PAD_BLUE, snap=False)
    m_white = mat('pad_white', C.COL_PAD_WHITE, snap=False)
    m_floor = mat('floor', C.COL_FLOOR, tex=floor_tex)
    m_bleach = mat('bleacher', C.COL_BLEACHER)
    m_truss = mat('truss', C.COL_TRUSS)
    m_lamp = mat('lamp', C.COL_LAMP, unlit=True)
    m_can = mat('can', C.COL_CAN)
    m_roof_red = mat('roof_red', C.COL_ROOF_RED, unlit=True)
    m_roof_navy = mat('roof_navy', C.COL_ROOF_NAVY, unlit=True)
    m_sky = mat('sky', (1, 1, 1), sky=True, unlit=True, snap=False)

    R, A, Y = C.RING_HALF, C.APRON_HALF, C.CANVAS_Y

    # Platform (apron skirt) and canvas top
    g = geo(s, 'ring_platform', 0, 0, material=m_apron)
    _boxes(g, [(0, Y / 2.0 - 0.02, 0, A * 2 - 0.02, Y - 0.04, A * 2 - 0.02)])
    # MOG OFF banner on the apron, one on the glass of each side
    g = geo(s, 'ring_apron_logo', 0, 150, material=m_apron_logo)
    merge = create(g, 'mergeSOP', 'merge', 400, 0)
    for k in range(4):
        q = create(g, 'gridSOP', 'banner{}'.format(k), 0, -k * 110, orient='xy',
                   sizex=2 * A, sizey=Y - 0.04, rows=2, cols=2)
        a = math.radians(90 * k)
        x = create(g, 'transformSOP', 'place{}'.format(k), 200, -k * 110, ry=90 * k,
                   tx=A * math.sin(a), ty=Y / 2.0 - 0.02, tz=A * math.cos(a))
        x.inputConnectors[0].connect(q)
        merge.inputConnectors[k].connect(x)
    flag_out(merge)
    g = geo(s, 'ring_canvas', 0, -150, material=m_canvas)
    grid = create(g, 'gridSOP', 'grid', 0, 0, orient='zx', sizex=A * 2, sizey=A * 2,
                  rows=24, cols=24, ty=Y)
    flag_out(grid)

    # Corner posts, flush in the cube corners (see config POST_HALF)
    P = C.POST_HALF
    post_h = C.POST_TOP - Y + 0.05
    g = geo(s, 'ring_posts', 0, -300, material=m_post)
    _boxes(g, [(sx * (R - P), Y + post_h / 2.0, sz * (R - P), 2 * P - 0.02, post_h, 2 * P - 0.02)
               for sx in (-1, 1) for sz in (-1, 1)])
    # Shaded, padded post faces on the glass, two per post, in its corner colour
    faces = {'red': [], 'blue': [], 'white': []}
    for k in range(4):
        a = math.radians(90 * k)
        for lx in (-(R - P), R - P):
            wx = lx * math.cos(a) + R * math.sin(a)
            wz = -lx * math.sin(a) + R * math.cos(a)
            col = 'red' if wx < 0 and wz < 0 else 'blue' if wx > 0 and wz > 0 else 'white'
            faces[col].append((k, lx))
    for j, (col, specs) in enumerate(faces.items()):
        tex = create(texs, 'moviefileinTOP', 'post_' + col, 200, -150 - j * 120,
                     file=asset('assets/ring/post_{}.png'.format(col)))
        setp(tex, filtertype='nearest')
        m = mat('post_face_' + col, (1, 1, 1), tex=tex, unlit=True, snap=False)
        g = geo(s, 'ring_post_faces_' + col, 200, -450 - j * 150, material=m)
        merge = create(g, 'mergeSOP', 'merge', 400, 0)
        for i, (k, lx) in enumerate(specs):
            q = create(g, 'gridSOP', 'face{}'.format(i), 0, -i * 110, orient='xy',
                       sizex=2 * P, sizey=post_h, rows=2, cols=2)
            a = math.radians(90 * k)
            x = create(g, 'transformSOP', 'place{}'.format(i), 200, -i * 110, ry=90 * k,
                       tx=lx * math.cos(a) + R * math.sin(a), ty=Y + post_h / 2.0,
                       tz=-lx * math.sin(a) + R * math.cos(a))
            x.inputConnectors[0].connect(q)
            merge.inputConnectors[i].connect(x)
        flag_out(merge)

    # Ropes: one geo per colour, four sides each, lying on the glass and
    # running into the posts so they turn the corner with them
    span = 2 * (R - P)
    e = R - C.ROPE_RADIUS
    for i, h in enumerate(C.ROPE_HEIGHTS):
        g = geo(s, 'ring_ropes{}'.format(i), 0, -450 - i * 150, material=m_ropes[i])
        y = Y + h
        _tubes(g, [(0, y, e, 'x', span, C.ROPE_RADIUS),
                   (0, y, -e, 'x', span, C.ROPE_RADIUS),
                   (e, y, 0, 'z', span, C.ROPE_RADIUS),
                   (-e, y, 0, 'z', span, C.ROPE_RADIUS)])

    # Turnbuckle pads: red corner (-,-), blue corner (+,+), neutrals white.
    # Flush with the glass like the posts, a little wider inwards.
    corners = {'pad_red': [(-1, -1)], 'pad_blue': [(1, 1)], 'pad_white': [(1, -1), (-1, 1)]}
    q = P + 0.03
    for k, (name, cs) in enumerate(corners.items()):
        g = geo(s, 'ring_' + name, 200, -k * 150, material=mats.op(name))
        specs = []
        for sx, sz in cs:
            for h in C.ROPE_HEIGHTS:
                specs.append((sx * (R - q), Y + h, sz * (R - q), 2 * q - 0.02, 0.26, 2 * q - 0.02))
        _boxes(g, specs)

    # Arena floor
    g = geo(s, 'arena_floor', 400, 0, material=m_floor)
    f = create(g, 'gridSOP', 'grid', 0, 0, orient='zx', sizex=70, sizey=70,
               rows=12, cols=12, ty=0)
    flag_out(f)

    # Bleachers: stepped stands on all four sides
    specs = []
    for side in range(4):
        for r in range(C.BLEACHER_ROWS):
            dist = C.BLEACHER_START + (r + 0.5) * C.BLEACHER_STEP_DEPTH
            top = (r + 1) * C.BLEACHER_STEP_RISE
            if side % 2 == 0:
                specs.append((0, top / 2.0, dist * (1 if side == 0 else -1),
                              C.BLEACHER_LENGTH, top, C.BLEACHER_STEP_DEPTH))
            else:
                specs.append((dist * (1 if side == 1 else -1), top / 2.0, 0,
                              C.BLEACHER_STEP_DEPTH, top, C.BLEACHER_LENGTH))
    g = geo(s, 'arena_bleachers', 400, -150, material=m_bleach)
    _boxes(g, specs)

    # Warm stadium floodlight banks on the far walls, above the stands
    housings, lamps = [], []
    for k in range(4):
        a = math.radians(90 * k)
        sa, ca = math.sin(a), math.cos(a)
        for t in (-6.5, -3.2, 3.2, 6.5):
            cx, cz = C.LIGHTS_DIST * sa + t * ca, C.LIGHTS_DIST * ca - t * sa
            w = (1.7, 0.45, 0.3) if k % 2 == 0 else (0.3, 0.45, 1.7)
            housings.append((cx, C.LIGHTS_Y, cz) + w)
            for r in (0.0,):
                for j in (-0.6, -0.2, 0.2, 0.6):
                    lx, lz = cx + j * ca - 0.17 * sa, cz - j * sa - 0.17 * ca
                    lw = (0.3, 0.28, 0.05) if k % 2 == 0 else (0.05, 0.28, 0.3)
                    lamps.append((lx, C.LIGHTS_Y + r, lz) + lw)
    _boxes(geo(s, 'arena_light_banks', 600, -300, material=m_post), housings)
    _boxes(geo(s, 'arena_light_lamps', 600, -450, material=mat('flood', C.COL_FLOOD, unlit=True)), lamps)

    # Low-poly canopy over the ring: box truss, par cans and a striped
    # hip roof, baked to OBJ by tools/canopy_mesh.py
    for k, (part, m) in enumerate((('truss', m_truss), ('cans', m_can), ('lenses', m_lamp),
                                   ('roof_red', m_roof_red), ('roof_navy', m_roof_navy))):
        g = geo(s, 'canopy_' + part, 400, -300 - k * 150, material=m)
        flag_out(create(g, 'fileinSOP', 'obj', 0, 0,
                        file=asset('assets/ring/canopy_{}.obj'.format(part))))

    # Sky dome (banded 90s sunset)
    g = geo(s, 'arena_sky', 400, -600, material=m_sky)
    sph = create(g, 'sphereSOP', 'sphere', 0, 0, type='mesh',
                 radx=C.SKY_RADIUS, rady=C.SKY_RADIUS, radz=C.SKY_RADIUS,
                 rows=48, cols=48)
    flag_out(sph)

    # Lights for materials that use TD's lighting (Phong/PBR)
    create(s, 'lightCOMP', 'key_light', 600, 0, lighttype='distant',
           tx=-3, ty=8, tz=-4, rx=-55, ry=-145,
           cr=1.0, cg=0.92, cb=0.8)
    create(s, 'ambientlightCOMP', 'ambient_light', 600, -150,
           cr=0.22, cg=0.18, cb=0.28)

    # Seat table for the crowd
    t = create(s, 'tableDAT', 'seats', 600, -300)
    t.clear()
    t.appendRow(['tx', 'ty', 'tz', 'ry', 'side', 'row'])
    for row in seat_rows() + pit_rows():
        t.appendRow(['{:.3f}'.format(v) if isinstance(v, float) else v for v in row])
    return s
