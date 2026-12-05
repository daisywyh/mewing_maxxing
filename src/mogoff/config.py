"""Shared constants for every part of the piece. Units are metres-ish, +Y up."""

ROOT_PATH = '/project1/mogoff'

# LED cube: four 1280x1280 sides.
SIDES = 4
SIDE_RES = 1280
# The 3D scene is rendered at this resolution and upscaled with nearest
# filtering for the PS1 look (root parameter Pixelres overrides it live).
RENDER_RES = 320

# Ring geometry
CANVAS_Y = 1.0            # top of the canvas (ring floor)
RING_HALF = 3.0           # ropes / posts sit at +-RING_HALF on X and Z
APRON_HALF = 3.45         # platform edge
POST_TOP = CANVAS_Y + 1.7
ROPE_HEIGHTS = (0.45, 0.9, 1.35)   # above the canvas, bottom to top
ROPE_RADIUS = 0.035

# Fighters (floating heads)
HEAD_Y = CANVAS_Y + 1.35  # default head centre height
HEAD_RADIUS = 0.45
ORBIT_RADIUS = 1.15       # default distance of each head from ring centre

# Arena
BLEACHER_START = 7.0      # distance from centre to the first bleacher row
BLEACHER_ROWS = 5
BLEACHER_STEP_DEPTH = 0.9
BLEACHER_STEP_RISE = 0.5
BLEACHER_LENGTH = 16.0
SEAT_SPACING = 1.1
SKY_RADIUS = 80.0

# Cube side -> camera. 'pov' sides look over one fighter's shoulder at the
# other (Wii Sports Boxing); 'side' sides look across the fight axis.
# Walking around the cube 1->2->3->4, each view turns by 90 degrees, so the
# four screens show one consistent scene.
SIDE_VIEWS = (
    ('pov', 'a'),    # side 1: behind fighter A, facing B
    ('side', 1),     # side 2: side view
    ('pov', 'b'),    # side 3: behind fighter B, facing A
    ('side', -1),    # side 4: opposite side view
)

POV_BACK = 1.7            # distance behind the near head
POV_SIDE = 0.9            # shift right so the near head sits lower-left
POV_UP = 0.8
POV_FOV = 55.0
SIDE_DIST = 2.95          # distance from fight midpoint (just inside the ropes)
SIDE_UP = 0.3
SIDE_FOV = 58.0

# Palette (linear-ish 0..1)
COL_CANVAS = (0.13, 0.30, 0.85)
COL_APRON = (0.80, 0.06, 0.10)
COL_POST = (0.62, 0.64, 0.70)
COL_ROPES = ((0.10, 0.25, 0.95), (0.95, 0.95, 0.95), (0.92, 0.08, 0.12))
COL_PAD_RED = (0.90, 0.08, 0.10)
COL_PAD_BLUE = (0.10, 0.22, 0.95)
COL_PAD_WHITE = (0.92, 0.92, 0.92)
COL_FLOOR = (0.10, 0.06, 0.14)
COL_BLEACHER = (0.22, 0.18, 0.30)
COL_TRUSS = (0.30, 0.30, 0.34)
COL_LAMP = (1.0, 0.92, 0.70)
