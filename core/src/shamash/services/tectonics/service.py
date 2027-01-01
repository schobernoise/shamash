from __future__ import annotations

import functools
import json
import math
import shutil
from pathlib import Path

from naturedynamics.geophysics import plate_kinematics
import numpy
import orogen.fitting
import orogen.grid
import orogen.motion
import orogen.phase
import orogen.plates
import orogen.reconstruction

import shamash as sh

FIRST_PLATE_ID = 101

DENSIFY_DEGREES = 1.0

POLAR_LIMIT = 89.99

LAYERS = ("plates", "motion", "continents")


TEMP = "temp"

MERGE_DISTANCE_M = 50e3


def moved(done: int, total: int) -> None:
    sh.logger.info("(%d/%d) Myr of crust moved", done, total)


def tectonics_directory(directory: Path, body_id: str) -> Path:
    if sh.services.previews.previewed("tectonics"):
        return sh.services.previews.folder(directory, body_id, "tectonics")
    return directory / body_id / "tectonics"


def snapshot_folders(directory: Path, body_id: str) -> list:
    root = tectonics_directory(directory, body_id)
    if not root.is_dir():
        return []
    found = [
        path
        for path in root.iterdir()
        if path.is_dir() and sh.services.snapshots.is_snapshot_id(path.name, body_id)
    ]
    return sorted(found, key=lambda path: sh.services.snapshots.years_of(path.name))


def tectonic_folders(directory: Path, body_id: str) -> list:
    temp = tectonics_directory(directory, body_id) / TEMP
    snapshots = snapshot_folders(directory, body_id)
    return snapshots + [temp] if temp.is_dir() or not snapshots else snapshots


def working_folder(directory: Path, body_id: str) -> Path:
    return tectonic_folders(directory, body_id)[-1]


def chosen_folder(directory: Path, body_id: str) -> Path:
    chosen = sh.services.snapshots.chosen_snapshot()
    if chosen is None or not sh.services.snapshots.is_snapshot_id(chosen, body_id):
        return working_folder(directory, body_id)
    folder = tectonics_directory(directory, body_id) / chosen
    return folder if folder.is_dir() else working_folder(directory, body_id)


def changed_land(directory: Path, body_id: str, entry: dict) -> str | None:
    found = tectonic_folders(directory, body_id)
    if len(found) > 1:
        return None
    generated = plate_source(directory, body_id, found[0])[0] / "plates.json"
    if not generated.is_file():
        return None
    return sh.services.terrain.newer_land(directory, body_id, entry, generated)


def crust_folder(directory: Path, body_id: str) -> tuple:
    built = reconstruction(directory, body_id)
    if built is None or sh.services.previews.moment_of(body_id):
        preview = sh.services.previews.folder(directory, body_id, "tectonics") / TEMP
        return preview / "crust", True
    return built / "crust", False


def frames_folder(directory: Path, body_id: str) -> Path:
    preview = sh.services.previews.folder(directory, body_id, "tectonics") / TEMP
    if reconstruction(directory, body_id) is None and (preview / "reconstructed").is_dir():
        return preview
    return working_folder(directory, body_id)


def frame_times(folder: Path) -> list:
    return sorted(
        int(path.name[len("plates_") : -len("Ma.geojson")])
        for path in (folder / "reconstructed").glob("plates_*Ma.geojson")
        if path.name[len("plates_") : -len("Ma.geojson")].isdigit()
    )


def frames(directory: Path, body_id: str) -> dict:
    latest = frames_folder(directory, body_id)
    preview = latest.parent.name == sh.services.previews.FOLDER
    listed, offset = [], 0.0
    for folder in reversed([latest] if preview else tectonic_folders(directory, body_id)):
        times = frame_times(folder)
        duration = reconstructed_duration(folder) if times else None
        listed.append(
            {"phase": folder.name, "duration": duration, "offset": offset, "times": times}
        )
        offset += duration or 0.0
    return {
        "phase": latest.name,
        "times": frame_times(latest),
        "preview": preview,
        "phases": listed[::-1],
    }


def frame_at(folder: Path, time: int, layer: str) -> Path:
    path = orogen.phase.snapshot(folder, layer, time)
    if not path.is_file():
        orogen.reconstruction.frame(folder, float(time))
    return path


def merged_continents(path: Path, radius_m: float) -> str:
    return _merged(path, path.stat().st_mtime_ns, math.degrees(MERGE_DISTANCE_M / radius_m))


