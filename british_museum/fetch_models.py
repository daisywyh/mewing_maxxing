"""Fetch the British Museum GLB library from its private GitHub release."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
from urllib.request import Request

from sketchfab_library import open_with_retry


REPO = "daisywyh/mewing_maxxing"
TAG = "british-museum-models-v1"
API = f"https://api.github.com/repos/{REPO}"


def model_uids(rows):
    uids = [row["uid"] for row in rows if row["isDownloadable"]]
    if not uids or len(set(uids)) != len(uids) or any(
        not re.fullmatch(r"[0-9a-f]{32}", uid) for uid in uids
    ):
        raise ValueError("Expected unique Sketchfab UIDs in the release manifest")
    return uids


def complete_glb(path):
    if not path.is_file():
        return False
    with path.open("rb") as handle:
        header = handle.read(12)
    return len(header) == 12 and struct.unpack("<4sII", header) == (b"glTF", 2, path.stat().st_size)


def github_request(path, token, accept="application/vnd.github+json"):
    request = Request(API + path, headers={
        "Accept": accept,
        "X-GitHub-Api-Version": "2022-11-28",
    })
    request.add_unredirected_header("Authorization", f"Bearer {token}")
    return open_with_retry(request)


def github_inventory(token):
    with github_request(f"/releases/tags/{TAG}", token) as response:
        release_id = int(json.load(response)["id"])
    assets = {}
    page = 1
    while True:
        with github_request(f"/releases/{release_id}/assets?per_page=100&page={page}", token) as response:
            items = json.load(response)
        assets.update((item["name"], item) for item in items)
        if len(items) < 100:
            break
        page += 1
    return assets


def github_asset(asset, token):
    return github_request(f"/releases/assets/{int(asset['id'])}", token, "application/octet-stream")


def github_assets(names, staging, token, assets):
    for name in names:
        if name not in assets:
            continue
        asset = assets[name]
        partial = staging / f"{name}.part"
        with github_asset(asset, token) as response:
            with partial.open("wb") as output:
                shutil.copyfileobj(response, output)
        if partial.stat().st_size != asset["size"] or not complete_glb(partial):
            raise ValueError(f"GitHub returned an incomplete GLB for {name}")
        partial.replace(staging / name)


def fetch(directory):
    token = os.environ.get("GITHUB_TOKEN")
    gh = shutil.which("gh")
    command = ["gh", "release", "download", TAG, "--repo", REPO]
    assets = None
    manifest = None
    if gh:
        result = subprocess.run(command + ["--pattern", "manifest.json", "--output", "-"],
                                stdout=subprocess.PIPE, check=False)
        if result.returncode == 0:
            manifest = json.loads(result.stdout)
    if manifest is None and token:
        assets = github_inventory(token)
        if "manifest.json" in assets:
            with github_asset(assets["manifest.json"], token) as response:
                manifest = json.load(response)
    if manifest is None:
        raise ValueError(f"Could not read manifest.json from {TAG}. Authenticate gh or supply "
                         "GITHUB_TOKEN with Contents: read for the private repository.")

    uids = model_uids(manifest)
    library = directory / "models"
    pending = [uid for uid in uids if not complete_glb(library / uid / "scene.glb")]
    if not pending:
        print(f"{len(uids)} GLBs ready in {library}")
        return

    staging = library / f".fetch-{TAG}"
    staging.mkdir(parents=True, exist_ok=True)
    names = [f"{uid}.glb" for uid in pending]
    missing = [name for name in names if not complete_glb(staging / name)]
    if missing and gh:
        download = command + ["--dir", str(staging), "--clobber"]
        for name in missing:
            download.extend(("--pattern", name))
        subprocess.run(download, check=False)

    missing = [name for name in names if not complete_glb(staging / name)]
    if missing and token:
        github_assets(missing, staging, token, assets if assets is not None else github_inventory(token))

    missing = []
    for uid, name in zip(pending, names):
        asset = staging / name
        if complete_glb(asset):
            target = library / uid / "scene.glb"
            target.parent.mkdir(exist_ok=True)
            asset.replace(target)
        else:
            missing.append(name)
    if missing:
        raise ValueError(f"{len(missing)} GLBs are missing. Check release availability and authenticate "
                         "gh for the private repository, or supply GITHUB_TOKEN with Contents: read.")
    print(f"{len(uids)} GLBs ready in {library}")


def prepare_upload(directory):
    library = directory / "models"
    with (directory / "manifest.json").open(encoding="utf-8") as handle:
        uids = model_uids(json.load(handle))
    staging = library / f".upload-{TAG}"
    paths = [library / uid / "scene.glb" for uid in uids]
    for path in paths:
        if not complete_glb(path) or path.stat().st_size >= 2_000_000_000:
            raise ValueError(f"Missing, invalid, or oversized GitHub release asset: {path}")
    staging.mkdir(exist_ok=True)
    for uid, path in zip(uids, paths):
        target = staging / f"{uid}.glb"
        if not target.exists():
            os.link(path, target)
        elif not target.samefile(path):
            raise ValueError(f"Upload path already exists and is not linked to {path}")
    if {path.name for path in staging.iterdir()} != {f"{uid}.glb" for uid in uids}:
        raise ValueError(f"Unexpected files in {staging}")
    print(f"Prepared {len(uids)} release GLBs in {staging}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--prepare-upload", action="store_true", help="stage local assets, without contacting GitHub")
    args = parser.parse_args()
    try:
        (prepare_upload if args.prepare_upload else fetch)(args.directory)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    except OSError as exc:
        # An HTTP/network exception can contain a signed download URL.
        print(f"Could not complete release setup: {type(exc).__name__} "
              f"({getattr(exc, 'code', None) or getattr(exc, 'errno', None) or 'no status'})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
