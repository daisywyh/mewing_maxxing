"""Small helpers for building TouchDesigner networks from Python."""
import os

import td

_log = []

# COMP whose VFS holds src/ and assets/ in an exported MogOff.tox (set by
# src/boot.py); None when running from the repo checkout.
EMBED = None


def asset(rel):
    """File parameter value for a repo-relative path (vfs: URL when embedded)."""
    return 'vfs:{}:{}'.format(EMBED, rel) if EMBED else rel


def _vfs(rel):
    for f in td.op(EMBED).vfs:
        if f.name == rel:
            return f
    return None


def exists(rel):
    if EMBED:
        return _vfs(rel) is not None
    return os.path.isfile(os.path.join(td.project.folder, rel))


def read_text(rel):
    if EMBED:
        f = _vfs(rel)
        if f is None:
            raise FileNotFoundError(rel)
        return bytes(f.byteArray).decode('utf-8')
    with open(os.path.join(td.project.folder, rel), newline='') as f:
        return f.read()


def log(*args):
    msg = ' '.join(str(a) for a in args)
    _log.append(msg)
    print('[mogoff]', msg)


def warnings():
    return list(_log)


def clear_log():
    del _log[:]


def setp(o, **pars):
    """Set parameters by name, logging (not raising) on unknown names."""
    for name, value in pars.items():
        p = getattr(o.par, name, None)
        if p is None:
            log('WARN no par', name, 'on', o.path)
            continue
        try:
            if isinstance(value, Expr):
                p.expr = value.text
            else:
                p.val = value
        except Exception as e:  # noqa: BLE001
            log('WARN cannot set', o.path, name, '=', value, ':', e)
    return o


class Expr:
    """Wrap a python expression string to bind it to a parameter."""

    def __init__(self, text):
        self.text = text


def create(parent, optype, name, x=0, y=0, clear=False, **pars):
    cls = getattr(td, optype)
    existing = parent.op(name)
    if existing is not None:
        existing.destroy()
    o = parent.create(cls, name)
    o.nodeX, o.nodeY = x, y
    if clear and o.isCOMP:
        for c in list(o.children):
            c.destroy()
    setp(o, **pars)
    return o


def text_dat(parent, name, text=None, file=None, x=0, y=0):
    d = create(parent, 'textDAT', name, x, y)
    if file is not None and EMBED:
        d.text = read_text(file)
    elif file is not None:
        setp(d, file=file)
        try:
            d.par.loadonstartpulse.pulse()
        except Exception:  # noqa: BLE001
            pass
        setp(d, syncfile=True)
    if text is not None:
        d.text = text
    return d


def geo(parent, name, x=0, y=0, material=None, **pars):
    g = create(parent, 'geometryCOMP', name, x, y, clear=True, **pars)
    if material is not None:
        setp(g, material=material.path if hasattr(material, 'path') else material)
    return g


def flag_out(sop):
    """Make a SOP the display + render output of its geo COMP."""
    for c in sop.parent().children:
        if c.isSOP:
            c.display = False
            c.render = False
    sop.display = True
    sop.render = True
    return sop


def wire(src, dst, index=0):
    """Connect src to input `index` of dst (appends on multi-input ops)."""
    if index < len(dst.inputConnectors):
        dst.inputConnectors[index].connect(src)
    else:
        src.outputConnectors[0].connect(dst)
    return dst
