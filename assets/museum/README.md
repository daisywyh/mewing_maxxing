# Museum meshes

`index.csv` lists the twelve museum pieces. `obj` and `tex` are filenames
relative to this directory; `r,g,b` are the decoded JPEG's mean sRGB
channels, each in the range 0–255. The final UTF-8 `name` column contains the
museum object's display name, based on the source GLB filename. The `id`
column stays a stable identifier for consumers. `short` is the name the HUD shows over the
health bar (short enough to stay large) and `subtitle` the rest of the name. Each mesh is centred on its
bounds, one unit tall, Y up and front towards +Z. Use the paired 512 × 512 JPEG as
the colour map; OBJ texture coordinates have `v=0` at its bottom edge.

The mewing head is separate at `assets/face/mewing.obj` and is not in this index.

To regenerate from the original GLBs (kept outside the repository) and
render the contact sheet from the generated files, run from the repo root:

```sh
python -m pip install 'numpy==2.2.6' 'Pillow==12.3.0' 'trimesh==5.2.2' 'pymeshlab==2025.7.post1' 'moderngl==5.13.0'
python tools/convert_museum.py /path/to/glbs
python tools/museum_contact_sheet.py
```

The renderer uses EGL and writes [the contact sheet](../../docs/museum_contact_sheet.png)
with display names from the index.
Larger scans are reduced to about 20,000 triangles without dropping their UV
seams. Hoa Hakananai'a is already below the target and is not upsampled.