@functools.lru_cache(maxsize=64)
def _merged(path: Path, modified: int, distance: float) -> str:
    land = orogen.phase.merged_land(path, distance)
    features = [] if land.is_empty else [{"type": "Feature", "properties": {}, "geometry": land.__geo_interface__}]
    return json.dumps({"type": "FeatureCollection", "features": features})


def reconstructed_duration(folder: Path) -> float:
    record = folder / "gplates" / "tectonics.json"
    return float(json.loads(record.read_text(encoding="utf-8"))["duration"])


def remove_latest_folder(directory: Path, body_id: str) -> Path:
    found = tectonic_folders(directory, body_id)
    if len(found) < 2:
        raise sh.core.exceptions.MapProjectError(
            str(found[-1]),
            "the first snapshot cannot be removed; regenerate or redraw its plates instead",
        )
    timeline = built_timeline(found[-2])
    removed = found[-1].with_name(found[-1].name + ".removed")
    if removed.exists():
        shutil.rmtree(removed)
    found[-1].rename(removed)
    sh.logger.info("%s: removed %s, kept as %s", body_id, found[-1].name, removed.name)
    sh.services.cartography.set_body_settings(directory, body_id, "tectonics", timeline)
    sh.logger.info(
        "%s: tectonics.duration is %g and drawn %d again, as %s was built",
        body_id,
        timeline["duration"],
        timeline["drawn"],
        found[-2].name,
    )
    return removed


def built_timeline(folder: Path) -> dict:
    built = json.loads(
        (folder / "gplates" / "tectonics.json").read_text(encoding="utf-8")
    )
    duration = float(built["duration"])
    return {
        "duration": int(duration) if duration.is_integer() else duration,
        "drawn": int(built.get("drawn", 0)),
    }


def wells_of(entry: dict) -> list:
    return [
        (well["lon"], well["lat"], 1 if well["kind"] == "up" else -1)
        for well in entry.get("wells", [])
    ]


def reconstructed(folder: Path) -> bool:
    return (folder / "reconstructed" / "plates_0Ma.geojson").is_file() and (
        folder / "next" / "plates.geojson"
    ).is_file()


def latest_reconstruction(directory: Path, body_id: str) -> Path | None:
    return next(
        (
            folder
            for folder in reversed(snapshot_folders(directory, body_id))
            if reconstructed(folder)
        ),
        None,
    )


def reconstruction(directory: Path, body_id: str) -> Path | None:
    if sh.services.previews.previewed("tectonics"):
        preview = tectonics_directory(directory, body_id) / TEMP
        return preview if reconstructed(preview) else None
    chosen = sh.services.snapshots.chosen_snapshot()
    if chosen is None or not sh.services.snapshots.is_snapshot_id(chosen, body_id):
        present = sh.services.snapshots.present_mark(directory, body_id)
        return present if present is not None and reconstructed(present) else None
    folder = sh.services.snapshots.marks_directory(directory, body_id) / chosen
    return folder if reconstructed(folder) else None


def moment_output(directory: Path, body_id: str) -> Path:
    return (
        sh.services.snapshots.marks_directory(directory, body_id)
        / sh.services.snapshots.current(directory, body_id)
        / "next"
        / "crust.npz"
    )


def plate_source(
    directory: Path, body_id: str, folder: Path | None = None
) -> tuple | None:
    folder = folder or working_folder(directory, body_id)
    if (folder / "plates.gpkg").is_file():
        return folder / "plates.gpkg", sh.services.tectonics.gpkg.read_layer
    if (folder / "seed" / "plates.geojson").is_file():
        return folder / "seed", seed_layer
    return None


def generation_needs(body_id: str) -> str | None:
    tectonics = sh.god.summons_companion(body_id, sh.models.Tectonics)
    if tectonics is None:
        return "a Tectonics companion on {}".format(body_id)
    body, missing = sh.god.summons(body_id), []
    for field in sh.utils.parent_fields(sh.models.Tectonics):
        for need in sh.utils.field_parent_needs(field):
            try:
                getattr(body, need)
            except sh.core.exceptions.MissingModelDataError as error:
                missing += [
                    name for name in error.details["missing"] if name not in missing
                ]
    return "{}'s {}".format(body_id, ", ".join(missing)) if missing else None


