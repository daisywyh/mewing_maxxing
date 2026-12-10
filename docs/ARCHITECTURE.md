# Architecture

## Files

```
MogOff.toe / .tox       standalone deliverable: the template COMP with src/
                        and assets/ embedded in custom_content/embed (VFS)
MogOffDev.toe           dev project: /project1/bootstrap (Execute DAT) only
template/               content template (template.toe as supplied, .tox)
src/bootstrap.py        dev bootstrap: loads template.tox, runs boot
src/boot.py             custom_content/boot: imports mogoff from src/ or the
                        VFS, builds custom_content/mogoff, wires out1/out2
src/mogoff/
  build.py              builds custom_content/mogoff in order (below)
  config.py             shared constants: ring size, head height, cameras, palette
  util.py               create/setp/geo/wire helpers, Expr for bound pars
  lib.py                shader DATs + make_ps1_mat() material factory
  scene.py              ring, arena, bleachers, truss, sky, lights, seats table
  rig.py                four fixed cube-face cameras (one level side view per LED face)
  output.py             render -> PS1 post -> HUD over -> side1..4, strip, window
  director.py           PLUG-IN: fight loop, random winner, rounds, fight state
  fighters.py           PLUG-IN: the two fighters (placeholder: spheres)
  crowd.py              PLUG-IN: catalogue audience (placeholder: boxes on seats)
  hud.py                PLUG-IN: HUD overlays (placeholder: side labels)
  placeholders.py       the placeholder implementations
src/shaders/
  ps1_mat.vert/.frag    PS1 material (vertex snap, affine UVs, flat light, fog, sky)
  ps1_post.frag         nearest upscale + Bayer dither + 15-bit colour
  strip.frag            four sides -> one strip
tools/devserver.py      dev only: run Python in a live TD over HTTP (port 9980)
tools/td.sh             dev only: send a file/stdin to the dev server
tools/export.py         dev only: writes MogOff.tox (embeds src/ + assets/)
tools/make_toe.py       writes MogOff.toe from template.toe + MogOff.tox
```

## Network

```
custom_content/mogoff   custom pars: Rebuild, Pixelres, Snap, Colorlevels,
                        Dither, Guides, Record, Seed
                        Film, Filmroster, Filmrecord, Renderfilm
  lib/                  shader DATs, white TOP
  scene/                ring_*, arena_* geos, key_light, ambient_light,
                        mats/, textures/, seats (table)
  director/             fighters (CHOP) + its own logic
  rig/                  cam1..cam4 + rig_update
  fighters/             geometry for the two fighters
  crowd/                geometry for the audience
  hud/                  out1..out4 (TOPs, 1280x1280, transparent)
  output/               render1..4, post1..4, over1..4, side1..4,
                        rec1..4, strip, window
  film/                 render, post, frame, out (1920x1080), rec;
                        moves rig/cam_film (film mode, see below)
  build_log             warnings/errors from the last build
```

Build order: lib, scene, director, rig, fighters, crowd, hud, output. A
plug-in that raises during build is logged in `build_log` and replaced by
its placeholder, so one broken part never stops the cube.

## Plug-in contract

Each plug-in module exposes `build(comp, ctx)`; `comp` is an empty Base
COMP (`<root>/<name>`, root = `.../custom_content/mogoff`), `ctx` is a dict:

| key | value |
| --- | --- |
| `root` | path of `custom_content/mogoff` |
| `config` | the `mogoff.config` module |
| `lib` | path of `lib` (shader DATs) |
| `fighters_chop` | `root + '/director/fighters'` |
| `seats` | `root + '/scene/seats'` |
| `side_res` | `1280` |
| `make_mat` | `lib.make_ps1_mat` |

Runtime logic goes in DATs inside `comp` (Execute DAT `onFrameStart`
calling a function in your module, like `rig.py` and `placeholders.py`).

### director (fight loop)

Must create a CHOP named `fighters` inside `director/` with channels
`a_tx a_ty a_tz a_ry b_tx b_ty b_tz b_ry shake` (plus the optional gesture
channels `a_gry a_grx a_grz b_gry b_grx b_grz`: turn, nod and tilt in degrees
on top of facing the opponent, 0 outside film mode): world positions and yaw
of fighter A and B heads, and hit shake 0..1. The placeholder fighters read only this CHOP
(the cameras are fixed). Defaults: heads at
`y = config.HEAD_Y` (2.35), `ORBIT_RADIUS` (1.15) from the ring centre,
canvas top at `CANVAS_Y` (1.0), ropes at +-`RING_HALF` (3.0). Keep heads
inside +-2.4. Use `comp.parent().par.Seed` for randomness. Load files through `util.asset()` / `util.read_text()` so they work from the VFS. Expose
round state for the HUD as further channels or a table in `director/`.

#### Fight state (implemented in `director.py`)

Endless rounds: `title` (3 s, heads square up, challenger drops in) ->
`fight` (60 s of circling, lunges, hits; the fight line stays near 45 degrees, `FIGHT_AXIS` +- `FIGHT_SWAY`, so every face sees both heads) -> `ko` (4 s, random winner, loser
knocked down) -> `countdown` (5 s) -> next round. The winner keeps its
corner (A or B) and meets a random item from the crowd; the loser is out for
good. When the crowd is empty the champion implodes alone (`implode`, 6 s)
and the roster resets. Timings, roster size, Skip and Restart are on the
**Fight** page of `director/`. `Seed` 0 gives a different show each run.

`director/state` (CHOP, one sample):

