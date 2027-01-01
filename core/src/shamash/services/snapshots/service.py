from __future__ import annotations

import json
import shutil
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

import orogen.reconstruction

import shamash as sh

MARKS = "snapshots"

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


def age_years(star) -> int:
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
    return years_of(earlier[-1].name) if earlier else age_years(star_of(body_id))


def end_of(directory: Path, body_id: str, duration: float) -> int:
    star = star_of(body_id)
    age, newest = age_years(star), newest_of_star(directory, star._id)
    if newest is not None and newest != age:
        raise sh.core.exceptions.MapProjectError(
            str(sh.services.cartography.project_world(directory)),
            "{}'s current_age is {} years, but its newest snapshot is at {}: the age "
            "follows the snapshots, so set it back to {:g} Gyr".format(
                star._id, age, newest, newest / 1e9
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


def start_again(directory: Path, body_id: str, phase: Path, duration: float) -> int:
    end_of(directory, body_id, duration)
    start, star = start_years(phase), star_of(body_id)
    others = newest_of_star(directory, star._id, without=body_id)
    if others is not None and start != others:
        raise sh.core.exceptions.MapProjectError(
            str(phase),
            "starts at {} years, but another body of {} has its newest snapshot at {}; "
            "its plates cannot be generated again".format(start, star._id, others),
        )
    return start


def settle(directory: Path, body_id: str, folder: Path, end: int) -> str:
    snapshot = snapshot_id(body_id, end)
    if folder.name != snapshot:
        target = folder.with_name(snapshot)
        if target.exists():
            raise sh.core.exceptions.MapProjectError(
                str(target), "exists already: a snapshot of no duration cannot be built"
            )
        folder.rename(target)
        sh.logger.info("%s: %s is %s", body_id, folder.name, snapshot)
    set_age(directory, body_id, end)
    return snapshot


def set_age(directory: Path, body_id: str, years: int) -> None:
    star = star_of(body_id)
    if age_years(star) == years:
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
    present = present_mark(directory, body_id)
    if present is not None:
        return present.name
    found = sorted({name for step in STEPS for name in ids(directory, body_id, step)}, key=years_of)
    return found[-1] if found else snapshot_id(body_id, age_years(star_of(body_id)))


def current(directory: Path, body_id: str) -> str:
    snapshot = _chosen.get()
    return snapshot if snapshot and is_snapshot_id(snapshot, body_id) else latest(directory, body_id)


def folder(directory: Path, body_id: str, step: str) -> Path:
    if sh.services.previews.previewed(step):
        return sh.services.previews.folder(directory, body_id, step)
    return directory / body_id / step / current(directory, body_id)


def built(directory: Path, body_id: str) -> list:
    names = [path.name for path in marks(directory, body_id)] or [
        latest(directory, body_id)
    ]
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
    if not sh.settings.config.keep_removed_snapshots:
        shutil.rmtree(removed)
    if name != sh.services.tectonics.TEMP:
        phases = sh.services.tectonics.snapshot_folders(directory, body_id)
        for beyond in marks_after(directory, body_id, years_of(phases[-1].name)):
            discard(directory, body_id, beyond.name)
        if present_mark(directory, body_id) is None:
            mark_present(directory, body_id, phases[-1])
        star = star_of(body_id)
        set_age(directory, body_id, newest_of_star(directory, star._id))
    return name


def marks_directory(directory: Path, body_id: str) -> Path:
    return directory / body_id / MARKS


def marks(directory: Path, body_id: str) -> list:
    root = marks_directory(directory, body_id)
    if not root.is_dir():
        return []
    found = [
        path
        for path in root.iterdir()
        if path.is_dir() and is_snapshot_id(path.name, body_id)
    ]
    return sorted(found, key=lambda path: years_of(path.name))


def marks_after(directory: Path, body_id: str, years: int) -> list:
    return [mark for mark in marks(directory, body_id) if years_of(mark.name) > years]


def present_mark(directory: Path, body_id: str) -> Path | None:
    phases = sh.services.tectonics.snapshot_folders(directory, body_id)
    if not phases:
        return None
    folder = marks_directory(directory, body_id) / phases[-1].name
    return folder if folder.is_dir() else None


def make(directory: Path, body_id: str, at: int) -> str:
    phases = sh.services.tectonics.snapshot_folders(directory, body_id)
    if not phases:
        raise sh.core.exceptions.MapProjectError(
            str(sh.services.tectonics.tectonics_directory(directory, body_id)),
            "holds no snapshot; build Tectonics first",
        )
    years = years_of(phases[-1].name) - at * 10**6
    snapshot = snapshot_id(body_id, years)
    target = marks_directory(directory, body_id) / snapshot
    if target.exists():
        raise sh.core.exceptions.MapProjectError(str(target), "exists already")
    moment_into(phase_at(directory, body_id, years), years, target)
    sh.logger.info(
        "%s: made the snapshot %s, %d Myr before the present", body_id, snapshot, at
    )
    return snapshot


def phase_at(directory: Path, body_id: str, years: int) -> Path:
    phases = sh.services.tectonics.snapshot_folders(directory, body_id)
    for phase in phases:
        if start_years(phase) <= years <= years_of(phase.name):
            return phase
    raise sh.core.exceptions.MapProjectError(
        str(sh.services.tectonics.tectonics_directory(directory, body_id)),
        "has no motion at {} years: a snapshot lies between {} years and the "
        "present".format(years, start_years(phases[0])),
    )


def start_years(phase: Path) -> int:
    return years_of(phase.name) - round(
        sh.services.tectonics.reconstructed_duration(phase) * 1e6
    )


def moment_into(phase: Path, years: int, target: Path) -> None:
    staging = target.with_name(target.name + ".part")
    if staging.exists():
        shutil.rmtree(staging)
    orogen.reconstruction.moment(
        phase,
        (years_of(phase.name) - years) / 1e6,
        staging,
        progress=sh.services.tectonics.moved,
    )
    sh.services.cartography.draw(staging / "crust")
    if target.exists():
        shutil.rmtree(target)
    staging.rename(target)


def mark_present(directory: Path, body_id: str, phase: Path) -> Path:
    target = marks_directory(directory, body_id) / phase.name
    staging = target.with_name(target.name + ".part")
    if staging.exists():
        shutil.rmtree(staging)
    (staging / "gplates").mkdir(parents=True)
    settings = json.loads(
        (phase / "gplates" / "tectonics.json").read_text(encoding="utf-8")
    )
    (staging / "gplates" / "tectonics.json").write_text(
        json.dumps({**settings, "moment": 0.0, "phase": phase.name}, indent=2) + "\n",
        encoding="utf-8",
    )
    (staging / "reconstructed").mkdir()
    for name in (
        "plates_0Ma.geojson",
        "continents_0Ma.geojson",
        orogen.reconstruction.BUILT_BY,
    ):
        shutil.copy2(phase / "reconstructed" / name, staging / "reconstructed" / name)
    shutil.copytree(phase / "next", staging / "next")
    if (phase / "crust").is_dir():
        shutil.copytree(phase / "crust", staging / "crust")
        sh.services.cartography.draw(staging / "crust")
    if target.exists():
        shutil.rmtree(target)
    staging.rename(target)
    return target


def refresh_marks(directory: Path, body_id: str, phase: Path) -> None:
    end = years_of(phase.name)
    for beyond in marks_after(directory, body_id, end):
        discard(directory, body_id, beyond.name)
    for mark in marks(directory, body_id):
        if start_years(phase) < years_of(mark.name) < end:
            sh.logger.info(
                "%s: %s lies in the rebuilt motion, made again", body_id, mark.name
            )
            moment_into(phase, years_of(mark.name), mark)
    mark_present(directory, body_id, phase)
    relink(directory, body_id)


def remove(directory: Path, body_id: str, snapshot: str) -> str:
    target = marks_directory(directory, body_id) / snapshot
    if not target.is_dir():
        raise sh.core.exceptions.MapProjectError(str(target), "is no snapshot")
    present = present_mark(directory, body_id)
    if present is not None and present.name == snapshot:
        raise sh.core.exceptions.MapProjectError(
            str(target),
            "is the present and cannot be removed; move the present instead",
        )
    discard(directory, body_id, snapshot)
    return snapshot


def discard(directory: Path, body_id: str, name: str) -> None:
    keep = bool(sh.settings.config.keep_removed_snapshots)
    targets = [marks_directory(directory, body_id) / name] + [
        directory / body_id / step / name for step in STEPS
    ]
    for target in targets:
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
        "%s: removed the snapshot %s and its builds%s",
        body_id,
        name,
        ", kept as .removed" if keep else "",
    )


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
