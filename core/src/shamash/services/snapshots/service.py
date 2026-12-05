from __future__ import annotations

import shutil
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

import shamash as sh

STEPS = ("terrain", "climate", "erosion", "hydrology", "deserts", "networks", "texture")

_chosen: ContextVar[str | None] = ContextVar("snapshot", default=None)


@contextmanager
def chosen(snapshot: str | None):
    token = _chosen.set(snapshot)
    try:
        yield
    finally:
        _chosen.reset(token)


def chosen_snapshot() -> str | None:
    return _chosen.get()


def snapshot_id(body_id: str, years: int) -> str:
    return "{}-{}".format(body_id, years)


def years_of(snapshot: str) -> int:
    return int(snapshot.rsplit("-", 1)[1])


def is_snapshot_id(name: str, body_id: str) -> bool:
    prefix = body_id + "-"
    return name.startswith(prefix) and name[len(prefix) :].isdigit()


def star_of(body_id: str):
    body = sh.god.summons(body_id)
    planet = getattr(body, "parent_planet", None)
    return sh.god.summons(sh.god.summons(planet).parent_star if planet else body.parent_star)


def datum_years(star) -> int:
    return round(
        1e9
        * sh.utils.units.convert(
            star.current_age, sh.utils.units.TimeUnit.S, sh.utils.units.TimeUnit.GYR
        )
    )


def newest_of_star(directory: Path, star_id: str, without: str | None = None) -> int | None:
    bodies = sh.services.cartography.read_manifest(directory)["bodies"]
    return max(
        (
            years_of(folders[-1].name)
            for body_id in bodies
            if body_id != without and star_of(body_id)._id == star_id
            for folders in [sh.services.tectonics.snapshot_folders(directory, body_id)]
            if folders
        ),
        default=None,
    )


def start_of(directory: Path, body_id: str) -> int:
    folder = sh.services.tectonics.working_folder(directory, body_id)
    if folder.name != sh.services.tectonics.TEMP:
        return years_of(folder.name) - round(
            sh.services.tectonics.reconstructed_duration(folder) * 1e6
        )
    earlier = sh.services.tectonics.snapshot_folders(directory, body_id)
    return years_of(earlier[-1].name) if earlier else datum_years(star_of(body_id))


def end_of(directory: Path, body_id: str, duration: float) -> int:
    star = star_of(body_id)
    datum, newest = datum_years(star), newest_of_star(directory, star._id)
    if newest is not None and newest != datum:
        raise sh.core.exceptions.MapProjectError(
            str(sh.services.cartography.project_world(directory)),
            "{}'s current_age is {} years, but its newest snapshot is at {}: the age "
            "follows the snapshots, so set it back to {:g} Gyr".format(
                star._id, datum, newest, newest / 1e9
            ),
        )
    folder = sh.services.tectonics.working_folder(directory, body_id)
    start = start_of(directory, body_id)
    end = start + round(duration * 1e6)
    others = newest_of_star(directory, star._id, without=body_id)
    if others is not None and end < others:
        raise sh.core.exceptions.MapProjectError(
            str(folder),
            "would end at {} years, before {}'s age of {} years, which another body's "
            "snapshot set; let it last at least {:g} Myr".format(
                end, star._id, others, (others - start) / 1e6
            ),
        )
    return end


def settle(directory: Path, body_id: str, folder: Path, end: int) -> str:
    snapshot = snapshot_id(body_id, end)
    if folder.name != snapshot:
        target = folder.with_name(snapshot)
        if target.exists():
            raise sh.core.exceptions.MapProjectError(
                str(target), "exists already: a snapshot of no duration cannot be built"
            )
        folder.rename(target)
        if folder.name != sh.services.tectonics.TEMP:
            _rename_builds(directory, body_id, folder.name, snapshot)
        sh.logger.info("%s: %s is %s", body_id, folder.name, snapshot)
    set_datum(directory, body_id, end)
    return snapshot


def _rename_builds(directory: Path, body_id: str, old: str, new: str) -> None:
    for step in STEPS:
        built = directory / body_id / step / old
        if built.is_dir():
            built.rename(built.with_name(new))
    relink(directory, body_id)


def set_datum(directory: Path, body_id: str, years: int) -> None:
    star = star_of(body_id)
    if datum_years(star) == years:
        return
    star.current_age = sh.utils.units.convert(
        years / 1e9, sh.utils.units.TimeUnit.GYR, sh.utils.units.TimeUnit.S
    )
    world = sh.services.WorldFile(sh.services.cartography.project_world(directory))
    world.sync(sh.god.world)
    world.save()
    sh.logger.info("%s is %g Gyr old now, the moment of its newest snapshot", star._id, years / 1e9)


