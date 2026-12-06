"""Render, PS1 post, HUD overlay and the cube outputs.

output/side1..side4  final 1280x1280 TOP per cube side (the deliverable)
output/strip         the four sides left to right (5120x1280)
output/window        Window COMP showing the strip (open it for the cube)
output/rec           Movie File Out of the strip, driven by the Record parameter
output/wall          entrance LED wall (8640x2448): the audience only, same crowd and clock
output/window_wall   borderless full-screen window of the wall on the Wall Monitor
                     display; opened by the Open Wall Window toggle
"""
from . import config as C
from .util import create, setp, Expr, wire, asset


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

    strip = create(out, 'glslmultiTOP', 'strip', 800, -240,
                   pixeldat=lib.op('strip_frag').path, outputresolution='custom',
                   resolutionw=C.SIDE_RES * C.SIDES, resolutionh=C.SIDE_RES)
    for i in range(C.SIDES):
        out.op('side{}'.format(i + 1)).outputConnectors[0].connect(strip)
    # One recorder on the strip, so a recording can never drift between sides.
    rec = create(out, 'moviefileoutTOP', 'rec', 960, -240, file='renders/mogoff_strip.mov')
    setp(rec, record=Expr(R + '.Record'))
    wire(strip, rec)

    # Entrance wall: an endless stand of the same crowd instances (same items,
    # clock and bobbing as the cube), under a scrolling MOG OFF / names banner.
    wr = create(out, 'renderTOP', 'render_wall', 0, -800,
                camera=root.op('rig/cam_wall').path,
                geometry='{0}/crowd/* {0}/scene/wall_*'.format(root.path),
                lights='{0}/scene/key_light {0}/scene/ambient_light'.format(root.path),
                outputresolution='custom', resolutionw=C.WALL_PIX_W, resolutionh=C.WALL_PIX_H,
                antialias='aa1')
    wp = create(out, 'glslTOP', 'post_wall', 160, -800,
                pixeldat=lib.op('ps1_post_frag').path,
                outputresolution='custom', resolutionw=C.WALL_W, resolutionh=C.WALL_H,
                vec0name='uLook')
    setp(wp, vec0valuex=Expr(R + '.Colorlevels'), vec0valuey=Expr(R + '.Dither'))
    wire(wr, wp)
    art = create(out, 'moviefileinTOP', 'banner_art', 0, -960, file=asset('assets/ring/apron.png'))
    hud = root.path + '/hud'
    names = create(out, 'textTOP', 'banner_names', 0, -1040, outputresolution='custom',
                   resolutionw=1536, resolutionh=256, font='Arial Black', italic=True,
                   fontsizex=220, fontautosize='fitiffat', alignx='center', aligny='center',
                   borderspace1=60, borderspace2=50, fontcolorr=1, fontcolorg=1, fontcolorb=1,
                   fontalpha=1, bgalpha=0)
    names.par.text.expr = ("op('{0}/txt_name_a').par.text.eval().upper() + '   VS   ' + "
                           "op('{0}/txt_name_b').par.text.eval().upper()").format(hud)
    ban = create(out, 'glslTOP', 'banner_wall', 160, -960,
                 pixeldat=lib.op('wall_banner_frag').path,
                 outputresolution='custom', resolutionw=C.WALL_W, resolutionh=C.WALL_H,
                 vec0name='uB', vec0valuey=C.WALL_BANNER_H, vec0valuez=C.WALL_BANNER_SPEED,
                 vec0valuew=C.WALL_BANNER_PIX)
    ban.par.vec0valuex.expr = 'absTime.seconds'
    wire(art, ban, 0)
    wire(names, ban, 1)
    ov = create(out, 'overTOP', 'over_wall', 320, -880,
                outputresolution='custom', resolutionw=C.WALL_W, resolutionh=C.WALL_H)
    wire(ban, ov, 0)
    wire(wp, ov, 1)
    wall = create(out, 'nullTOP', 'wall', 480, -880)
    wire(ov, wall)
    ww = create(out, 'windowCOMP', 'window_wall', 640, -880,
                winop=wall.path, title='Mog Off entrance wall', location='specifymonitor',
                size='fill', borders=False, dpiscaling='native', closeescape=False)
    setp(ww, monitor=Expr(R + '.Wallmonitor'))
    return out
