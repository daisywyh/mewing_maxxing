"""Builds <template>/custom_content/mogoff from source. Called by
custom_content/boot (src/boot.py) on start and by the Rebuild pulse."""
import importlib
import traceback

from . import config as C
from . import lib, output, rig, scene
from .util import create, log, clear_log, warnings, setp

PLUGINS = ('director', 'fighters', 'crowd', 'hud')

PAREXEC_TEXT = '''def onPulse(par):
\tif par.name == 'Rebuild':
\t\tboot = me.parent(2).op('boot')
\t\tif boot is not None:
\t\t\trun("op(args[0]).module.build()", boot.path, delayFrames=1)
\telif par.name == 'Renderfilm':
\t\timport mogoff.film
\t\tmogoff.film.render(me.parent())

def onValueChange(par, prev):
\tif par.name == 'Wallwindow':
\t\tw = me.parent().op('output/window_wall')
\t\tif w is not None:
\t\t\t(w.par.winopen if par.eval() else w.par.winclose).pulse()
\telif par.name == 'Filmwindow':
\t\tw = me.parent().op('film/window')
\t\tif w is not None:
\t\t\t(w.par.winopen if par.eval() else w.par.winclose).pulse()
\telif par.name in ('Film', 'Filmroster'):
\t\timport mogoff.director
\t\tmogoff.director.restart(me.parent().op('director'))
'''


def _custom_pars(root):
    page = root.appendCustomPage('Mog Off')
    page.appendPulse('Rebuild', label='Rebuild From Source')
    p = page.appendInt('Pixelres', label='Render Pixel Res')[0]
    p.default, p.normMin, p.normMax, p.min, p.clampMin = C.RENDER_RES, 120, 1280, 16, True
    page.appendToggle('Snap', label='PS1 Vertex Snap')[0].default = True
    p = page.appendInt('Colorlevels', label='Colour Levels')[0]
    p.default, p.normMin, p.normMax = 31, 2, 255
    p = page.appendFloat('Dither', label='Dither')[0]
    p.default, p.normMin, p.normMax = 1.0, 0.0, 2.0
    page.appendToggle('Guides', label='Side Labels')[0].default = False
    page.appendToggle('Record', label='Record Sides To renders/')[0].default = False
    page.appendInt('Seed', label='Seed')[0].default = 0
    p = page.appendInt('Wallmonitor', label='Wall Monitor')[0]
    p.default, p.normMin, p.normMax, p.min, p.clampMin = 1, 0, 4, 0, True
    page.appendToggle('Wallwindow', label='Open Wall Window')[0].default = False
    # Film mode: one finite tournament of duets, shot in 16:9 (film.py).
    page.appendToggle('Film', label='Film Mode')[0].default = False
    p = page.appendInt('Filmroster', label='Film Roster Size')[0]
    p.default, p.normMin, p.normMax, p.min, p.clampMin = 6, 2, 12, 2, True
    page.appendToggle('Filmwindow', label='Open Film Window')[0].default = False
    page.appendToggle('Filmrecord', label='Record Film To renders/')[0].default = False
    page.appendPulse('Renderfilm', label='Render Film (offline, 25 fps)')
    for p in root.customPars:
        if not p.isPulse:
            p.val = p.default


def make_ctx(root):
    return {
        'root': root.path,
        'config': C,
        'lib': root.op('lib').path,
        'fighters_chop': root.path + '/director/fighters',
        'seats': root.path + '/scene/seats',
        'side_res': C.SIDE_RES,
        'make_mat': lib.make_ps1_mat,
    }


def _plugin(root, name, ctx, x):
    comp = create(root, 'baseCOMP', name, x, 0, clear=True)
    try:
        mod = importlib.import_module('mogoff.' + name)
        mod.build(comp, ctx)
    except Exception:  # noqa: BLE001
        log('ERROR in plugin', name, '- using placeholder\n' + traceback.format_exc())
        for c in list(comp.children):
            c.destroy()
        from . import placeholders
        getattr(placeholders, 'build_' + name)(comp, ctx)
    return comp


def build(project_comp):
    clear_log()
    old = project_comp.op('mogoff')
    saved = {}
    if old is not None:
        saved = {p.name: p.eval() for p in old.customPars if not p.isPulse and p.name != 'Filmrecord'}
        old.destroy()
    root = create(project_comp, 'baseCOMP', 'mogoff', 0, 0, clear=True)
    _custom_pars(root)
    for k, v in saved.items():
        if hasattr(root.par, k):
            setattr(root.par, k, v)

    lib.build(root)
    scene.build(root)
    ctx = make_ctx(root)
    _plugin(root, 'director', ctx, -400)
    rig.build(root)
    for i, name in enumerate(('fighters', 'crowd', 'hud')):
        _plugin(root, name, ctx, -200 + i * 200)
    from . import rim
    rim.build(root)
    output.build(root)
    from . import film
    film.build(root)

    pe = create(root, 'parameterexecuteDAT', 'rebuild_exec', 600, 400)
    pe.text = PAREXEC_TEXT
    setp(pe, op=root.path, pars='Rebuild Wallwindow Film Filmwindow Filmroster Renderfilm', onpulse=True, valuechange=True)
    if root.par.Filmwindow.eval():
        import td
        td.run("op(args[0]).par.winopen.pulse()", root.path + '/film/window', delayFrames=30)
    if root.par.Wallwindow.eval():
        import td
        td.run("op(args[0]).par.winopen.pulse()", root.path + '/output/window_wall', delayFrames=30)

    t = create(root, 'tableDAT', 'build_log', 600, 200)
    t.clear()
    t.appendRow(['message'])
    for w in warnings():
        t.appendRow([w])
    log('built', root.path, 'with', len(warnings()), 'log lines')
    return root
