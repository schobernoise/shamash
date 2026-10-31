import argparse
import hashlib
import json
import os
import platform
import re
import sys
import urllib.error
import urllib.request
from importlib import metadata
from pathlib import Path

import shamash as sh

RELEASES = "https://codeberg.org/api/v1/repos/schobernoise/shamash/releases?limit=50"
EXECUTABLE_TAG = re.compile(r"^v\d+(\.\d+)*$")
EXECUTABLES = ("shamash", "shamash-gui")
SYSTEMS = {"linux": "linux", "win32": "windows"}
MACHINES = {"x86_64": "x86_64", "amd64": "x86_64"}
TIMEOUT = 30
CHUNK = 1 << 20


class UpdateError(RuntimeError):
    pass


def installed_version() -> str:
    return metadata.version("shamash-gui")


def parsed(version: str) -> tuple:
    return tuple(int(part) for part in version.removeprefix("v").split("."))


def executable_name(name: str) -> str:
    return name + ".exe" if sys.platform == "win32" else name


def asset_suffix() -> str:
    system, machine = SYSTEMS.get(sys.platform), MACHINES.get(platform.machine().lower())
    if system is None or machine is None:
        raise UpdateError("no shamash release is built for {} {}".format(sys.platform, platform.machine()))
    return "{}-{}{}".format(system, machine, ".exe" if system == "windows" else "")


def fetch(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": "shamash-gui/" + installed_version()})
    return urllib.request.urlopen(request, timeout=TIMEOUT)


def latest() -> tuple[str, dict]:
    url = os.environ.get("SHAMASH_RELEASES", RELEASES)
    try:
        with fetch(url) as response:
            releases = json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise UpdateError("no shamash release published yet at {}".format(url)) from error
        raise
    published = {
        parsed(release["tag_name"]): release
        for release in releases
        if EXECUTABLE_TAG.match(release["tag_name"]) and not release["draft"] and not release["prerelease"]
    }
    if not published:
        raise UpdateError("no shamash release published yet at {}".format(url))
    release = published[max(published)]
    assets = {asset["name"]: asset["browser_download_url"] for asset in release["assets"]}
    return release["tag_name"].removeprefix("v"), assets


def check() -> str | None:
    version = latest()[0]
    if parsed(version) <= parsed(installed_version()):
        sh.logger.info("shamash %s is the latest release", installed_version())
        return None
    sh.logger.info("shamash %s is available, this is %s", version, installed_version())
    return version


def targets(running: str) -> dict[str, Path]:
    folder = Path(sys.executable).parent
    found = {name: folder / executable_name(name) for name in EXECUTABLES}
    found[running] = Path(sys.executable)
    return {name: path for name, path in found.items() if path.is_file()}


def refuse_unless_updatable(paths) -> None:
    if not getattr(sys, "frozen", False):
        raise UpdateError("shamash runs from a Python install here; update it with git pull or uv pip install -U")
    for path in paths:
        if path.resolve().is_relative_to("/usr"):
            raise UpdateError("{} was installed by a package manager; update it with that".format(path))
        if not os.access(path.parent, os.W_OK):
            raise UpdateError("cannot write to {}".format(path.parent))


def download(url: str, target: Path) -> str:
    digest = hashlib.sha256()
    with fetch(url) as response, open(target, "wb") as out:
        while chunk := response.read(CHUNK):
            digest.update(chunk)
            out.write(chunk)
    return digest.hexdigest()


def published_digest(url: str) -> str:
    with fetch(url) as response:
        return response.read().decode("ascii").split()[0]


def downloaded(version: str, assets: dict, paths: dict) -> dict[Path, Path]:
    suffix, staged = asset_suffix(), {}
    try:
        for name, path in paths.items():
            asset = "{}-{}-{}".format(name, version, suffix)
            if asset not in assets or asset + ".sha256" not in assets:
                raise UpdateError("release {} has no {} with its .sha256".format(version, asset))
            new = staged[path] = path.with_name(path.name + ".new")
            sh.logger.info("downloading %s", asset)
            if download(assets[asset], new) != published_digest(assets[asset + ".sha256"]):
                raise UpdateError("{} does not match its .sha256; nothing was replaced".format(asset))
    except BaseException:
        for new in staged.values():
            new.unlink(missing_ok=True)
        raise
    return staged


def replace(path: Path, new: Path) -> None:
    new.chmod(path.stat().st_mode)
    if sys.platform == "win32":
        old = path.with_name(path.name + ".old")
        old.unlink(missing_ok=True)
        path.rename(old)
    os.replace(new, path)


def install(running: str) -> str | None:
    version, assets = latest()
    if parsed(version) <= parsed(installed_version()):
        sh.logger.info("shamash %s is the latest release", installed_version())
        return None
    paths = targets(running)
    refuse_unless_updatable(paths.values())
    for path, new in downloaded(version, assets, paths).items():
        replace(path, new)
        sh.logger.info("replaced %s with %s", path, version)
    return version


def remove_leftovers() -> None:
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    folder = Path(sys.executable).parent
    for path in {folder / executable_name(name) for name in EXECUTABLES} | {Path(sys.executable)}:
        old = path.with_name(path.name + ".old")
        if not old.exists():
            continue
        try:
            old.unlink()
        except PermissionError:
            continue


def command(arguments: list) -> int:
    parser = argparse.ArgumentParser(
        prog="shamash self-update",
        description="Replace shamash, and shamash-gui beside it, with the latest release from Codeberg.",
    )
    parser.add_argument("--check", action="store_true", help="only say whether a newer release exists")
    args = parser.parse_args(arguments)
    sh.utils.configure_logging()
    try:
        if args.check:
            check()
        else:
            install("shamash")
    except (UpdateError, OSError) as error:
        sh.logger.error("self-update failed: %s", error)
        return 1
    return 0
