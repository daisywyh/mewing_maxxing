"""Builds MogOff.toe: template/template.toe with its template COMP replaced
by the exported MogOff.tox, and MogOffWall.toe from MogOffWall.tox
(run after tools/export.py).
    python3 tools/make_toe.py
"""
import os
import shutil
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = '/Applications/TouchDesigner.app/Contents/MacOS'
COMP = 'template'


def expand(path, work):
    dst = os.path.join(work, os.path.basename(path))
    shutil.copy(path, dst)
    subprocess.run([os.path.join(BIN, 'toeexpand'), dst], capture_output=True)  # exits 1 on success
    with open(dst + '.toc') as f:
        return dst, [l.rstrip('\n') for l in f if l.strip()]


def build_of(path):
    with open(path + '.dir/.build') as f:
        line = next(l for l in f if l.startswith('build '))
    return line.split()[1].encode()


def ours(line):
    return line == COMP + '.n' or line.startswith(COMP + '.') or line.startswith(COMP + '/')


def main(stem):
    work = tempfile.mkdtemp()
    toe, toe_toc = expand(os.path.join(ROOT, 'template', 'template.toe'), work)
    tox, tox_toc = expand(os.path.join(ROOT, stem + '.tox'), work)
    shutil.rmtree(toe + '.dir/' + COMP)
    for name in os.listdir(toe + '.dir'):
        if name.startswith(COMP + '.'):
            os.remove(os.path.join(toe + '.dir', name))
    shutil.copytree(tox + '.dir/' + COMP, toe + '.dir/' + COMP)
    # Stamp the file with the exporter's build so TouchDesigner versions in
    # between open it without a version-conflict prompt.
    old_build, new_build = build_of(toe), build_of(tox)
    shutil.copy(tox + '.dir/.build', toe + '.dir/.build')
    if len(old_build) == len(new_build):
        for d, _, names in os.walk(toe + '.dir/local'):
            for n in names:
                path = os.path.join(d, n)
                with open(path, 'rb') as f:
                    data = f.read()
                if old_build in data:
                    with open(path, 'wb') as f:
                        f.write(data.replace(old_build, new_build))
    for name in os.listdir(tox + '.dir'):
        if name.startswith(COMP + '.'):
            shutil.copy(os.path.join(tox + '.dir', name), toe + '.dir')
    new = [l for l in tox_toc if ours(l)]
    i = next(k for k, l in enumerate(toe_toc) if ours(l))
    toc = [l for l in toe_toc if not ours(l)]
    toc[i:i] = new
    with open(toe + '.toc', 'w') as f:
        f.write('\n'.join(toc) + '\n')
    out = os.path.join(work, stem + '.toe')
    os.rename(toe + '.dir', out + '.dir')
    os.rename(toe + '.toc', out + '.toc')
    os.remove(toe)
    subprocess.run([os.path.join(BIN, 'toecollapse'), out + '.dir'], capture_output=True)
    assert os.path.isfile(out), 'toecollapse failed'
    shutil.copy(out, os.path.join(ROOT, stem + '.toe'))
    shutil.rmtree(work)
    print('wrote', os.path.join(ROOT, stem + '.toe'))


if __name__ == '__main__':
    for n in ('MogOff', 'MogOffWall'):
        main(n)
