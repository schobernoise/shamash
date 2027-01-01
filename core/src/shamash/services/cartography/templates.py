import json
import os
import shutil
from pathlib import Path

import orogen.reconstruction
import orogen.relief
from orogen import grid as grids

import shamash as sh
from shamash.services.cartography import samples

VERSION = "2"
RELEASE = (
    "https://codeberg.org/api/v1/repos/schobernoise/shamash/releases/tags/samples-v"
    + VERSION
)
ARCHIVES = (
    "shamash-samples-{}.zip".format(VERSION),
    "shamash-earth-history-{}.zip".format(VERSION),
)
TEMPLATES = ("earth",)
UNPACKING = "Unpacking the Earth template"
MEGABYTE = 1 << 20


def cache() -> Path:
    return samples.cache().parents[1] / "templates" / VERSION


def local() -> Path | None:
    given = os.environ.get("SHAMASH_TEMPLATE")
    if not given:
        return None
    if not Path(given).is_dir():
        raise sh.core.exceptions.SampleDataError(
            given, "SHAMASH_TEMPLATE is not a directory"
        )
    return Path(given)


def cached() -> bool:
    return local() is not None or cache().is_dir()


def published() -> dict:
    url = os.environ.get("SHAMASH_TEMPLATE_URL", RELEASE)
    try:
        with samples.fetch(url) as response:
            release = json.load(response)
    except OSError as error:
        raise sh.core.exceptions.SampleDataError(
            url, "cannot reach the Earth template ({})".format(error)
        ) from error
    assets = {asset["name"]: asset for asset in release["assets"]}
    missing = [
        name
        for archive in ARCHIVES
        for name in (archive, archive + ".sha256")
        if name not in assets
    ]
    if missing:
        raise sh.core.exceptions.SampleDataError(
            url, "the release has no {}".format(", ".join(missing))
        )
    return {
        archive: (
            assets[archive]["browser_download_url"],
            assets[archive + ".sha256"]["browser_download_url"],
            assets[archive]["size"],
        )
        for archive in ARCHIVES
    }


def install(progress=None) -> Path:
    into = cache()
    assets = published()
    total = sum(size for _, _, size in assets.values())
    done = 0

    def counted(chunk: int) -> None:
        nonlocal done
        done += chunk
        if progress:
            progress(done // MEGABYTE, total // MEGABYTE, "MB downloaded")

    staging = into.with_name(into.name + ".part")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    try:
        for archive, (archive_url, digest_url, _) in assets.items():
            sh.logger.info("downloading %s", archive)
            with samples.fetch(digest_url) as response:
                expected = response.read().decode("ascii").split()[0]
            bundle = staging / archive
            if samples.download(archive_url, bundle, counted) != expected:
                raise sh.core.exceptions.SampleDataError(
                    archive_url, "does not match its .sha256; nothing was unpacked"
                )
            samples.unpack(bundle, staging)
            bundle.unlink()
        os.replace(staging, into)
    except BaseException:
        shutil.rmtree(staging)
        raise
    sh.logger.info("Wrote %s", into)
    return into


def directory(progress=None) -> Path:
    return local() or (cache() if cache().is_dir() else install(progress))


def create(template: str, target: Path, progress=None) -> None:
    if template not in TEMPLATES:
        raise ValueError(
            "no template {}; there is {}".format(template, ", ".join(TEMPLATES))
        )
    if target.exists() and any(target.iterdir()):
        raise sh.core.exceptions.MapProjectError(
            str(target), "not empty; a template only starts a new project"
        )
    source = directory(progress)
    sh.logger.info("[1/1] %s", UNPACKING)
    shutil.copytree(source, target, dirs_exist_ok=True)
    with sh.god.scope():
        sh.services.Worldloader().load(target / sh.services.cartography.WORLD_FILE)
        radius = sh.god.summons(template).radius
    draw_relief(target / template / "terrain", radius)
    rebuild_history(target / template / "tectonics", progress)
    sh.services.snapshots.mark_present(
        target, template, sh.services.tectonics.snapshot_folders(target, template)[-1]
    )
    sh.services.cartography.draw_built(target, template)
    sh.logger.info("Wrote %s from the %s template", target, template)


def draw_relief(terrain: Path, radius: float) -> None:
    for folder in sorted(terrain.iterdir()):
        dem = json.loads((folder / "dem.json").read_text(encoding="utf-8"))
        heights = grids.read_png16(folder / "dem.png", *dem["elevation"])
        orogen.relief.write(folder / "relief.png", heights, radius)


def rebuild_history(tectonics: Path, progress=None) -> None:
    snapshots = sorted(
        tectonics.iterdir(), key=lambda folder: int(folder.name.rsplit("-", 1)[1])
    )
    installed = orogen.reconstruction.version()
    built = {orogen.reconstruction.built_by(folder) for folder in snapshots}
    if built == {installed}:
        return
    sh.logger.info(
        "the snapshots were built by orogen %s, this is %s: rebuilding them",
        ", ".join(sorted(str(version) for version in built)),
        installed,
    )
    for number, folder in enumerate(snapshots, 1):
        if number > 1:
            shutil.copy2(
                snapshots[number - 2] / "next" / "crust.npz",
                folder / "seed" / "crust.npz",
            )
        orogen.reconstruction.build(folder, overwrite=True)
        if progress:
            progress(number, len(snapshots), "snapshots rebuilt")
