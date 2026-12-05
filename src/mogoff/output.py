"""Render, PS1 post, HUD overlay and the cube outputs.

output/side1..side4  final 1280x1280 TOP per cube side (the deliverable)
output/strip         the four sides left to right (5120x1280)
output/window        Window COMP showing the strip (open it for the cube)
output/rec1..rec4    Movie File Out per side, driven by the Record parameter
"""
from . import config as C
from .util import create, setp, Expr, wire


def geometry_pattern(root):
    return ' '.join('{}/{}/*'.format(root.path, c) for c in ('scene', 'fighters', 'crowd'))


def build(root):
    out = create(root, 'baseCOMP', 'output', 400, 200, clear=True)
    lib = root.op('lib')
    R = "op('{}').par".format(root.path)
    for i in range(C.SIDES):
        k = i + 1
        y = -i * 160
        r = create(out, 'renderTOP', 'render{}'.format(k), 0, y,
                   camera=root.op('rig/cam{}'.format(k)).path,
                   geometry=geometry_pattern(root),
                   lights='{0}/scene/key_light {0}/scene/ambient_light'.format(root.path),
                   outputresolution='custom', antialias='aa1')
        setp(r, resolutionw=Expr(R + '.Pixelres'), resolutionh=Expr(R + '.Pixelres'))
        p = create(out, 'glslTOP', 'post{}'.format(k), 160, y,
                   pixeldat=lib.op('ps1_post_frag').path,
                   outputresolution='custom', resolutionw=C.SIDE_RES, resolutionh=C.SIDE_RES,
                   vec0name='uLook')
        setp(p, vec0valuex=Expr(R + '.Colorlevels'), vec0valuey=Expr(R + '.Dither'))
        wire(r, p)
        h = create(out, 'selectTOP', 'hud{}'.format(k), 160, y - 60,
                   top='{}/hud/out{}'.format(root.path, k))
        o = create(out, 'overTOP', 'over{}'.format(k), 320, y,
                   outputresolution='custom', resolutionw=C.SIDE_RES, resolutionh=C.SIDE_RES)
        wire(h, o, 0)
        wire(p, o, 1)
        n = create(out, 'nullTOP', 'side{}'.format(k), 480, y)
        wire(o, n)
        rec = create(out, 'moviefileoutTOP', 'rec{}'.format(k), 640, y,
                     file='renders/side{}.mov'.format(k))
        setp(rec, record=Expr(R + '.Record'))
        wire(n, rec)

    strip = create(out, 'glslmultiTOP', 'strip', 800, -240,
                   pixeldat=lib.op('strip_frag').path, outputresolution='custom',
                   resolutionw=C.SIDE_RES * C.SIDES, resolutionh=C.SIDE_RES)
    for i in range(C.SIDES):
        out.op('side{}'.format(i + 1)).outputConnectors[0].connect(strip)
    create(out, 'windowCOMP', 'window', 960, -240, clear=True, winop=strip.path,
           winw=C.SIDE_RES * C.SIDES, winh=C.SIDE_RES, borders=False, title='Mog Off')
    return out
