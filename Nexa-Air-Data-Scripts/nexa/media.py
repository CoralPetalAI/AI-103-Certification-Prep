"""The media pack: the photos, clips and calls of Modules 7 to 9, the same files for everyone.

generate_data.py calls media_step() last. It downloads the pack from the student repository's release page, or reads a
zip you already have, and checks every file against media/media_public_manifest.json. When all files are already there
and match, nothing is downloaded.
"""
import hashlib
import json
import tempfile
import zipfile
from pathlib import Path

from nexa.output import table_file

MANIFEST = Path(__file__).resolve().parents[1] / "media" / "media_public_manifest.json"
RELEASES = "https://github.com/CoralPetalAI/AI-103-Certification-Prep/releases/download"
LATER = 'Your tables and documents are complete. Run "python generate_data.py --extras-only" later.'
NO_DATA = ("Your tables and documents aren't complete yet: run \"python generate_data.py\", which builds them and adds "
           "the media pack.")


class NotAvailable(Exception):
    """The pack can't be downloaded now: no release yet, or no connection."""


class Damaged(Exception):
    """The zip, or a file in it, isn't the published one."""


def load_manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def default_url(manifest):
    return f"{RELEASES}/media-pack-{manifest['version']}/{manifest['zip']['file']}"


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def media_status(data_dir, manifest=None):
    """The pack's files that are missing from <data_dir>/media, and those that differ. Other files are ignored."""
    missing, differ = [], []
    for item in (manifest or load_manifest())["files"]:
        path = Path(data_dir) / "media" / item["file"]
        if not path.is_file():
            missing.append(item["file"])
        elif path.stat().st_size != item["bytes"] or file_sha256(path) != item["sha256"]:
            differ.append(item["file"])
    return missing, differ


def _download(url, path, size):
    import requests
    try:
        with requests.get(url, stream=True, timeout=(10, 60)) as reply:
            if reply.status_code != 200:
                raise NotAvailable("not available to download yet")
            done = 0
            with open(path, "wb") as f:
                for block in reply.iter_content(1 << 20):
                    done += len(block)
                    if done > size:
                        raise Damaged("the downloaded file is not the published zip")
                    f.write(block)
    except requests.RequestException:
        raise NotAvailable("could not be downloaded, the connection failed") from None


def fetch_media(data_dir, zip_path=None, url=None):
    """Put the pack in <data_dir>/media and return how many files were written (0 when all of them already match).

    Only the files the manifest names are read from the zip, each checked by its SHA-256 before it is written.
    """
    manifest = load_manifest()
    missing, differ = media_status(data_dir, manifest)
    todo = set(missing) | set(differ)
    if not todo:
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        if zip_path is None:
            zip_path = Path(tmp) / manifest["zip"]["file"]
            print(f"Media pack: downloading {manifest['zip']['bytes'] / 1e6:.0f} MB", flush=True)
            _download(url or default_url(manifest), zip_path, manifest["zip"]["bytes"])
        elif not Path(zip_path).is_file():
            raise Damaged(f"no such file: {zip_path}")
        if file_sha256(zip_path) != manifest["zip"]["sha256"]:
            raise Damaged("the zip is incomplete or is not the published one")
        with zipfile.ZipFile(zip_path) as pack:
            for item in manifest["files"]:
                if item["file"] not in todo:
                    continue
                content = pack.read(f"media/{item['file']}")
                if hashlib.sha256(content).hexdigest() != item["sha256"]:
                    raise Damaged(f"{item['file']} in the zip is not the published file")
                path = Path(data_dir) / "media" / item["file"]
                path.parent.mkdir(parents=True, exist_ok=True)
                part = path.with_name(path.name + ".part")
                part.write_bytes(content)
                part.replace(path)
    return len(todo)


def next_step(data_dir):
    """What to run next. The data is complete when every table and document its manifest.json names is in the folder."""
    data_dir = Path(data_dir)
    try:
        made = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
        files = [table_file(t) for t in made["tables"]] + [f"documents/{d}" for d in made["documents"]]
    except (OSError, ValueError, KeyError):
        return NO_DATA
    return LATER if files and all((data_dir / f).is_file() for f in files) else NO_DATA


def media_step(data_dir, zip_path=None, url=None):
    """The last step of generate_data.py. Returns the exit code: 0, or 1 when the zip is damaged."""
    try:
        written = fetch_media(data_dir, zip_path, url)
    except NotAvailable as reason:
        print(f"Media pack: {reason} (photos, clips and calls for Modules 7 to 9). {next_step(data_dir)}")
        return 0
    except Damaged as reason:
        print(f"Media pack: {reason}. Nothing was changed. {next_step(data_dir)}")
        return 1
    total = len(load_manifest()["files"])
    print(f"Media pack: {total} files in {Path(data_dir) / 'media'}" + (f", {written} written" if written else ""))
    return 0
