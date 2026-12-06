from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from touchdesigner_loader import create_museum_loaders


class MockOperator:
    def __init__(self, path, op_type):
        self.path = path
        self.opType = op_type
        self.par = SimpleNamespace(autoimport=True, file=None)
        self.children = {}

    def op(self, name):
        return self.children.get(name)

    def create(self, op_type, name):
        self.children[name] = MockOperator(f"{self.path}/{name}", op_type)
        return self.children[name]


class TouchDesignerLoaderTest(unittest.TestCase):
    def test_builds_lazy_loaders_preserves_existing_and_skips_staging(self):
        network = MockOperator("/project1", "baseCOMP")
        with TemporaryDirectory() as directory, redirect_stdout(io.StringIO()) as out:
            library = Path(directory)
            models = library / "models"
            (library / "manifest.json").write_text(
                json.dumps([{"uid": "a", "name": "Gallery object"}]), encoding="utf-8")
            for scene in (
                "a/scene.glb", "a/scene.gltf", "b/assets/object.gltf",
                ".download-staging/scene.glb", "not_a_scene/model.zip",
            ):
                path = models / scene
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            container = create_museum_loaders(models, network)
            self.assertEqual(container.path, "/project1/british_museum")
            self.assertEqual(set(container.children), {"model_a", "model_b"})
            first = container.op("model_a")
            second = container.op("model_b")
            self.assertEqual(first.opType, "gltfinCOMP")
            self.assertFalse(first.par.autoimport)
            self.assertEqual(first.par.file, (models / "a/scene.glb").resolve().as_posix())
            self.assertEqual(first.comment, "Gallery object")
            self.assertFalse(second.par.autoimport)
            self.assertEqual(second.par.file, (models / "b/assets/object.gltf").resolve().as_posix())
            first.comment = "User title"
            self.assertIs(create_museum_loaders(models, network), container)
            self.assertEqual(first.comment, "User title")
        self.assertIn("2 new loaders, 0 existing", out.getvalue())
        self.assertIn("0 new loaders, 2 existing", out.getvalue())

    def test_empty_library_does_not_create_an_operator(self):
        network = MockOperator("/project1", "baseCOMP")
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "No model scenes"):
                create_museum_loaders(directory, network)
        self.assertEqual(network.children, {})

    def test_missing_models_directory_explains_how_to_download(self):
        network = MockOperator("/project1", "baseCOMP")
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "sketchfab_library.py download UID"):
                create_museum_loaders(Path(directory) / "models", network)
        self.assertEqual(network.children, {})
