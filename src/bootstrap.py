# Execute DAT /project1/bootstrap in MogOffDev.toe (development only).
# Loads the playback template (template/template.tox) as /project1/template
# and builds the piece into its custom_content from src/ on every start.
# The deliverables MogOff.tox / MogOff.toe come from tools/export.py.
import os


def _template():
	t = op('/project1/template')
	if t is None:
		t = op('/project1').loadTox(os.path.join(project.folder, 'template', 'template.tox'))
		t.nodeX, t.nodeY = 0, -300
	return t


def _boot(cc):
	b = cc.op('boot')
	if b is None:
		b = cc.create(textDAT, 'boot')
		b.nodeX, b.nodeY = -300, -300
	if b.par.file.eval() != 'src/boot.py' or not b.par.syncfile.eval():
		b.par.file = 'src/boot.py'
		b.par.loadonstartpulse.pulse()
		b.par.syncfile = True
	return b


def build():
	old = op('/project1/mogoff')
	if old is not None:
		old.destroy()
	_boot(_template().op('custom_content')).module.build()


def onStart():
	build()
	if os.environ.get('MOGOFF_DEV'):
		exec(open(os.path.join(project.folder, 'tools', 'devserver.py')).read(), {})