def planet_of(body_id: str, tectonics, settings: dict) -> dict:
    return {
        "radius": sh.god.summons(body_id).radius,
        "degree": tectonics.convection_degree,
        "plate_speed": sh.utils.units.convert(
            tectonics.plate_speed,
            sh.utils.units.VelocityUnit.M_S,
            sh.utils.units.VelocityUnit.MM_YR,
        ),
        "continental_fraction": tectonics.continental_fraction,
        "duration": float(settings["duration"]),
        "regime": tectonics.tectonic_regime,
    }


def given_motions(directory: Path, body_id: str, plates: dict) -> dict:
    needs = generation_needs(body_id)
    if needs:
        raise sh.core.exceptions.MapProjectError(
            str(directory),
            "plates are given motion from {}, which is missing".format(needs),
        )
    entry = sh.services.cartography.read_manifest(directory)["bodies"][body_id]
    settings = sh.services.cartography.placement(
        entry, "tectonics", sh.services.cartography.TECTONICS
    )
    tectonics = sh.god.summons_companion(body_id, sh.models.Tectonics)
    return orogen.plates.given_motion(
        planet_of(body_id, tectonics, settings),
        orogen.grid.Grid(float(settings["resolution"])),
        int(settings["seed"]),
        {plate_id: plate["polygons"] for plate_id, plate in plates.items()},
        wells_of(entry),
    )


def missing(directory: Path, body_id: str, entry: dict) -> str | None:
    found = plate_source(directory, body_id)
    if found is None or not any(f["geometry"] for f in found[1](found[0], "plates")):
        folder = working_folder(directory, body_id).relative_to(directory).as_posix()
        needs = generation_needs(body_id)
        if needs:
            return "no plates drawn in {}: draw them in QGIS, or add {} to generate them".format(
                folder, needs
            )
        return "no plates drawn in {}: generate them with `shamash map plates` or draw them in QGIS".format(
            folder
        )
    return None


def output(directory: Path, body_id: str) -> Path:
    return chosen_folder(directory, body_id) / "reconstructed" / "plates_0Ma.geojson"


