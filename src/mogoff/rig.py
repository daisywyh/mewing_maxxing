"""Four-camera cube rig. Every frame the cameras are placed from the
fighter transforms in director/fighters (see config.SIDE_VIEWS)."""
import math
import random

import td

from . import config as C
from .util import create

EXEC_TEXT = '''import mogoff.rig
def onFrameStart(frame):
\tmogoff.rig.update(me.parent())
'''


def build(root):
    rig = create(root, 'baseCOMP', 'rig', 200, 200, clear=True)
    for i in range(C.SIDES):
        create(rig, 'cameraCOMP', 'cam{}'.format(i + 1), i * 150, 0, clear=True,
               near=0.05, far=200)
    ex = create(rig, 'executeDAT', 'rig_update', 0, -200)
    ex.text = EXEC_TEXT
    ex.par.framestart = True
    ex.par.active = True
    update(rig)
    return rig


def _chan(chop, name, default):
    if chop is None:
        return default
    c = chop.chan(name)
    return default if c is None else c.eval()


def _look(cam, pos, target, fov, roll=0.0):
    dx, dy, dz = (target[i] - pos[i] for i in range(3))
    h = math.hypot(dx, dz)
    p = cam.par
    p.tx, p.ty, p.tz = pos
    p.rx = math.degrees(math.atan2(dy, h))
    p.ry = math.degrees(math.atan2(-dx, -dz))
    p.rz = roll
    p.fov = fov


def fighter_positions(root):
    chop = root.op('director/fighters')
    a = (_chan(chop, 'a_tx', -C.ORBIT_RADIUS), _chan(chop, 'a_ty', C.HEAD_Y), _chan(chop, 'a_tz', 0.0))
    b = (_chan(chop, 'b_tx', C.ORBIT_RADIUS), _chan(chop, 'b_ty', C.HEAD_Y), _chan(chop, 'b_tz', 0.0))
    shake = _chan(chop, 'shake', 0.0)
    return a, b, shake


def update(rig):
    root = rig.parent()
    a, b, shake = fighter_positions(root)
    dx, dz = b[0] - a[0], b[2] - a[2]
    L = math.hypot(dx, dz) or 1.0
    dx, dz = dx / L, dz / L
    nx, nz = -dz, dx
    mid = tuple((a[i] + b[i]) / 2.0 for i in range(3))
    t = td.absTime.seconds
    for i, (kind, which) in enumerate(C.SIDE_VIEWS):
        cam = rig.op('cam{}'.format(i + 1))
        if cam is None:
            continue
        jit = [0.0, 0.0, 0.0]
        if shake > 0:
            rnd = random.Random(int(t * 60) * 7 + i)
            jit = [(rnd.random() - 0.5) * 0.12 * shake for _ in range(3)]
        if kind == 'pov':
            near, far, s = (a, b, 1.0) if which == 'a' else (b, a, -1.0)
            pos = (near[0] - s * dx * C.POV_BACK + s * nx * C.POV_SIDE + jit[0],
                   near[1] + C.POV_UP + jit[1],
                   near[2] - s * dz * C.POV_BACK + s * nz * C.POV_SIDE + jit[2])
            tgt = (far[0], far[1] - 0.2, far[2])
            _look(cam, pos, tgt, C.POV_FOV, jit[0] * 20)
        else:
            sgn = float(which)
            pos = (mid[0] + sgn * nx * C.SIDE_DIST + jit[0],
                   mid[1] + C.SIDE_UP + jit[1],
                   mid[2] + sgn * nz * C.SIDE_DIST + jit[2])
            tgt = (mid[0], mid[1] - 0.05, mid[2])
            _look(cam, pos, tgt, C.SIDE_FOV, jit[0] * 20)
