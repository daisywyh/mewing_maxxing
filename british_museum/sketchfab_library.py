"""Inventory and download the British Museum's public Sketchfab collection."""

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import struct
import sys
from tempfile import TemporaryDirectory
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile


API = "https://api.sketchfab.com"
CATALOGUE = f"{API}/v3/models?user=britishmuseum"
FORMATS = ("glb", "gltf")
FIELDS = (
    "uid", "name", "license", "licenseUid", "isDownloadable", "faceCount",
    "vertexCount", "url", "glbBytes", "gltfBytes",
)


def retry_delay(retry_after, attempt):
    if retry_after:
        try:
            return max(0, int(retry_after))
        except ValueError:
            try:
                date = parsedate_to_datetime(retry_after)
                return max(0, (date - datetime.now(timezone.utc)).total_seconds())
            except (ValueError, TypeError):
                pass
    return 2 ** attempt


def open_with_retry(request):
    for attempt in range(5):
        try:
            return urlopen(request, timeout=60)
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 4:
                raise
            delay = retry_delay(exc.headers.get("Retry-After"), attempt)
            status = f"HTTP {exc.code}"
            exc.close()
        except (URLError, TimeoutError, http.client.HTTPException):
            if attempt == 4:
                raise
            delay = retry_delay(None, attempt)
            status = "network error"
        print(f"{status}; retrying in {delay:.0f}s", file=sys.stderr)
        time.sleep(delay)


def api_json(url, authorization=None):
    if not url.startswith(f"{API}/v3/"):
        raise ValueError("Unexpected Sketchfab API URL")
    request = Request(url)
    if authorization:
        request.add_unredirected_header("Authorization", authorization)
    with open_with_retry(request) as response:
        return json.load(response)


def catalogue_rows():
    url = CATALOGUE
    seen_pages = set()
    rows = {}
    while url:
        if url in seen_pages:
            raise ValueError("Repeated pagination URL in Sketchfab catalogue")
        seen_pages.add(url)
        page = api_json(url)
        for model in page["results"]:
            if model["user"]["username"].lower() != "britishmuseum":
                raise ValueError("Unexpected account in Sketchfab catalogue")
            license_info = model.get("license") or {}
            archives = model.get("archives") or {}
            rows[model["uid"]] = {
                "uid": model["uid"],
                "name": model["name"],
                "license": license_info.get("label"),
                "licenseUid": license_info.get("uid"),
                "isDownloadable": model["isDownloadable"],
                "faceCount": model.get("faceCount"),
                "vertexCount": model.get("vertexCount"),
                "url": model["viewerUrl"],
                "glbBytes": (archives.get("glb") or {}).get("size"),
                "gltfBytes": (archives.get("gltf") or {}).get("size"),
            }
        url = page["next"]
    return list(rows.values())