class TectonicsService:

    def prepare(
        self, directory: Path, bodies: list | None = None, remove_beyond: bool = False
    ) -> list:
        manifest = sh.services.cartography.read_manifest(directory)
        prepared = []
        for body_id, entry in manifest["bodies"].items():
            if bodies is not None and body_id not in bodies:
                continue
            reason = missing(directory, body_id, entry)
            if reason:
                sh.logger.info("%s: %s, skipped", body_id, reason)
                continue
            source, read = plate_source(directory, body_id)
            timeline = sh.services.cartography.placement(
                entry, "tectonics", sh.services.cartography.TECTONICS
            )
            end = sh.services.snapshots.end_of(
                directory, body_id, float(timeline["duration"])
            )
            beyond = sh.services.snapshots.marks_after(directory, body_id, end)
            if beyond and not remove_beyond:
                raise sh.core.exceptions.MapProjectError(
                    str(sh.services.snapshots.marks_directory(directory, body_id)),
                    "holds {}, after the new present at {} years; remove them with "
                    "--remove-snapshots".format(
                        ", ".join(mark.name for mark in beyond), end
                    ),
                )
            self._prepare_body(directory, body_id, source, read, timeline)
            prepared.append((body_id, end))
        if not prepared:
            sh.logger.warning(
                "%s: no body has plates drawn in its tectonics/%s or latest snapshot; "
                "run `shamash map qgis` and <body>/qgis/build_project.py to create "
                "one, then draw the plates in it",
                directory,
                TEMP,
            )
        for body_id, end in prepared:
            folder = working_folder(directory, body_id)
            orogen.reconstruction.build(folder, overwrite=True, progress=moved)
            snapshot = sh.services.snapshots.settle(directory, body_id, folder, end)
            sh.services.snapshots.refresh_marks(
                directory, body_id, tectonics_directory(directory, body_id) / snapshot
            )
        return [body_id for body_id, _ in prepared]

    def extend(
        self, directory: Path, body_id: str, by: float, remove_beyond: bool = False
    ) -> list:
        latest = working_folder(directory, body_id)
        if latest.name == TEMP or not reconstructed(latest):
            raise sh.core.exceptions.MapProjectError(
                str(latest), "only a reconstructed latest snapshot moves the present"
            )
        if by > 0:
            if self.start_next(directory, body_id) is None:
                raise sh.core.exceptions.MapProjectError(
                    str(latest), "has no next/ to continue from; build Tectonics again"
                )
            timeline = {"duration": by, "drawn": 0}
        else:
            timeline = built_timeline(latest)
            timeline["duration"] += by
            if timeline["duration"] <= 0:
                raise sh.core.exceptions.MapProjectError(
                    str(latest),
                    "lasts {:g} Myr; the present moves back at most to its start".format(
                        timeline["duration"] - by
                    ),
                )
        sh.services.cartography.set_body_settings(
            directory, body_id, "tectonics", timeline
        )
        return self.prepare(directory, [body_id], remove_beyond)

    def generate(self, directory: Path, overwrite: bool = False) -> list:
        manifest = sh.services.cartography.read_manifest(directory)
        generated = []
        for body_id, entry in manifest["bodies"].items():
            tectonics = sh.god.summons_companion(body_id, sh.models.Tectonics)
            if tectonics is None:
                continue
            self._generate_body(directory, body_id, entry, tectonics, overwrite)
            generated.append(body_id)
        if not generated:
            sh.logger.warning(
                "%s: no body has a Tectonics entity in its world; add one with "
                "`shamash create Tectonics <body id> -w <world file>`",
                directory,
            )
        return generated

    def _generate_body(
        self, directory, body_id, entry, tectonics, overwrite, following=False
    ) -> None:
        found = snapshot_folders(directory, body_id)
        first = tectonics_directory(directory, body_id) / TEMP
        replaced = (
            found[0]
            if len(found) == 1 and not following and not first.exists()
            else None
        )
        if found and not following and not replaced:
            raise sh.core.exceptions.MapProjectError(
                str(found[-1]),
                "plates are generated for the first snapshot only, and snapshots exist",
            )
        settings = sh.services.cartography.placement(
            entry, "tectonics", sh.services.cartography.TECTONICS
        )
        if replaced:
            duration = built_timeline(replaced)["duration"]
            settings = {**settings, "duration": duration}
            start = sh.services.snapshots.start_again(
                directory, body_id, replaced, duration
            )
        folder = replaced or first
        drawn, seed = folder / "plates.gpkg", folder / "seed"
        carried = seed / "crust.npz"
        crust = carried.read_bytes() if carried.is_file() else None
        is_drawn = drawn.is_file() and any(
            f["geometry"]
            for f in sh.services.tectonics.gpkg.read_layer(drawn, "plates")
        )
        if (is_drawn or seed.exists()) and not overwrite:
            raise sh.core.exceptions.MapProjectError(
                str(folder),
                "the first snapshot is drawn or seeded already; pass --overwrite to replace "
                "it (a drawn plates.gpkg is kept as plates.gpkg.bak)",
            )
        planet = planet_of(body_id, tectonics, settings)
        if planet["regime"] != "mobile lid":
            sh.logger.warning(
                "%s has a %s: its lithosphere is one plate that does not move",
                body_id,
                planet["regime"],
            )
        grid = orogen.grid.Grid(float(settings["resolution"]))
        crs = sh.services.CartographyService().crs(body_id, "geographic")
        fitted = (
            sh.services.cartography.placement(
                entry, "terrain", sh.services.cartography.TERRAIN
            )["continents"]
            != sh.services.terrain.RECONSTRUCTED
        )
        if fitted:
            if wells_of(entry):
                sh.logger.warning(
                    "%s: the convection wells in map.yml are left out; plates fitted "
                    "to drawn continents place their own",
                    body_id,
                )
            result = orogen.fitting.fit(
                planet,
                grid,
                int(settings["seed"]),
                sh.services.terrain.drawn_continents(directory, body_id),
            )
        else:
            result = orogen.plates.generate(
                planet, grid, int(settings["seed"]), wells_of(entry)
            )
        if replaced:
            replaced.rename(first)
            sh.services.snapshots.set_age(directory, body_id, start)
            sh.services.cartography.set_body_settings(
                directory, body_id, "tectonics", {"duration": duration}
            )
            drawn, seed = first / "plates.gpkg", first / "seed"
            carried = seed / "crust.npz"
        if drawn.is_file():
            if is_drawn:
                shutil.move(drawn, drawn.with_name("plates.gpkg.bak"))
            else:
                drawn.unlink()
        if seed.exists():
            shutil.rmtree(seed)
        seed.mkdir(parents=True)
        if crust is not None:
            carried.write_bytes(crust)
        (seed / "plates.json").write_text(json.dumps(planet) + "\n", encoding="utf-8")
        orogen.plates.write(
            result,
            seed,
            tectonics_directory(directory, body_id) / "convection",
            grid,
            crs,
        )
        summary = orogen.plates.summary(result)
        sh.logger.info(
            "%s: %d plates (%d large, the largest %.0f%% of the surface), %d "
            "continents on %.0f%% of it, convection degree %d, %.0f mm/yr on "
            "average (%.0f asked, %d plates held to the largest turn), each "
            "plate's motion as its direction, speed and spin; draw them into QGIS "
            "with `shamash map qgis` and <body>/qgis/build_project.py",
            body_id,
            summary["plates"],
            summary["big_plates"],
            100 * summary["largest_share"],
            summary["continents"],
            100 * summary["continental_share"],
            planet["degree"],
            summary["mean_speed"],
            planet["plate_speed"],
            summary["capped"],
        )
        if fitted and settings["drawn"] == orogen.reconstruction.DRAWN_AT_END:
            sh.logger.info(
                "%s: the plates are fitted to the drawn continents%s; the drawing is "
                "the land at the end of the snapshot (tectonics.drawn 1), and the "
                "plates are turned back from it",
                body_id,
                ", which break up" if result["breakup"] else "",
            )
        elif fitted:
            sh.logger.info(
                "%s: the plates are fitted to the drawn continents%s; the drawing is "
                "the land at the start of the first snapshot, so terrain.continents "
                "is set to 0 and Terrain builds on the land where the plates carry it",
                body_id,
                ", which break up" if result["breakup"] else "",
            )
            sh.services.cartography.set_body_settings(
                directory,
                body_id,
                "terrain",
                {"continents": sh.services.terrain.RECONSTRUCTED},
            )

    def next_snapshot(self, directory: Path) -> list:
        manifest = sh.services.cartography.read_manifest(directory)
        started = []
        for body_id in manifest["bodies"]:
            following = self.start_next(directory, body_id)
            if following is not None:
                started.append(following)
        if not started:
            raise sh.core.exceptions.MapProjectError(
                str(directory),
                "no body's latest snapshot is reconstructed without a {} beside it; "
                "run `shamash map tectonics` first".format(TEMP),
            )
        return started

    def start_next(self, directory: Path, body_id: str) -> Path | None:
        latest = working_folder(directory, body_id)
        present = latest / "next"
        if latest.name == TEMP or not (present / "plates.geojson").is_file():
            return None
        following = latest.with_name(TEMP)
        following.mkdir()
        shutil.copytree(present, following / "seed")
        carry_motion(latest, following / "seed" / "plates.geojson")
        sh.logger.info("%s: started %s from %s", body_id, following, present)
        entry = sh.services.cartography.read_manifest(directory)["bodies"][body_id]
        timeline = sh.services.cartography.placement(
            entry, "tectonics", sh.services.cartography.TECTONICS
        )
        if timeline["drawn"] == orogen.reconstruction.DRAWN_AT_END:
            sh.logger.info(
                "%s: the new snapshot starts where the last one ended, so "
                "tectonics.drawn is set to 0",
                body_id,
            )
            sh.services.cartography.set_body_settings(
                directory, body_id, "tectonics", {"drawn": 0}
            )
        return following

    def generate_body(
        self,
        directory: Path,
        body_id: str,
        overwrite: bool = False,
        following: bool = False,
    ) -> None:
        needs = generation_needs(body_id)
        if needs:
            raise sh.core.exceptions.MapProjectError(
                str(directory),
                "plates are generated from {}, which is missing".format(needs),
            )
        entry = sh.services.cartography.read_manifest(directory)["bodies"][body_id]
        tectonics = sh.god.summons_companion(body_id, sh.models.Tectonics)
        self._generate_body(directory, body_id, entry, tectonics, overwrite, following)

    def _prepare_body(self, directory, body_id, gpkg, read, timeline) -> None:
        body = sh.god.summons(body_id)
        name = body.name or body_id
        plates = plate_ids(gpkg, read(gpkg, "plates"))
        duration = float(timeline["duration"])
        motions = plate_motions(
            gpkg, plates, legacy_arrows(gpkg, read), body.radius, duration
        )
        continents = [f for f in read(gpkg, "continents") if f["geometry"] is not None]

        out = gpkg.parent / "gplates"
        out.mkdir(parents=True, exist_ok=True)
        rotations, summary = [], []
        for plate_id, plate in sorted(plates.items()):
            pole, angle = motions.get(plate_id, (None, 0.0))
            pole_lat, pole_lon = (
                (90.0, 0.0)
                if pole is None
                else tuple(map(math.degrees, plate_kinematics.latitude_longitude(pole)))
            )
            comment = "!{}".format(plate["name"] or plate_id)
            rotations.append(
                "{} 0.0 {:.6f} {:.6f} 0.0 000 {}".format(
                    plate_id, pole_lat, pole_lon, comment
                )
            )
            rotations.append(
                "{} {} {:.6f} {:.6f} {:.6f} 000 {}".format(
                    plate_id,
                    duration,
                    pole_lat,
                    pole_lon,
                    -math.degrees(angle),
                    comment,
                )
            )
            speed = body.radius * angle / (duration * 1e6)
            summary.append(
                {
                    "plate_id": plate_id,
                    "name": plate["name"],
                    "pole": {"lat": pole_lat, "lon": pole_lon},
                    "angle": math.degrees(angle),
                    "rate": math.degrees(angle) / duration,
                    "max_speed_mm_per_year": speed * 1000,
                }
            )
            sh.logger.info(
                "%s plate %d %s: %.1f deg about (%.1f, %.1f) over %g Myr, "
                "up to %.0f mm/yr",
                name,
                plate_id,
                plate["name"] or "",
                math.degrees(angle),
                pole_lat,
                pole_lon,
                duration,
                speed * 1000,
            )

        _write(out / "rotations.rot", "\n".join(rotations) + "\n")
        _write(
            out / "plates.geojson",
            _collection(
                (
                    {
                        "PLATEID1": plate_id,
                        "NAME": plate["name"],
                        "FIDS": plate["fids"],
                    },
                    plate["polygons"],
                )
                for plate_id, plate in sorted(plates.items())
            ),
        )
        _write(
            out / "continents.geojson",
            _collection(
                (
                    {
                        "NAME": f["properties"].get("name"),
                        "PLATEID1": f["properties"].get("plate_id"),
                    },
                    _on_sphere(f["geometry"]),
                )
                for f in continents
            ),
        )
        _write(
            out / "tectonics.json",
            json.dumps(
                {
                    "shamash_core": sh.__version__,
                    "body": body_id,
                    "name": name,
                    "radius": body.radius,
                    "duration": duration,
                    "step": float(timeline["step"]),
                    "resolution": float(timeline["resolution"]),
                    "polar_limit": POLAR_LIMIT,
                    "drawn": int(timeline["drawn"]),
                    "reconstructed": "../reconstructed",
                    "next": "../next",
                    "plates": summary,
                },
                indent=2,
            )
            + "\n",
        )


