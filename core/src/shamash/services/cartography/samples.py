import hashlib
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import shamash as sh

ATTRIBUTION = Path(sh.__file__).resolve().parent / "data" / "ATTRIBUTION.md"
VERSION = "1"
RELEASE = (
    "https://codeberg.org/api/v1/repos/schobernoise/shamash/releases/tags/samples-v"
    + VERSION
)
ARCHIVE = "shamash-samples-{}.zip".format(VERSION)
TIMEOUT = 30
CHUNK = 1 << 20


def checkout() -> Path | None:
    if getattr(sys, "frozen", False):
        return None
    source = Path(sh.__file__).resolve().parents[2]
    return source / "data" / "sample" if (source / "pyproject.toml").is_file() else None


def cache() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    else:
        base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "shamash" / "samples" / VERSION


def fetch(url: str):
    request = urllib.request.Request(
        url, headers={"User-Agent": "shamash-core/" + sh.__version__}
    )
    return urllib.request.urlopen(request, timeout=TIMEOUT)


def published() -> tuple[str, str]:
    url = os.environ.get("SHAMASH_SAMPLES_URL", RELEASE)
    try:
        with fetch(url) as response:
            release = json.load(response)
    except urllib.error.URLError as error:
        raise sh.core.exceptions.SampleDataError(
            url, "cannot reach the sample data ({})".format(error.reason)
        ) from error
    assets = {
        asset["name"]: asset["browser_download_url"] for asset in release["assets"]
    }
    if ARCHIVE not in assets or ARCHIVE + ".sha256" not in assets:
        raise sh.core.exceptions.SampleDataError(
            url, "the release has no {} with its .sha256".format(ARCHIVE)
        )
    return assets[ARCHIVE], assets[ARCHIVE + ".sha256"]


def download(url: str, target: Path, progress=None) -> str:
    digest = hashlib.sha256()
    with fetch(url) as response, open(target, "wb") as out:
        while chunk := response.read(CHUNK):
            digest.update(chunk)
            out.write(chunk)
            if progress:
                progress(len(chunk))
    return digest.hexdigest()


def unpack(archive: Path, into: Path) -> None:
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.namelist():
            parts = Path(member).parts
            if member.startswith("/") or ".." in parts:
                raise sh.core.exceptions.SampleDataError(
                    str(archive), "refusing the entry {}".format(member)
                )
        bundle.extractall(into)
        for member in bundle.infolist():
            stamp = time.mktime(member.date_time + (0, 0, -1))
            os.utime(into / member.filename, (stamp, stamp))


def install(into: Path) -> None:
    archive_url, digest_url = published()
    staging = into.with_name(into.name + ".part")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    try:
        bundle = staging / ARCHIVE
        sh.logger.info("downloading %s", ARCHIVE)
        with fetch(digest_url) as response:
            expected = response.read().decode("ascii").split()[0]
        if download(archive_url, bundle) != expected:
            raise sh.core.exceptions.SampleDataError(
                archive_url, "does not match its .sha256; nothing was unpacked"
            )
        unpack(bundle, staging)
        bundle.unlink()
        into.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staging, into)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=False)
        raise
    sh.logger.info("Wrote %s", into)


def directory() -> Path:
    local = os.environ.get("SHAMASH_SAMPLES")
    if local:
        path = Path(local)
        if not path.is_dir():
            raise sh.core.exceptions.SampleDataError(
                local, "SHAMASH_SAMPLES is not a directory"
            )
        return path
    source = checkout()
    if source is not None and source.is_dir():
        return source
    cached = cache()
    if not cached.is_dir():
        install(cached)
    return cached