def write_manifest(directory):
    rows = catalogue_rows()
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "manifest.json").open("w", encoding="utf-8") as handle:
        json.dump(rows, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    with (directory / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    downloadable = [row for row in rows if row["isDownloadable"]]
    print(f"{len(rows)} public models; {len(downloadable)} downloadable; "
          f"{len(rows) - len(downloadable)} not downloadable")
    licenses = Counter(row["license"] or "(not listed)" for row in downloadable)
    for label, count in licenses.most_common():
        print(f"  {count:>3}  {label}")
    sizes = [row["glbBytes"] or row["gltfBytes"] for row in downloadable]
    print(f"Estimated download: {sum(size for size in sizes if size):,} bytes "
          f"({sum(size is not None for size in sizes)}/{len(sizes)} sizes available; GLB preferred)")


def extract_scene(archive, target):
    with ZipFile(archive) as zipped:
        # Reject paths rather than let extractall silently rename asset references.
        for name in zipped.namelist():
            if name.startswith("/") or "\\" in name or ":" in name or ".." in name.split("/"):
                raise ValueError("Unsafe path in glTF archive")
        zipped.extractall(target)
    standard = target / "scene.gltf"
    if standard.is_file():
        return standard
    scenes = list(target.rglob("*.gltf"))
    if len(scenes) != 1:
        raise ValueError("glTF archive has no unambiguous scene")
    return scenes[0]


def download_archive(url, target, expected_size):
    if urlsplit(url).scheme != "https":
        raise ValueError("Expected an HTTPS download URL")
    with open_with_retry(url) as response, target.open("wb") as output:
        length = response.headers.get("Content-Length")
        shutil.copyfileobj(response, output)
    actual = target.stat().st_size
    if not actual or any(actual != size for size in (expected_size, int(length) if length else None)
                         if size is not None):
        raise ValueError("Archive size does not match the download response")


def download_model(row, library, authorization):
    uid = row["uid"]
    if not re.fullmatch(r"[0-9a-f]{32}", uid):
        raise ValueError("Invalid Sketchfab model UID")
    destination = library / uid
    if destination.exists():
        existing = next((path for path in destination.rglob("*.gl*")
                         if path.is_file() and path.suffix in (".glb", ".gltf")), None)
        if existing is None:
            raise ValueError("Existing model directory has no scene; move it aside and retry")
        return "existing", existing
    options = api_json(f"{API}/v3/models/{uid}/download", authorization)
    for kind in FORMATS:
        archive = options.get(kind) or {}
        if archive.get("url"):
            break
    else:
        raise ValueError("Sketchfab returned neither a GLB nor a glTF download")
    with TemporaryDirectory(prefix=f".{uid}-", dir=library) as temporary:
        staging = Path(temporary)
        model = staging / uid
        model.mkdir()
        if kind == "glb":
            scene = model / "scene.glb"
            download_archive(archive["url"], scene, archive.get("size"))
            with scene.open("rb") as data:
                header = data.read(12)
            if len(header) != 12 or struct.unpack("<4sII", header) != (b"glTF", 2, scene.stat().st_size):
                raise ValueError("Download is not a complete GLB 2.0 file")
        else:
            zip_path = staging / "gltf.zip"
            download_archive(archive["url"], zip_path, archive.get("size"))
            scene = extract_scene(zip_path, model)
        relative_scene = scene.relative_to(model)
        model.rename(destination)
    return "downloaded", destination / relative_scene


def download_models(directory, uids, authorization):
    with (directory / "manifest.json").open(encoding="utf-8") as handle:
        catalogue = {row["uid"]: row for row in json.load(handle)}
    selected = []
    for uid in dict.fromkeys(uids):
        if uid not in catalogue:
            raise ValueError(f"Model UID {uid} is not in manifest.json")
        row = catalogue[uid]
        if not row["isDownloadable"]:
            raise ValueError(f"{row['name']} ({uid}) is not downloadable on Sketchfab")
        selected.append(row)

    library = directory / "models"
    library.mkdir(exist_ok=True)
    counts = Counter()
    for row in selected:
        try:
            status, path = download_model(row, library, authorization)
        except HTTPError as exc:
            if exc.code == 429 or (exc.code == 401 and exc.url.startswith(f"{API}/v3/")):
                raise
            print(f"Failed {row['uid']}: HTTP {exc.code}", file=sys.stderr)
            counts["failed"] += 1
        except (OSError, ValueError, BadZipFile, http.client.HTTPException) as exc:
            # Network exceptions can contain URLs with credentials in their query.
            print(f"Failed {row['uid']}: {exc if isinstance(exc, ValueError) else type(exc).__name__}",
                  file=sys.stderr)
            counts["failed"] += 1
        else:
            print(f"{status}: {path}")
            counts[status] += 1
    print("; ".join(f"{counts[key]} {key}" for key in ("downloaded", "existing", "failed")))
    return bool(counts["failed"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path(__file__).resolve().parent,
                        help="manifest and output directory (default: directory containing this script)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("manifest", help="fetch public catalogue and write JSON and CSV")
    download = commands.add_parser("download", help="download only the requested models")
    download.add_argument("uids", nargs="+", metavar="UID", help="one or more model UIDs from manifest.json")
    args = parser.parse_args()
    try:
        if args.command == "manifest":
            write_manifest(args.directory)
            return 0
        token = os.environ.get("SKETCHFAB_API_TOKEN")
        oauth = os.environ.get("SKETCHFAB_OAUTH_ACCESS_TOKEN")
        if not (token or oauth):
            parser.error("set SKETCHFAB_API_TOKEN or SKETCHFAB_OAUTH_ACCESS_TOKEN")
        authorization = f"Token {token}" if token else f"Bearer {oauth}"
        return download_models(args.directory, args.uids, authorization)
    except HTTPError as exc:
        print(f"Sketchfab request failed: HTTP {exc.code}", file=sys.stderr)
    except (OSError, ValueError, http.client.HTTPException) as exc:
        print(f"Unable to finish: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
