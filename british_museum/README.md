# British Museum Sketchfab library for TouchDesigner

The manifests list the public [British Museum collection](https://sketchfab.com/britishmuseum), including objects whose owners have not enabled downloads. The script downloads only objects the official [Sketchfab API](https://sketchfab.com/developers/download-api) marks as downloadable. It does not use the viewer to get files for the other objects.

## Download models as needed from a Devin session

Use Python 3.9 or newer; no packages are needed. Look up the object by name in `british_museum/manifest.csv` or `manifest.json`, and copy its `uid`. Bind the TouchDesigner bot's [Sketchfab API token](https://sketchfab.com/settings/password) to `SKETCHFAB_API_TOKEN` in the session environment. From the root of the `daisywyh/mewing_maxxing` checkout, run:

```sh
python3 british_museum/sketchfab_library.py download a824ae64810741c6a9d42dd44b1d3f13
```

The example downloads **Huaxtec figure**. Append more UIDs to fetch more models. The command contacts Sketchfab only for the requested models that are not already present. It reports an error if a UID is missing from the manifest or the model cannot be downloaded. GLBs are saved as `british_museum/models/<uid>/scene.glb`; when Sketchfab offers only glTF, its extracted scene and textures are kept together in that model's folder. Downloaded files are ignored by Git.

To refresh the public catalogue (no token needed):

```sh
python3 british_museum/sketchfab_library.py manifest
```

If you use a Sketchfab OAuth access token instead, bind it as `SKETCHFAB_OAUTH_ACCESS_TOKEN`. Don't put either token in the manifests, script, or shared files. To use a different manifest and output directory, pass `--directory PATH` before the subcommand.

Keep model-page attribution and comply with each model's license; many prohibit commercial use and/or require ShareAlike. A blank license is not a grant of permission; verify the terms before reuse.

## Import into TouchDesigner

1. Create a [glTF In COMP](https://docs.derivative.ca/GlTF_In_COMP).
2. Set its **glTF File** parameter to `models/<uid>/scene.glb`, or to the extracted `.gltf` scene for that UID. The download command prints the relative or absolute path from the selected working directory. Keep the `.bin` files and textures in place beside a glTF scene.
3. Select a scene if needed and pulse **Import**. Add one COMP per model you want to bring into the project.

TouchDesigner imports glTF 2.0 and GLB directly. The script prefers a single-file GLB and otherwise extracts the glTF ZIP without changing its layout; no Blender conversion to FBX or OBJ is necessary.

### Set up loaders for downloaded models

Open the **Textport** in TouchDesigner and run the two lines below, replacing the paths and target network as needed:

```python
exec(open(r"/path/to/library/touchdesigner_loader.py", encoding="utf-8").read())
library = create_museum_loaders(r"/path/to/library/models", op("/project1"))
```

Open the new `british_museum` Base COMP. Only downloaded models get a glTF In COMP named `model_<uid>`, with the museum title in its comment when the manifest is available. Pulse **Import** on the model you want to load. Run the helper again after downloading more files to add new loaders without changing existing ones.

To save this loader network as a `.tox`, right-click the Base COMP and choose **Save Component…** in TouchDesigner. The GLB and glTF files remain on disk; if you move the library or the `.tox` to another computer, set up the loaders again using the new location.

## Catalogue snapshot

| Availability / license | Models |
| --- | ---: |
| Downloadable — CC Attribution-NonCommercial-ShareAlike | 129 |
| Downloadable — CC Attribution | 4 |
| Downloadable — CC Attribution-NonCommercial | 3 |
| Downloadable — no license shown in the catalogue | 1 |
| Not downloadable — no license shown in the catalogue | 59 |
| **Total** | **196** |

The catalogue advertises **3,510,828,256 bytes (3.51 GB)** of GLB downloads for the 137 downloadable models. Actual transfer size may differ if an asset is delivered as glTF instead.