def ids(directory: Path, body_id: str, step: str) -> list:
    root = directory / body_id / step
    if not root.is_dir():
        return []
    return sorted(
        (path.name for path in root.iterdir() if path.is_dir() and is_snapshot_id(path.name, body_id)),
        key=years_of,
    )


def latest(directory: Path, body_id: str) -> str:
    reconstructed = sh.services.tectonics.latest_reconstruction(directory, body_id)
    if reconstructed is not None:
        return reconstructed.name
    found = sorted({name for step in STEPS for name in ids(directory, body_id, step)}, key=years_of)
    return found[-1] if found else snapshot_id(body_id, datum_years(star_of(body_id)))


def current(directory: Path, body_id: str) -> str:
    snapshot = _chosen.get()
    return snapshot if snapshot and is_snapshot_id(snapshot, body_id) else latest(directory, body_id)


def folder(directory: Path, body_id: str, step: str) -> Path:
    if sh.services.previews.previewed(step):
        return sh.services.previews.folder(directory, body_id, step)
    return directory / body_id / step / current(directory, body_id)


def built(directory: Path, body_id: str) -> list:
    names = [
        path.name for path in sh.services.tectonics.snapshot_folders(directory, body_id)
    ] or [latest(directory, body_id)]
    return [
        {
            "snapshot": name,
            "years": years_of(name),
            "steps": [
                step
                for step in STEPS
                if (directory / body_id / step / name).is_dir()
                and any((directory / body_id / step / name).iterdir())
            ],
        }
        for name in names
    ]


def remove_latest(directory: Path, body_id: str) -> str:
    removed = sh.services.tectonics.remove_latest_folder(directory, body_id)
    name = removed.name[: -len(".removed")]
    keep = bool(sh.settings.config.keep_removed_snapshots)
    if not keep:
        shutil.rmtree(removed)
    for step in STEPS:
        target = directory / body_id / step / name
        if not target.exists():
            continue
        if keep:
            kept = target.with_name(target.name + ".removed")
            if kept.exists():
                shutil.rmtree(kept)
            target.rename(kept)
        else:
            shutil.rmtree(target)
    sh.logger.info(
        "%s: removed %s and its builds%s",
        body_id,
        name,
        ", kept as .removed" if keep else "",
    )
    if name != sh.services.tectonics.TEMP:
        star = star_of(body_id)
        set_datum(directory, body_id, newest_of_star(directory, star._id))
    return name


def href(directory: Path, body_id: str, path: Path) -> str:
    return "../" + path.relative_to(directory / body_id).as_posix()


def relink(directory: Path, body_id: str) -> None:
    template = sh.services.cartography.template_path(directory, body_id)
    if not template.is_file():
        return
    entry = sh.services.cartography.read_body(
        sh.services.cartography.manifest_path(directory, body_id), body_id
    )
    dem = sh.services.terrain.current_dem(directory, body_id, entry)
    targets = (
        ("height", sh.services.terrain.IMAGE_ID, dem.with_name("dem_8bit.png")),
        (
            "water",
            sh.services.hydrology.IMAGE_ID,
            sh.services.hydrology.hydrology_directory(directory, body_id) / "water.png",
        ),
        (
            "night",
            sh.services.networks.NIGHT_IMAGE_ID,
            sh.services.networks.networks_directory(directory, body_id) / "night.png",
        ),
    )
    document = sh.services.svg.read(template)
    texture = sh.services.texture.output(directory, body_id)
    base = next(
        (
            g
            for g in document.getroot()
            if g.get("id") == sh.services.cartography.service.TEXTURE_LAYER
        ),
        None,
    )
    if base is not None and texture.is_file():
        sh.services.svg.put_image(
            base,
            sh.services.cartography.service.TEXTURE_IMAGE,
            href(directory, body_id, texture),
            entry["width"],
        )
    for name, image_id, path in targets:
        channel = sh.services.svg.channel(document, name)
        if channel is not None and path.is_file():
            sh.services.svg.put_image(
                channel, image_id, href(directory, body_id, path), entry["width"]
            )
    if sh.services.svg.write(
        document, template, backup=template.with_name("map.svg.bak")
    ):
        sh.logger.info(
            "Linked the channels of %s to %s",
            template,
            current(directory, body_id),
        )
