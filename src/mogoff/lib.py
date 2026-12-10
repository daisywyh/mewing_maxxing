"""Shared library COMP: shader DATs and the PS1 material factory.

Other parts of the piece should make their materials with make_ps1_mat so
everything on the cube shares one look.
"""
from . import config as C
from .util import create, text_dat, setp, log

SHADER_DIR = 'src/shaders'
_lib = None


def build(root):
    global _lib
    lib = create(root, 'baseCOMP', 'lib', 0, 400, clear=True)
    text_dat(lib, 'ps1_mat_vert', file=SHADER_DIR + '/ps1_mat.vert', x=0, y=0)
    text_dat(lib, 'ps1_mat_frag', file=SHADER_DIR + '/ps1_mat.frag', x=0, y=-150)
    text_dat(lib, 'ps1_post_frag', file=SHADER_DIR + '/ps1_post.frag', x=0, y=-300)
    text_dat(lib, 'strip_frag', file=SHADER_DIR + '/strip.frag', x=0, y=-450)
    text_dat(lib, 'wall_banner_frag', file=SHADER_DIR + '/wall_banner.frag', x=0, y=-600)
    text_dat(lib, 'film_frag', file=SHADER_DIR + '/film.frag', x=0, y=-750)
    white = create(lib, 'constantTOP', 'white', 200, 0,
                   outputresolution='custom', resolutionw=4, resolutionh=4,
                   colorr=1, colorg=1, colorb=1, alpha=1)
    _lib = lib
    return lib


def make_ps1_mat(parent, name, color=(1, 1, 1), alpha=1.0, tex=None,
                 affine=False, unlit=False, sky=False, snap=True, x=0, y=0):
    """Create a GLSL MAT using the PS1 shader.

    color: diffuse multiplier, tex: TOP (or path) sampled with nearest
    filtering, affine: PS1 texture warp, unlit: skip lighting and fog,
    sky: banded sunset gradient (for the sky dome), snap: vertex jitter.
    """
    lib = _lib
    m = create(parent, 'glslMAT', name, x, y)
    setp(m, vdat=lib.op('ps1_mat_vert').path, pdat=lib.op('ps1_mat_frag').path)
    tex_mode = 0
    if tex is not None:
        tex_mode = 2 if affine else 1
    snap_expr = "op('{}').par.Pixelres.eval() if op('{}').par.Snap.eval() else 0".format(
        lib.parent().path, lib.parent().path)
    setp(m, vec0name='uDiffuse', vec0valuex=color[0], vec0valuey=color[1],
         vec0valuez=color[2], vec0valuew=alpha)
    setp(m, vec1name='uMode', vec1valuex=tex_mode, vec1valuey=1 if unlit else 0,
         vec1valuez=1 if sky else 0, vec1valuew=0)
    setp(m, vec2name='uWobble', vec2valuey=C.WOBBLE_PX, vec2valuez=C.WOBBLE_RATE)
    m.par.vec2valuex.expr = 'absTime.seconds'
    setp(m, vec3name='uRim', vec3valuex=0, vec3valuey=0, vec3valuez=0, vec3valuew=0)   # rim light (rgb, strength), set per fighter by rim.py
    if snap:
        try:
            m.par.vec1valuew.expr = snap_expr
        except Exception as e:  # noqa: BLE001
            log('WARN snap expr', e)
    tex_path = tex.path if hasattr(tex, 'path') else (tex or lib.op('white').path)
    setp(m, sampler0name='sTex', sampler0top=tex_path)
    if sky:
        setp(m, cullface='neither')
    if alpha < 1.0:
        setp(m, blending=True)
    return m
