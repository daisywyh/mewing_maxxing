from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import fetch_models


UID = "a" * 32
OTHER = "b" * 32
GLB = struct.pack("<4sII", b"glTF", 2, 12)


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "manifest.json").write_text(json.dumps([
            {"uid": UID, "isDownloadable": True},
            {"uid": OTHER, "isDownloadable": False},
        ]), encoding="utf-8")
        self.target = self.root / "models" / UID / "scene.glb"

    def test_cli_download_is_restored_to_model_directory_and_skipped_on_retry(self):
        def download(command, check):
            self.assertEqual(command[:4], ["gh", "release", "download", "british-museum-models-v1"])
            self.assertEqual(command[command.index("--pattern") + 1:], [f"{UID}.glb"])
            staging = Path(command[command.index("--dir") + 1])
            (staging / f"{UID}.glb").write_bytes(GLB)

        with patch.object(fetch_models.shutil, "which", return_value="gh"):
            with patch.object(fetch_models.subprocess, "run", side_effect=download) as cli:
                with redirect_stdout(io.StringIO()):
                    fetch_models.fetch(self.root)
                    fetch_models.fetch(self.root)
                cli.assert_called_once()
        self.assertEqual(self.target.read_bytes(), GLB)

    def test_api_fallback_paginates_and_uses_binary_asset_endpoint(self):
        names = [{"name": f"ignored-{i}", "id": i} for i in range(100)]
        replies = [
            json.dumps({"id": 5}).encode(),
            json.dumps(names).encode(),
            json.dumps([{"name": f"{UID}.glb", "id": 137, "size": len(GLB)}]).encode(),
            GLB,
        ]
        with patch.dict(os.environ, {"GITHUB_TOKEN": "example"}):
            with patch.object(fetch_models.shutil, "which", return_value=None):
                with patch.object(fetch_models, "open_with_retry",
                                  side_effect=[io.BytesIO(data) for data in replies]) as network:
                    with redirect_stdout(io.StringIO()):
                        fetch_models.fetch(self.root)
        requests = [call.args[0] for call in network.call_args_list]
        self.assertEqual([req.full_url.removeprefix(fetch_models.API) for req in requests], [
            "/releases/tags/british-museum-models-v1",
            "/releases/5/assets?per_page=100&page=1",
            "/releases/5/assets?per_page=100&page=2",
            "/releases/assets/137",
        ])
        self.assertEqual(requests[-1].get_header("Accept"), "application/octet-stream")
        self.assertEqual(requests[-1].unredirected_hdrs["Authorization"], "Bearer example")
        self.assertEqual(self.target.read_bytes(), GLB)

    def test_upload_preparation_preserves_original_file_and_uses_uid_as_name(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_bytes(GLB)
        with redirect_stdout(io.StringIO()):
            fetch_models.prepare_upload(self.root)
            fetch_models.prepare_upload(self.root)
        upload = self.root / "models" / ".upload-british-museum-models-v1" / f"{UID}.glb"
        self.assertTrue(upload.samefile(self.target))
        self.assertEqual(upload.read_bytes(), GLB)