def seed_layer(seed: Path, name: str) -> list:
    columns = {
        "PLATEID1": "plate_id",
        "NAME": "name",
        **{key: key for key in orogen.motion.KEYS},
    }
    features = json.loads((seed / (name + ".geojson")).read_text(encoding="utf-8"))[
        "features"
    ]
    return [
        {
            "fid": fid,
            "geometry": feature["geometry"],
            "properties": {
                columns[key]: value
                for key, value in feature["properties"].items()
                if key in columns
            },
        }
        for fid, feature in enumerate(features, 1)
    ]


def plate_ids(path: Path, features: list) -> dict:
    taken = {
        f["properties"].get("plate_id")
        for f in features
        if f["properties"].get("plate_id") is not None
    }
    if 0 in taken:
        raise sh.core.exceptions.PlateDrawingError(
            str(path),
            "plates: plate_id 0 is the fixed reference every plate moves "
            "against; give the plate another id or leave it empty",
        )
    plates, next_id = {}, FIRST_PLATE_ID
    for feature in features:
        if feature["geometry"] is None:
            continue
        plate_id = feature["properties"].get("plate_id")
        if plate_id is None:
            while next_id in taken:
                next_id += 1
            plate_id, next_id = next_id, next_id + 1
        name = feature["properties"].get("name")
        plate = plates.setdefault(
            int(plate_id), {"name": name, "polygons": [], "fids": [], "motion": {}}
        )
        plate["name"] = plate["name"] or name
        plate["polygons"] += _on_sphere(feature["geometry"])
        plate["fids"].append(feature["fid"])
        given = {key: feature["properties"].get(key) for key in orogen.motion.KEYS}
        if any(value is not None for value in given.values()):
            plate["motion"][feature["fid"]] = given
    if not plates:
        raise sh.core.exceptions.PlateDrawingError(
            str(path), "plates: nothing drawn yet"
        )
    return plates


