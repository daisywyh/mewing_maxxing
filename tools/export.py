"""Exports the standalone deliverables (run inside MogOffDev.toe):
    tools/td.sh tools/export.py && python3 tools/make_toe.py

Also writes MogOffWall.tox (entrance wall on out_1). Embeds src/ and assets/ in the VFS of template/custom_content/embed, adds a
start/create Execute DAT that builds the piece from there, and saves the
template COMP as MogOff.tox with no built network inside. The dev network
is rebuilt afterwards.
"""
import os

ROOT = project.folder
SKIP = ('assets/ring/fonts', 'assets/face/mewing_ref.png')
BOOT_EXEC = '''def onStart():
\tme.parent().op('boot').module.build()

def onCreate():
\tme.parent().op('boot').module.build()

def onFrameStart(frame):
\tif me.parent().fetch('built_path', None, search=False) != me.parent().path:
\t\tme.parent().op('boot').module.build()
'''


def files():
	for top in ('src/mogoff', 'src/shaders', 'assets'):
		for d, _, names in os.walk(os.path.join(ROOT, top)):
			for n in sorted(names):
				rel = os.path.relpath(os.path.join(d, n), ROOT)
				if n.startswith('.') or n.endswith('.pyc') or rel.startswith(SKIP):
					continue
				yield rel


t = op('/project1/template')
cc = t.op('custom_content')
boot = cc.op('boot')
e = cc.op('embed')
if e is not None:
	e.destroy()
e = cc.create(baseCOMP, 'embed')
e.nodeX, e.nodeY = -300, -450
n = 0
for rel in files():
	e.vfs.addFile(os.path.join(ROOT, rel), overrideName=rel)
	n += 1
boot.par.syncfile = False
boot.text = open(os.path.join(ROOT, 'src', 'boot.py')).read()
boot.par.file = ''
ex = cc.create(executeDAT, 'boot_exec')
ex.nodeX, ex.nodeY = -300, -600
ex.text = BOOT_EXEC
ex.par.start = True
ex.par.create = True
ex.par.framestart = True
cc.op('mogoff').destroy()
t.save(os.path.join(ROOT, 'MogOff.tox'))
print('exported MogOff.tox with', n, 'embedded files')
# Entrance wall: same file, but out_1 carries the wall at 8640x2448.
disp = cc.create(textDAT, 'display')
disp.nodeX, disp.nodeY = -300, -750
disp.text = 'wall'
t.save(os.path.join(ROOT, 'MogOffWall.tox'))
disp.destroy()
print('exported MogOffWall.tox')

ex.destroy()
e.destroy()
boot.par.file = 'src/boot.py'
boot.par.syncfile = True
cc.unstore('built_frame')
cc.unstore('built_path')
boot.module.build()
