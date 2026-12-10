# Mog Off

Generative TouchDesigner piece for the 4-sided LED cube (four 1280x1280
faces): two catalogue objects with mewing faces fight in a 90s PS1-style
boxing ring, seen from four cameras, one per cube face.

## Run

`MogOff.toe` and `MogOff.tox` are standalone: all code, shaders and images
are embedded, so either file runs on its own with no other repo files
(TouchDesigner 2023.12370 or newer). They follow the content template
(`template/template.toe`): the piece lives in `template/custom_content`
and the template outputs are unchanged.

1. Open `MogOff.toe`, or load `MogOff.tox` into any project.
2. On start, `custom_content/boot` builds `custom_content/mogoff` from the
   embedded files (`custom_content/embed`).
3. `template/out_1` is the strip of the four faces left to right
   (5120x1280; the template's `default_resolution`). The single faces are
   `custom_content/mogoff/output/side1` .. `side4` (1280x1280).

## Develop

Open `MogOffDev.toe` from the repo checkout (set `MOGOFF_DEV=1` for the
dev server). It loads `template/template.tox` and builds into it from
`src/`. Edit the Python in `src/mogoff` and the GLSL in `src/shaders`, then
pulse **Rebuild From Source** on `custom_content/mogoff` (or reopen). The
network is generated, so changes made by hand inside it are lost on
rebuild. To refresh the standalone files:

    tools/td.sh tools/export.py && python3 tools/make_toe.py

Controls are on the **Mog Off** page of `custom_content/mogoff`: render pixel
res (PS1 chunkiness), vertex snap, colour levels, dither, side labels,
record sides to `renders/`, seed.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the layout and the
interfaces each part plugs into.

## Film mode

The same piece as a 16:9 film: the statues are the dancers. With **Film
Mode** on, the director plays one finite, repeatable tournament (six statues,
five rounds, about 2 min 50 s) and every fight is a duet in four 8-beat
phrases: **mirror** (the same gesture at once, reflected), **canon** (one
leads, the other repeats two beats later), **unison** (both turn out and move
as a chorus) and **clash** (the lunges and hits). The gestures are generated:
canthal tilt, jaw thrust, rise, bow, profile, sway. One broadcast camera
(`rig/cam_film`) cuts with the phrases; the frame is
`custom_content/mogoff/film/out` (1920x1080).

To watch it live, turn on **Film Mode** and **Open Film Window** on the Mog
Off page (the template's `out_1` keeps showing the cube strip).

1. Pulse **Render Film** on the Mog Off page. It switches realtime off,
   restarts the tournament and records `renders/mogoff_film.mov` at 25 fps
   until the ring is empty.
2. `tools/film_export.sh` encodes it to H.264, 1920x1080, 25 fps progressive,
   25 Mbps with AAC 48 kHz (silent unless you pass a soundtrack as the third
   argument).

`python3 tools/film_sim.py` prints the cut list and length without
TouchDesigner. Phrase timing, gestures and shots are in
`src/mogoff/director.py` (`GESTURES`, `FILM_PHRASES`) and `src/mogoff/film.py`
(`shot`).

## Credits and licences

The museum models are by The British Museum on Sketchfab, licensed CC BY-NC-SA 4.0 (non-commercial, ShareAlike). The converted assets and the standalone `MogOff.toe` / `MogOff.tox` that embed them carry the same licence. The ring font is Russo One (SIL OFL 1.1). Per-model attribution and the full list are in [CREDITS.md](CREDITS.md).