| channel | meaning |
| --- | --- |
| `phase_id` | 0 title, 1 fight, 2 ko, 3 countdown, 4 implode |
| `phase_time` / `phase_left` | seconds into / left in the current phase |
| `round` | round number, from 1 |
| `round_time` / `round_left` | fight clock (0..60 / 60..0), holds after the fight |
| `countdown` | whole seconds left in the countdown (5..1), else 0 |
| `winner` | -1 undecided, 0 corner A won, 1 corner B won |
| `a_item` / `b_item` | roster id of the item in each corner |
| `a_wins` / `b_wins` | consecutive wins (make the champion more grotesque) |
| `a_psl` / `b_psl` | PSL score 0..8, shown as a number by each bar |
| `a_hp` / `b_hp` | health bar 0..1: full at the bell, each hit takes 8-12%, the loser drains to 0 at the KO; the fuller bar wins |
| `a_mog` / `b_mog` | morph amount 0..1, item -> mewing face |
| `a_vis` / `b_vis` | presence 0..1: challenger fades in, loser fades out |
| `a_hit` / `b_hit` | 0..1 pulse when that corner lands a hit |
| `remaining` | items not yet eliminated |

`director/state_table` (DAT, `name value` rows) has the same values as
text plus `phase` (name), `a_name`, `b_name` (the items' display names),
`a_tier`, `b_tier` (PSL tier label), `winner_name`, and `a_short`,
`b_short`, `winner_short`, `a_subtitle`, `b_subtitle` (csv `short` /
`subtitle`: the HUD's large fighter name and the rest of the name below it). `director/roster`
(DAT) has one row per item, in the order of `assets/museum/index.csv`
(or `assets/catalogue/index.csv` when there is no museum index): `id name
file status wins`; `id` is the row index, `name` is the csv's `name`
(e.g. `Nefertiti Bust`; falls back to its `id`), `file` its `file` or `obj`, `status` is
`crowd`, `fighting` or `out` (the crowd hides `out` items). `a_item` /
`b_item` index this table.

#### Film mode (root parameter `Film`)

One finite tournament for the 16:9 film; the statues are the dancers. The
roster is `Filmroster` items (6), `Seed` 0 is replaced by 1 so every render is
the same, and after `implode` the director enters `end` (`phase_id` 5, 4 s of
empty ring) and stops instead of resetting. The fight is a score of four
8-beat phrases (`BEAT` 0.6 s) instead of free circling:

| phrase | what the two statues do |
| --- | --- |
| `mirror` | the same gesture at the same time, reflected in the plane between them |
| `canon` | the follower repeats the leader's gestures `CANON_DELAY` (2) beats later |
| `unison` | both turn out to the same side and move as one chorus line |
| `clash` | the live fight's lunges and hits, one every other beat |

Round 1 plays them in that order; later rounds shuffle the first three. Each
of the first three ends on one accent hit by its leader, and the round's last
hit plays in slow motion. Gestures (`GESTURES`) are generated offsets: rise,
side step, forward, turn, nod, tilt. `director.film_info()` gives the phase,
phrase, beat, leader and fight-line angle to `film.py`, whose `shot()` picks
the camera: `crane` (opening), `entrance`, `mirror` (side-on, still), `canon`
(tracking from behind the follower), `unison` (front-on push in), `clash`
(low ringside), `winner`, `crowd`, `implode`, `end`. `state_table` has the
current `phrase`. `film/frame` lays HUD face 1 over the shot at full height,
opens the film on the four cube faces as a strip, and fades out at the end.

### fighters (3D faces and morphs)

Put two Geometry COMPs in `fighters/` (any names). Bind their transforms
to `director/fighters` (`a_*` and `b_*`); a head of radius ~0.45 matches
the camera framing. Use `ctx['make_mat'](comp, name, color, tex=top,
affine=True)` for the PS1 look, or any MAT. Everything under
`fighters/*` is rendered by all four cameras.

Implemented in `fighters.py`: each museum piece (`assets/museum/<id>.obj`
+ texture) starts solid, dissolves into a cloud of grid-snapped voxels (from GRID x GRID dots)
coloured from its surface, which reforms as the user's mewing head model
(`tools/mewing_model.py` -> `assets/face/mewing.obj`; start points and
pairing by shading from `tools/swirl_maps.py` -> `assets/museum/swirl/`,
`assets/face/target*.png`). The dots then become that head as a solid mesh in
skin tinted by the item's colour, blended towards `mewing_mog.obj` with
grotesque. Optional
channels in `director/fighters`: `a_item a_morph a_grot a_implode` (and b_).
Without them it follows `director/state` (a_item, a_mog, a_wins, a_vis,
implode phase).

### crowd (catalogue cutouts)

Put Geometry COMPs in `crowd/`. `scene/seats` has one row per seat
(`tx ty tz ry side row`); `ty` is the seat top, `ry` turns +Z to face the
ring. Instance from that table (Geometry COMP instancing with a DAT/CHOP
source) for cutouts on quads. Everything under `crowd/*` is rendered.

### hud (HUD and fight loop graphics)

Provide `hud/out1` .. `hud/out4`: 1280x1280 TOPs with alpha, one per
cube face, laid over that face after the PS1 post (not dithered). The
`Guides` parameter toggles the placeholder side labels.

## Cube faces

| face | camera | looks in from |
| --- | --- | --- |
| side1 | cam1 | +Z |
| side2 | cam2 | +X |
| side3 | cam3 | -Z |
| side4 | cam4 | -X |

The cameras never move. Each face is a window onto one side of the ring:
a level camera looks straight in along the face normal, framed so the
6x6 m square on the rope plane fills the face. The corner posts sit on the
screen edges, the near ropes lie on the glass and the near plane cuts away
everything between the viewer and the glass. The right edge of face k
meets the left edge of face k+1 at a shared corner post, so the cube shows
one ring inside it. Framing constants are `CUBE_*` in `config.py`.
