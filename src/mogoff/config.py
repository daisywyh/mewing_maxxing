"""Shared constants for every part of the piece. Units are metres-ish, +Y up."""

# LED cube: four 1280x1280 sides.
SIDES = 4
SIDE_RES = 1280
# The 3D scene is rendered at this resolution and upscaled with nearest
# filtering for the PS1 look (root parameter Pixelres overrides it live).
RENDER_RES = 320
# PS1 wobble: per-vertex jitter (render pixels) re-rolled this many times a second.
WOBBLE_PX = 0.7
WOBBLE_RATE = 8.0

# Ring geometry
CANVAS_Y = 1.0            # top of the canvas (ring floor)
RING_HALF = 3.0           # ropes / posts sit at +-RING_HALF on X and Z
APRON_HALF = RING_HALF    # platform edge, flush with the glass
POST_TOP = CANVAS_Y + 1.7
ROPE_HEIGHTS = (0.45, 0.9, 1.35)   # above the canvas, bottom to top
ROPE_RADIUS = 0.035
# Square corner posts sit flush in the cube corners: their two outer faces lie
# on the glass of the two adjoining LED faces, half the post on each screen.
POST_HALF = 0.15

# Fighters (floating heads)
# Fighters stand on the canvas. FIGHTER_HEIGHT is fighters.SIZE; HEAD_Y is the
# fighter COMP ty (its unit model scales about a pivot at y = -0.48).
FIGHTER_HEIGHT = 2.625
FIGHTER_BASE = CANVAS_Y + 0.05
HEAD_Y = FIGHTER_BASE + 0.48 + 0.02 * FIGHTER_HEIGHT
HEAD_RADIUS = 0.45
ORBIT_RADIUS = 1.15       # default distance of each head from ring centre

# Arena
BLEACHER_START = 7.0      # distance from centre to the first bleacher row
BLEACHER_ROWS = 5
BLEACHER_STEP_DEPTH = 0.9
BLEACHER_STEP_RISE = 0.5
LIGHTS_DIST = 16.0         # far-wall floodlight banks, from the ring centre
LIGHTS_Y = 5.6
# Entrance LED wall: the audience only, seen from the ring edge looking out at
# the side-1 stand (the one behind the fighters on side 1). Rendered at
# WALL_PIX and upscaled 9x with nearest neighbour to the wall's pixels.
WALL_W, WALL_H = 8640, 2448
WALL_PIX_W, WALL_PIX_H = 960, 272
# Framed so the bottom edge cuts the first step and the top row's statues
# (even mid-wave) end below the banner.
WALL_CAM_Y = 2.9
WALL_CAM_RX = 3.0          # slight upward tilt: the stand climbs to just under the banner
WALL_CAM_Z = -1.8          # 6 m in front of the nearest row, which is cropped by the bottom edge
WALL_HFOV = 88.0
WALL_Y = -300.0            # the wall's own endless stand sits far below the arena
WALL_ROWS = 5
WALL_STAND_START = 7.0     # front edge of the nearest tier
WALL_STEP_DEPTH = 1.6      # deep, tall tiers so each row reads as its own band
WALL_STEP_RISE = 0.75
WALL_RAIL_H = 0.55         # railing height above each tier's front edge
WALL_RAIL_POST_SPACING = 2.2
WALL_ROW_FADE = 0.15       # each tier back is this much darker (stand and statues)
COL_WALL_RISER = (0.02, 0.015, 0.035)
WALL_STAND_LENGTH = 44.0   # runs well past both edges of the wall's view
WALL_BANNER_H = 0.2        # scrolling MOG OFF / names banner, fraction of height
WALL_BANNER_SPEED = 0.1    # banner tiles per second
WALL_BANNER_PIX = 3        # wall pixels per banner pixel
COL_FLOOD = (1.0, 0.70, 0.36)   # warm floodlight lamps
BLEACHER_LENGTH = 16.0
SEAT_SPACING = 1.1
SKY_RADIUS = 80.0

# Ringside "pit": museum-item spectators packed in a sunken trench right outside
# the ring apron, below the canvas, so every cube face sees a crowd watching
# from under the ring. They fill the dark band beneath the ring that used to
# read as a black bar. Front (lower) rows sit deepest; back rows step up a
# little and peek over them.
PIT_START = APRON_HALF + 0.45     # distance from centre to the first pit row
PIT_ROWS = 3
PIT_STEP_DEPTH = 0.75             # metres between pit rows, outward
PIT_TOP = -1.15                   # seat top of the first (deepest) pit row
PIT_STEP_RISE = 0.33             # each row back sits this much higher
PIT_LENGTH = 9.5                  # pit span per side (overlaps at the corners)
PIT_SPACING = 0.75                # metres between spectators along a row

# Cube side -> camera. Each LED face is a window onto one side of the ring:
# a fixed, level camera looks straight in along the face normal, and the
# window is the 2*RING_HALF square on the rope plane, so the corner posts sit
# on the screen edges and the near ropes lie on the glass. Face k looks in
# from yaw 90*(k-1): side 1 from +Z, 2 from +X, 3 from -Z, 4 from -X, so the
# right edge of face k meets the left edge of face k+1 at a shared post.
# Side-on fighting-game view: level (pitch 0) at the fighters' mid height, long
# lens pulled back to flatten perspective.
CAM_Y = FIGHTER_BASE + FIGHTER_HEIGHT / 2.0
CUBE_FOV = 27.0                # vertical = horizontal FOV, degrees
CUBE_DEPTH = 0.06              # keep geometry this far in front of the glass (ropes)

# Palette (linear-ish 0..1)
COL_CANVAS = (0.13, 0.30, 0.85)
COL_APRON = (0.80, 0.06, 0.10)
APRON_SKIRT_DROP = 1.4           # how far the black curtain skirt hangs below the apron
COL_POST = (0.40, 0.42, 0.48)   # steel
COL_ROPES = ((0.10, 0.25, 0.95), (0.95, 0.95, 0.95), (0.92, 0.08, 0.12))
COL_PAD_RED = (0.90, 0.08, 0.10)
COL_PAD_BLUE = (0.10, 0.22, 0.95)
COL_PAD_WHITE = (0.92, 0.92, 0.92)
COL_FLOOR = (0.10, 0.06, 0.14)
COL_BLEACHER = (0.22, 0.18, 0.30)
COL_TRUSS = (0.62, 0.64, 0.72)
COL_CAN = (0.10, 0.10, 0.13)
COL_ROOF_RED = (0.62, 0.05, 0.10)
COL_ROOF_NAVY = (0.07, 0.09, 0.36)
COL_LAMP = (1.0, 0.92, 0.70)
