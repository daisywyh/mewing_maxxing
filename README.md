# Mog Off

Generative TouchDesigner piece for the 4-sided LED cube (four 1280x1280
faces): two catalogue objects with mewing faces fight in a 90s PS1-style
boxing ring, seen from four cameras, one per cube face.

## Run

1. Open `MogOff.toe` (TouchDesigner 2023.12370 or newer).
2. On start, `/project1/bootstrap` rebuilds `/project1/mogoff` from `src/`.
3. The four faces are `/project1/mogoff/output/side1` .. `side4` (1280x1280).
   `output/strip` packs them left to right (5120x1280, needs a commercial
   or Pro licence); open `output/window` to show it full screen.

Edit the Python in `src/mogoff` and the GLSL in `src/shaders`, then pulse
**Rebuild From Source** on `/project1/mogoff` (or reopen the project). The
network is generated, so changes made by hand inside `/project1/mogoff` are
lost on rebuild.

Controls are on the **Mog Off** page of `/project1/mogoff`: render pixel
res (PS1 chunkiness), vertex snap, colour levels, dither, side labels,
record sides to `renders/`, seed.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the layout and the
interfaces each part plugs into.
