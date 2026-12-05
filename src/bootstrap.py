# Execute DAT /project1/bootstrap in MogOff.toe. Rebuilds /project1/mogoff
# from src/mogoff every time the project starts.
import importlib
import os
import sys
import traceback


def _src():
	return os.path.join(project.folder, 'src')


def build():
	src = _src()
	if src not in sys.path:
		sys.path.insert(0, src)
	for name in sorted([m for m in sys.modules if m == 'mogoff' or m.startswith('mogoff.')], reverse=True):
		del sys.modules[name]
	try:
		mogoff_build = importlib.import_module('mogoff.build')
		mogoff_build.build(op('/project1'))
	except Exception:
		print('[mogoff] BUILD FAILED\n' + traceback.format_exc())


def onStart():
	build()
	if os.environ.get('MOGOFF_DEV'):
		exec(open(os.path.join(project.folder, 'tools', 'devserver.py')).read(), {})