def legacy_arrows(source: Path, read) -> list:
    if source.is_dir():
        if not (source / "motion.geojson").is_file():
            return []
    elif not sh.services.tectonics.gpkg.has_layer(source, "motion"):
        return []
    return [f for f in read(source, "motion") if f["geometry"] is not None]


def plate_motions(
    path: Path, plates: dict, arrows: list, radius: float, duration: float
) -> dict:
    motions, problems = {}, []
    for plate_id, plate in plates.items():
        try:
            given = _given_motion(plate)
        except ValueError as error:
            problems.append("plate {}: {}".format(_plate(plates, plate_id), error))
            continue
        if given is not None:
            motions[plate_id] = orogen.motion.omega(*given, plate_centre(plate), radius)
    converted = {}
    for plate_id, (pole, angle) in _arrow_motions(plates, arrows, problems).items():
        if plate_id in motions or plates[plate_id]["motion"]:
            continue
        omega = numpy.zeros(3) if pole is None else numpy.array(pole) * angle / duration
        motions[plate_id] = omega
        converted[plate_id] = orogen.motion.attributes(
            omega, plate_centre(plates[plate_id]), radius
        )
    if problems:
        raise sh.core.exceptions.PlateDrawingError(
            str(path),
            "{} problem(s) in the drawing:\n  ".format(len(problems))
            + "\n  ".join(problems),
        )
    if arrows:
        sh.logger.warning(
            "%s: the motion layer's arrows are no longer read; plates carry their "
            "motion as direction, speed and spin%s",
            path,
            (
                " ({} arrow(s) turned into those attributes)".format(len(converted))
                if converted
                else ""
            ),
        )
    if converted:
        _store_motion(path, plates, converted)
    return {
        plate_id: (
            omega / numpy.linalg.norm(omega),
            float(numpy.linalg.norm(omega)) * duration,
        )
        for plate_id, omega in motions.items()
        if numpy.linalg.norm(omega) > 0
    }


