"""Four fixed cube cameras, one per LED face (see config CUBE_*).

Each camera sits level outside one side of the ring and looks straight in,
framed so its view at the rope plane is exactly the face square. Its near
plane is that plane, so the arena between the viewer and the glass is cut
away and the ring reads as sitting inside the cube."""
import math

from . import config as C
from .util import create


def face_transform(i):
    """(tx, ty, tz, ry, fov, near) for cube face i (0-based)."""
    yaw = 90.0 * i
    half = C.RING_HALF
    d = half / math.tan(math.radians(C.CUBE_FOV / 2.0))
    r = half + d
    y = C.CAM_Y
    a = math.radians(yaw)
    fov = math.degrees(2.0 * math.atan(half / d))
    return (r * math.sin(a), y, r * math.cos(a), yaw, fov,
            max(0.05, d - C.ROPE_RADIUS - C.CUBE_DEPTH))


def build(root):
    rig = create(root, 'baseCOMP', 'rig', 200, 200, clear=True)
    for i in range(C.SIDES):
        create(rig, 'cameraCOMP', 'cam{}'.format(i + 1), i * 150, 0, clear=True,
               far=300)
    create(rig, 'cameraCOMP', 'cam_wall', 0, -150, clear=True, far=300)
    update(rig)
    return rig


def update(rig):
    for i in range(C.SIDES):
        cam = rig.op('cam{}'.format(i + 1))
        if cam is None:
            continue
        tx, ty, tz, ry, fov, near = face_transform(i)
        p = cam.par
        p.tx, p.ty, p.tz = tx, ty, tz
        p.rx, p.ry, p.rz = 0.0, ry, 0.0
        p.fov = fov
        p.near = near
    cam = rig.op('cam_wall')
    if cam is not None:
        p = cam.par
        p.tx, p.ty, p.tz = 0.0, C.WALL_Y + C.WALL_CAM_Y, C.WALL_CAM_Z
        p.rx, p.ry, p.rz = C.WALL_CAM_RX, 0.0, 0.0
        p.viewanglemethod = 'horzfov'
        p.fov = C.WALL_HFOV
        p.near = 0.1
