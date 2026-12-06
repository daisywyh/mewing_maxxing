"""Run this script in TouchDesigner's Textport, then call create_museum_loaders."""

import json
from pathlib import Path


def find_model_scene(folder):
    for name in ("scene.glb", "scene.gltf"):
        scene = folder / name
        if scene.is_file():
            return scene
    scenes = sorted(path for path in folder.rglob("*.gltf") if path.is_file())
    return scenes[0] if len(scenes) == 1 else None


def create_museum_loaders(models_dir, network):
    """Create one glTF In COMP per downloaded scene, without importing geometry."""
    root = Path(models_dir).expanduser().resolve()
    if root.exists() and not root.is_dir():
        raise NotADirectoryError(root)
    scenes = {}
    for folder in sorted(root.iterdir()) if root.is_dir() else ():
        if folder.is_dir() and not folder.name.startswith("."):
            scene = find_model_scene(folder)
            if scene is not None:
                scenes[folder.name] = scene
    if not scenes:
        raise ValueError(f"No model scenes found in {root}. "
                         "Download a model first with sketchfab_library.py download UID.")

    manifest = root.parent / "manifest.json"
    titles = {}
    if manifest.is_file():
        with manifest.open(encoding="utf-8") as handle:
            titles = {row["uid"]: row["name"] for row in json.load(handle)}

    container = network.op("british_museum")
    if container is None:
        container = network.create("baseCOMP", "british_museum")
    elif container.opType != "baseCOMP":
        raise ValueError("An operator named british_museum already exists and is not a Base COMP")

    created = 0
    for index, (uid, scene) in enumerate(scenes.items()):
        name = f"model_{uid}"
        if container.op(name) is not None:
            continue
        node = container.create("gltfinCOMP", name)
        node.par.autoimport = False
        node.par.file = scene.as_posix()
        node.comment = titles.get(uid, uid)
        node.nodeX = (index % 5) * 240
        node.nodeY = -(index // 5) * 120
        created += 1
    print(f"{container.path}: {created} new loaders, {len(scenes) - created} existing. "
          "Pulse Import on the models you want to load.")
    return container
