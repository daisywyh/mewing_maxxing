from contextlib import redirect_stderr, redirect_stdout
import csv
import io
import json
import os
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

import sketchfab_library as library


UID = "a" * 32
URL = "https://example.com/archive"


class CatalogueTest(unittest.TestCase):
    def test_paginated_catalogue_writes_both_manifests(self):
        model = {
            "uid": UID, "name": "Object, museum", "user": {"username": "britishmuseum"},
            "license": {"label": "CC Attribution", "uid": "license-id"},
            "isDownloadable": True, "faceCount": 42, "vertexCount": 24,
            "viewerUrl": "https://sketchfab.com/3d-models/" + UID,
            "archives": {"glb": {"size": 100}, "gltf": {"size": 80}},
        }
        other = dict(model, uid="b" * 32, isDownloadable=False, license=None, archives=None)
        next_url = library.CATALOGUE + "&cursor=next"
        pages = [{"results": [model], "next": next_url}, {"results": [other], "next": None}]
        with TemporaryDirectory() as directory, redirect_stdout(io.StringIO()) as out:
            with patch.object(library, "api_json", side_effect=pages) as request:
                library.write_manifest(Path(directory))
            request.assert_any_call(next_url)
            root = Path(directory)
            data = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
            with (root / "manifest.csv").open(encoding="utf-8-sig", newline="") as handle:
                csv_rows = list(csv.DictReader(handle))
        self.assertEqual([row["uid"] for row in data], [UID, other["uid"]])
        self.assertEqual(data[0]["license"], "CC Attribution")
        self.assertEqual(data[0]["glbBytes"], 100)
        self.assertIsNone(data[1]["license"])
        self.assertEqual(csv_rows[0]["name"], model["name"])
        self.assertIn("2 public models; 1 downloadable; 1 not downloadable", out.getvalue())


class DownloadTest(unittest.TestCase):
    def test_glb_preferred_and_not_requested_again(self):
        options = {"glb": {"url": URL, "size": 12}, "gltf": {"url": URL + ".zip"}}
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(library, "api_json", return_value=options) as api:
                with patch.object(library, "download_archive") as download:
                    download.side_effect = lambda url, path, size: path.write_bytes(
                        struct.pack("<4sII", b"glTF", 2, 12))
                    status, scene = library.download_model({"uid": UID}, root, "Token example")
                    self.assertEqual(status, "downloaded")
                    self.assertEqual(scene, root / UID / "scene.glb")
                    self.assertEqual(download.call_args.args[0], URL)
                    self.assertEqual(library.download_model({"uid": UID}, root, "Token example"),
                                     ("existing", scene))
                api.assert_called_once_with(f"{library.API}/v3/models/{UID}/download", "Token example")

    def test_gltf_fallback_keeps_buffers_and_textures(self):
        def zip_payload(url, target, size):
            with ZipFile(target, "w") as archive:
                archive.writestr("scene.gltf", "{}")
                archive.writestr("scene.bin", b"buffer")
                archive.writestr("textures/base.jpg", b"texture")

        with TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(library, "api_json", return_value={"gltf": {"url": URL}}):
                with patch.object(library, "download_archive", side_effect=zip_payload):
                    status, scene = library.download_model({"uid": UID}, root, "Token example")
            self.assertEqual(status, "downloaded")
            self.assertEqual(scene.read_text(), "{}")
            self.assertEqual((scene.parent / "scene.bin").read_bytes(), b"buffer")
            self.assertEqual((scene.parent / "textures/base.jpg").read_bytes(), b"texture")
            self.assertEqual(list(root.iterdir()), [root / UID])

    def test_incomplete_download_does_not_publish_model_directory(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(library, "api_json", return_value={"glb": {"url": URL}}):
                with patch.object(library, "download_archive",
                                  side_effect=lambda url, path, size: path.write_bytes(b"partial")):
                    with self.assertRaisesRegex(ValueError, "not a complete GLB"):
                        library.download_model({"uid": UID}, root, "Token example")
            self.assertEqual(list(root.iterdir()), [])

    def test_non_downloadable_models_do_not_call_download_api(self):
        with TemporaryDirectory() as directory:
            manifest = Path(directory) / "manifest.json"
            manifest.write_text(json.dumps([{"uid": UID, "name": "Museum object", "isDownloadable": False}]))
            with patch.object(library, "api_json") as api:
                with self.assertRaisesRegex(ValueError, "Museum object .* is not downloadable on Sketchfab"):
                    library.download_models(Path(directory), [UID], "Token example")
            api.assert_not_called()

    def test_only_fetches_requested_uids_in_order(self):
        second, unused = "b" * 32, "c" * 32
        rows = [{"uid": uid, "isDownloadable": True} for uid in (UID, unused, second)]
        with TemporaryDirectory() as directory, redirect_stdout(io.StringIO()) as out:
            root = Path(directory)
            (root / "manifest.json").write_text(json.dumps(rows), encoding="utf-8")
            with patch.object(library, "download_model", return_value=("existing", "scene.glb")) as download:
                self.assertFalse(library.download_models(root, [second, UID, second], "Token example"))
                self.assertEqual([call.args[0]["uid"] for call in download.call_args_list], [second, UID])
                with self.assertRaisesRegex(ValueError, "is not in manifest.json"):
                    library.download_models(root, [UID, "d" * 32], "Token example")
                self.assertEqual(download.call_count, 2)
            self.assertIn("0 downloaded; 2 existing; 0 failed", out.getvalue())

    def test_download_requires_a_token(self):
        with patch.dict(os.environ, clear=True), patch("sys.argv", ["sketchfab_library.py", "download", UID]):
            with redirect_stderr(io.StringIO()) as error, self.assertRaises(SystemExit) as exit_info:
                library.main()
        self.assertEqual(exit_info.exception.code, 2)
        self.assertIn("set SKETCHFAB_API_TOKEN", error.getvalue())

    def test_rate_limit_honors_retry_after(self):
        response = object()
        limited = HTTPError(URL, 429, "rate limited", {"Retry-After": "17"}, None)
        with patch.object(library, "urlopen", side_effect=[limited, response]):
            with patch.object(library.time, "sleep") as sleep, redirect_stderr(io.StringIO()):
                self.assertIs(library.open_with_retry(URL), response)
            sleep.assert_called_once_with(17)


if __name__ == "__main__":
    unittest.main()