def motion_report(plates: dict) -> tuple:
    problems, still = [], []
    for plate_id, plate in plates.items():
        try:
            given = _given_motion(plate)
        except ValueError as error:
            problems.append("plate {}: {}".format(_plate(plates, plate_id), error))
            continue
        if given is None or given[1:] == (0.0, 0.0):
            still.append(plate_id)
    return problems, still


def _given_motion(plate: dict):
    given = list(plate["motion"].values())
    if not given:
        return None
    if any(other != given[0] for other in given[1:]):
        raise ValueError(
            "its features (fids {}) give different direction, speed or spin".format(
                ", ".join(map(str, plate["motion"]))
            )
        )
    direction, speed, spin = (given[0][key] for key in orogen.motion.KEYS)
    try:
        speed = 0.0 if speed is None else float(speed)
        spin = 0.0 if spin is None else float(spin)
        direction = None if direction is None else float(direction)
    except (TypeError, ValueError):
        raise ValueError("direction, speed and spin must be numbers") from None
    if speed < 0:
        raise ValueError("speed is {:g} mm/yr; it cannot be negative".format(speed))
    if speed > 0 and direction is None:
        raise ValueError("it moves at {:g} mm/yr but has no direction".format(speed))
    return direction or 0.0, speed, spin


def plate_centre(plate: dict):
    return orogen.motion.centre(plate["polygons"])


def _arrow_motions(plates: dict, features: list, problems: list) -> dict:
    motions, arrows = {}, {}
    for feature in features:
        try:
            plate_id, motion = _arrow(plates, feature)
        except ValueError as error:
            problems.append("motion fid {}: {}".format(feature["fid"], error))
            continue
        motions[plate_id] = motion
        arrows.setdefault(plate_id, []).append(feature["fid"])
    problems += [
        "motion fids {} both move plate {}; a plate takes one arrow".format(
            " and ".join(map(str, fids)), _plate(plates, plate_id)
        )
        for plate_id, fids in arrows.items()
        if len(fids) > 1
    ]
    return motions


def _store_motion(path: Path, plates: dict, converted: dict) -> None:
    if path.is_dir():
        seed = path / "plates.geojson"
        collection = json.loads(seed.read_text(encoding="utf-8"))
        for feature in collection["features"]:
            feature["properties"].update(
                converted.get(feature["properties"].get("PLATEID1"), {})
            )
        _write(seed, json.dumps(collection))
        return
    sh.services.tectonics.gpkg.write_values(
        path,
        "plates",
        {
            fid: values
            for plate_id, values in converted.items()
            for fid in plates[plate_id]["fids"]
        },
    )


