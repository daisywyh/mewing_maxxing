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

## Credits and licences

The museum models are by The British Museum on Sketchfab, licensed CC BY-NC-SA 4.0 (non-commercial, ShareAlike). The converted assets and the standalone `MogOff.toe` / `MogOff.tox` that embed them carry the same licence. The ring font is Russo One (SIL OFL 1.1). Per-model attribution and the full list are in [CREDITS.md](CREDITS.md).
