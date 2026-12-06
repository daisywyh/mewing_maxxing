# Text DAT <template>/custom_content/boot. Builds the Mog Off network into
# custom_content and wires it to the template outputs.
#   Repo checkout: Python and assets load from <project folder>/src, assets/.
#   Exported MogOff.tox: they load from the VFS of custom_content/embed, so
#   the .tox / .toe needs no other files (see tools/export.py). It rebuilds
#   itself if the template COMP is renamed or moved.
import importlib
import importlib.abc
import importlib.util
import os
import sys
import traceback

PKG = 'mogoff'
EXAMPLE_NODES = ('transform1', 'moviefilein1', 'audiofilein1')


class _VfsFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
	mogoff_vfs = True

	def __init__(self, comp_path):
		self.comp_path = comp_path

	def _file(self, name):
		files = {f.name: f for f in op(self.comp_path).vfs}
		rel = 'src/' + name.replace('.', '/')
		for cand in (rel + '/__init__.py', rel + '.py'):
			if cand in files:
				return cand, files[cand]
		return None, None

	def find_spec(self, name, path=None, target=None):
		if name != PKG and not name.startswith(PKG + '.'):
			return None
		rel, f = self._file(name)
		if f is None:
			return None
		return importlib.util.spec_from_loader(
			name, self, origin='vfs:' + rel, is_package=rel.endswith('__init__.py'))

	def create_module(self, spec):
		return None

	def exec_module(self, module):
		rel, f = self._file(module.__name__)
		code = bytes(f.byteArray).decode('utf-8')
		exec(compile(code, 'vfs:' + rel, 'exec'), module.__dict__)


def embed():
	e = me.parent().op('embed')
	return e if e is not None and len(list(e.vfs)) else None


def _reset_modules():
	sys.meta_path[:] = [f for f in sys.meta_path if not getattr(f, 'mogoff_vfs', False)]
	for name in sorted([m for m in sys.modules if m == PKG or m.startswith(PKG + '.')], reverse=True):
		del sys.modules[name]


def _log(cc, msg):
	print('[mogoff]', msg)
	try:
		cc.parent().Log(msg)
	except Exception:
		pass


def _display(cc):
	# MogOffWall.tox carries a 'display' DAT reading 'wall' (tools/export.py).
	d = cc.op('display')
	return d.text.strip() if d is not None else 'cube'


def _wire(cc, root):
	for n in EXAMPLE_NODES:
		o = cc.op(n)
		if o is not None:
			o.destroy()
	sel = cc.op('content')
	if sel is None:
		sel = cc.create(selectTOP, 'content')
		sel.nodeX, sel.nodeY = 100, 100
	wall = _display(cc) == 'wall'
	sel.par.top = root.name + ('/output/wall' if wall else '/output/strip')
	out1 = cc.op('out1')
	if out1 is not None:
		out1.inputConnectors[0].connect(sel)
	sil = cc.op('silence')
	if sil is None:
		sil = cc.create(constantCHOP, 'silence')
		sil.nodeX, sil.nodeY = 100, -100
		sil.par.const0name = 'chan1'
	out2 = cc.op('out2')
	if out2 is not None:
		out2.inputConnectors[0].connect(sil)
	res = cc.parent().op('default_resolution')
	if res is not None:
		res.par.const0value = 8640 if wall else 5120
		res.par.const1value = 2448 if wall else 1280


def build():
	cc = me.parent()
	if cc.fetch('built_frame', -1, search=False) == absTime.frame:
		return
	cc.store('built_frame', absTime.frame)
	cc.store('built_path', cc.path)
	_reset_modules()
	e = embed()
	if e is not None:
		sys.meta_path.insert(0, _VfsFinder(e.path))
	else:
		src = os.path.join(project.folder, 'src')
		if src not in sys.path:
			sys.path.insert(0, src)
	try:
		importlib.import_module(PKG + '.util').EMBED = e.path if e is not None else None
		root = importlib.import_module(PKG + '.build').build(cc)
		_wire(cc, root)
		for r in root.op('build_log').rows()[1:]:
			_log(cc, r[0].val)
	except Exception:
		_log(cc, 'BUILD FAILED\n' + traceback.format_exc())