def carry_motion(folder: Path, seed: Path) -> None:
    reconstructed = json.loads(
        (folder / "gplates" / "tectonics.json").read_text(encoding="utf-8")
    )
    duration, radius = reconstructed["duration"], reconstructed["radius"]
    spins = {
        plate["plate_id"]: orogen.motion.unit(
            plate["pole"]["lon"], plate["pole"]["lat"]
        )
        * math.radians(plate["angle"])
        / duration
        for plate in reconstructed["plates"]
    }
    collection = json.loads(seed.read_text(encoding="utf-8"))
    shapes = {}
    for feature in collection["features"]:
        shapes.setdefault(feature["properties"]["PLATEID1"], []).extend(
            _on_sphere(feature["geometry"])
        )
    carried = {
        plate_id: orogen.motion.attributes(
            spins[plate_id], orogen.motion.centre(polygons), radius
        )
        for plate_id, polygons in shapes.items()
        if plate_id in spins
    }
    for feature in collection["features"]:
        feature["properties"].update(carried.get(feature["properties"]["PLATEID1"], {}))
    _write(seed, json.dumps(collection))


def _arrow(plates: dict, feature: dict) -> tuple:
    line = feature["geometry"]
    if line["type"] != "LineString" or len(line["coordinates"]) < 2:
        raise ValueError("an arrow is a line of two or more points")
    (lon0, lat0), (lon1, lat1) = line["coordinates"][0], line["coordinates"][-1]
    plate_id = feature["properties"].get("plate_id")
    if plate_id is None:
        on = [
            pid
            for pid, plate in plates.items()
            if any(
                sh.services.tectonics.gpkg.contains(polygon, lon0 + turn, lat0)
                for polygon in plate["polygons"]
                for turn in (-360, 0, 360)
            )
        ]
        if len(on) != 1:
            raise ValueError(
                "its start ({:g}, {:g}) lies on {}; start it inside one plate, or "
                "set its plate_id".format(
                    lon0,
                    lat0,
                    (
                        "no plate"
                        if not on
                        else "plates " + ", ".join(_plate(plates, pid) for pid in on)
                    ),
                )
            )
        plate_id = on[0]
    if plate_id not in plates:
        raise ValueError("no plate has plate_id {}".format(plate_id))
    start = plate_kinematics.unit_vector(math.radians(lat0), math.radians(lon0))
    end = plate_kinematics.unit_vector(math.radians(lat1), math.radians(lon1))
    return plate_id, plate_kinematics.euler_pole_from_arc(start, end)


def _plate(plates: dict, plate_id: int) -> str:
    plate = plates[plate_id]
    return "{}{} (fid {})".format(
        plate_id,
        " " + plate["name"] if plate["name"] else "",
        ", ".join(map(str, plate["fids"])),
    )


def unwrapped(ring: list) -> list:
    out = [list(ring[0])]
    for (x1, _), (x2, y2) in zip(ring, ring[1:]):
        step = x2 - x1
        if not (abs(x1) == 180 and abs(x2) == 180):
            step = (step + 180) % 360 - 180
        out.append([out[-1][0] + step, y2])
    winding = out[-1][0] - out[0][0]
    if abs(winding) < 180:
        return out[:-1] + [list(out[0])]
    pole = math.copysign(90.0, sum(y for _, y in ring))
    return out + [[out[-1][0], pole], [out[0][0], pole], list(out[0])]


def _on_sphere(geometry: dict | None) -> list:
    return [
        [unwrapped(ring) for ring in polygon]
        for polygon in sh.services.tectonics.gpkg.polygons(geometry)
    ]


def densify(ring: list, step: float = DENSIFY_DEGREES) -> list:
    ring = [[x, max(-POLAR_LIMIT, min(POLAR_LIMIT, y))] for x, y in ring]
    out = []
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        pieces = max(1, math.ceil(math.hypot(x2 - x1, y2 - y1) / step))
        out += [
            [x1 + (x2 - x1) * i / pieces, y1 + (y2 - y1) * i / pieces]
            for i in range(pieces)
        ]
    return out + [ring[-1]]


def _collection(items) -> str:
    return json.dumps(
        {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": properties,
                    "geometry": {
                        "type": "MultiPolygon",
                        "coordinates": [
                            [densify(ring) for ring in polygon] for polygon in polygons
                        ],
                    },
                }
                for properties, polygons in items
            ],
        }
    )


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    sh.logger.info("Wrote %s", path)
