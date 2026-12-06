# British Museum Sketchfab library for TouchDesigner

The manifests list the public [British Museum collection](https://sketchfab.com/britishmuseum), including objects whose owners have not enabled downloads. The script downloads only objects the official [Sketchfab API](https://sketchfab.com/developers/download-api) marks as downloadable. It does not use the viewer to get files for the other objects.

## Fetch the private release from a Devin session

The GLBs are stored as assets of the private [`british-museum-models-v1` release](https://github.com/daisywyh/mewing_maxxing/releases/tag/british-museum-models-v1), not committed to Git. From a checkout of `daisywyh/mewing_maxxing` containing this directory, run in the TouchDesigner bot's Devin session:

```sh
python3 british_museum/fetch_models.py
```

The session needs an authenticated GitHub CLI or a `GITHUB_TOKEN` scoped to `mewing_maxxing` with **Contents: read**. The fetcher uses the manifest attached to the release even if the working-tree manifest has been rebuilt. It prefers `gh release download` and falls back to the GitHub API when `GITHUB_TOKEN` is set. It skips complete files, restores the `british_museum/models/<uid>/scene.glb` layout, and does not need Sketchfab credentials. Use that session's `british_museum/models` path in the Textport helper below.

### Rebuild from Sketchfab

Use Python 3.9 or newer; no Python packages are needed. From `british_museum/`:

```sh
python3 sketchfab_library.py manifest
# Set SKETCHFAB_API_TOKEN in your environment using your own Sketchfab API token.
python3 sketchfab_library.py download
```

Use the token from your [Sketchfab account settings](https://sketchfab.com/settings/password), or set `SKETCHFAB_OAUTH_ACCESS_TOKEN` if you have a Sketchfab OAuth access token. Don't put either token in the manifests, script, or shared files.

- `manifest.json` and `manifest.csv` contain names, UIDs, model page URLs, license labels, geometry counts, download availability, and advertised archive sizes.
- Assets are written under `models/<uid>/`. Rerun the download command to skip existing models and retry any failures. Downloads interrupted mid-file restart that model, not the collection. `download --limit 1` fetches just one new asset for a quick test.
- To set another working directory, pass `--directory PATH` before `manifest` or `download`.
- Keep model-page attribution and comply with each model's license; many of these prohibit commercial use and/or require ShareAlike. A blank license is not a grant of permission; verify the terms before reuse.

### Release preparation (maintainer)

Keep the repository and release private. Verify that you have permission to host and share each asset with the intended account before uploading, especially the model without a listed license. From a full local copy, prepare the unique release asset names without copying the GLBs or contacting GitHub:

```sh
python3 fetch_models.py --prepare-upload
```

After authorizing and pushing the code, run from `british_museum/` to tag that commit and publish the assets alongside the pinned manifest:

```sh
gh release create british-museum-models-v1 models/.upload-british-museum-models-v1/*.glb manifest.json \
  --repo daisywyh/mewing_maxxing --target "$(git rev-parse HEAD)" \
  --title "British Museum Sketchfab models v1" \
  --notes "137 GLBs. See manifest.json for object pages and license information."
```

## Import into TouchDesigner

1. Create a [glTF In COMP](https://docs.derivative.ca/GlTF_In_COMP).
2. Set its **glTF File** parameter to `models/<uid>/scene.glb`, or to the extracted `.gltf` scene for that UID. The download command prints the relative or absolute path from the selected working directory. Keep the `.bin` files and textures in place beside a glTF scene.
3. Select a scene if needed and pulse **Import**. Add one COMP per model you want to bring into the project.

TouchDesigner imports glTF 2.0 and GLB directly. The script prefers a single-file GLB and otherwise extracts the glTF ZIP without changing its layout; no Blender conversion to FBX or OBJ is necessary.

### Set up loaders for the whole library

Open the **Textport** in TouchDesigner and run the two lines below, replacing the paths and target network as needed:

```python
exec(open(r"/path/to/library/touchdesigner_loader.py", encoding="utf-8").read())
library = create_museum_loaders(r"/path/to/library/models", op("/project1"))
```

Open the new `british_museum` Base COMP. Each downloaded model has a glTF In COMP named `model_<uid>`, with the museum title in its comment when the manifest is available. Nothing imports until you pulse **Import** on a model; this avoids loading the whole collection into memory. Run the helper again after downloading more files to add new loaders without changing existing ones.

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
