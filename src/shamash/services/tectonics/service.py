from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

from naturedynamics.geophysics import plate_kinematics
import orogen.grid
import orogen.plates
import orogen.reconstruction

import shamash as sh

FIRST_PLATE_ID = 101

DENSIFY_DEGREES = 1.0

POLAR_LIMIT = 89.99

LAYERS = ("plates", "motion", "continents")


PHASE = "phase-"


def tectonics_directory(directory: Path, body_id: str) -> Path:
    return directory / body_id / "tectonics"


def phases(directory: Path, body_id: str) -> list:
    root = tectonics_directory(directory, body_id)
    if (root / "plates.gpkg").is_file():
        raise sh.core.exceptions.MapProjectError(
            str(root / "plates.gpkg"),
            "plates are drawn per phase now; move it to {}".format(
                root / (PHASE + "1") / "plates.gpkg"
            ),
        )
    found = sorted(
        (int(path.name[len(PHASE) :]), path)
        for path in root.glob(PHASE + "*")
        if path.is_dir() and path.name[len(PHASE) :].isdigit()
    )
    return [path for _, path in found] or [root / (PHASE + "1")]


def reconstruction(directory: Path, body_id: str) -> Path | None:
    for phase in reversed(phases(directory, body_id)):
        if (phase / "reconstructed" / "plates_0Ma.geojson").is_file() and (
            phase / "next" / "plates.geojson"
        ).is_file():
            return phase
    return None


class TectonicsService:

    def prepare(self, directory: Path) -> list:
        manifest = sh.services.cartography.read_manifest(directory)
        prepared = []
        for body_id, entry in manifest["bodies"].items():
            latest = phases(directory, body_id)[-1]
            if (latest / "plates.gpkg").is_file():
                source, read = (
                    latest / "plates.gpkg",
                    sh.services.tectonics.gpkg.read_layer,
                )
            elif (latest / "seed" / "motion.geojson").is_file():
                source, read = latest / "seed", seed_layer
            else:
                continue
            if not any(f["geometry"] for f in read(source, "plates")):
                sh.logger.info("%s: no plates drawn in %s, skipped", body_id, source)
                continue
            timeline = sh.services.cartography.placement(
                entry, "tectonics", sh.services.cartography.TECTONICS
            )
            self._prepare_body(directory, body_id, source, read, timeline)
            prepared.append(body_id)
        if not prepared:
            sh.logger.warning(
                "%s: no body has plates drawn in its latest tectonics phase; run "
                "`shamash map qgis` and qgis/build_project.py to create one, then "
                "draw the plates in it",
                directory,
            )
        for body_id in prepared:
            orogen.reconstruction.build(phases(directory, body_id)[-1], overwrite=True)
        return prepared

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

    def _generate_body(self, directory, body_id, entry, tectonics, overwrite) -> None:
        found = phases(directory, body_id)
        if len(found) > 1:
            raise sh.core.exceptions.MapProjectError(
                str(found[-1]),
                "plates are generated for phase-1 only, and later phases exist",
            )
        first = found[0]
        drawn, seed = first / "plates.gpkg", first / "seed"
        is_drawn = drawn.is_file() and any(
            f["geometry"]
            for f in sh.services.tectonics.gpkg.read_layer(drawn, "plates")
        )
        if (is_drawn or seed.exists()) and not overwrite:
            raise sh.core.exceptions.MapProjectError(
                str(first),
                "phase-1 is drawn or seeded already; pass --overwrite to replace "
                "it (a drawn plates.gpkg is kept as plates.gpkg.bak)",
            )
        if drawn.is_file():
            if is_drawn:
                shutil.move(drawn, drawn.with_name("plates.gpkg.bak"))
            else:
                drawn.unlink()
        if seed.exists():
            shutil.rmtree(seed)
        settings = sh.services.cartography.placement(
            entry, "tectonics", sh.services.cartography.TECTONICS
        )
        planet = {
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
        if planet["regime"] != "mobile lid":
            sh.logger.warning(
                "%s has a %s: its lithosphere is one plate that does not move",
                body_id,
                planet["regime"],
            )
        seed.mkdir(parents=True)
        (seed / "plates.json").write_text(json.dumps(planet) + "\n", encoding="utf-8")
        grid = orogen.grid.Grid(float(settings["resolution"]))
        result = orogen.plates.generate(planet, grid, int(settings["seed"]))
        orogen.plates.write(
            result,
            seed,
            tectonics_directory(directory, body_id) / "convection",
            grid,
            sh.services.CartographyService().crs(body_id, "geographic"),
        )
        summary = orogen.plates.summary(result)
        sh.logger.info(
            "%s: %d plates (%d large, the largest %.0f%% of the surface), %d "
            "continents on %.0f%% of it, convection degree %d, %.0f mm/yr; %d "
            "arrows start at their plate's centre, the plate spinning about a "
            "pole inside itself; draw them into QGIS with `shamash map qgis` and "
            "qgis/build_project.py",
            body_id,
            summary["plates"],
            summary["big_plates"],
            100 * summary["largest_share"],
            summary["continents"],
            100 * summary["continental_share"],
            planet["degree"],
            planet["plate_speed"],
            summary["arrows_off_their_equator"],
        )

    def next_phase(self, directory: Path) -> list:
        manifest = sh.services.cartography.read_manifest(directory)
        started = []
        for body_id in manifest["bodies"]:
            latest = phases(directory, body_id)[-1]
            present = latest / "next"
            if not (present / "plates.geojson").is_file():
                continue
            following = latest.with_name(
                PHASE + str(int(latest.name[len(PHASE) :]) + 1)
            )
            following.mkdir()
            shutil.copytree(present, following / "seed")
            sh.logger.info("%s: started %s from %s", body_id, following, present)
            started.append(following)
        if not started:
            raise sh.core.exceptions.MapProjectError(
                str(directory),
                "no body's latest tectonics phase has been reconstructed; run "
                "`shamash map tectonics` first",
            )
        return started

    def _prepare_body(self, directory, body_id, gpkg, read, timeline) -> None:
        body = sh.god.summons(body_id)
        name = body.name or body_id
        plates = plate_ids(gpkg, read(gpkg, "plates"))
        motions = plate_motions(gpkg, plates, read(gpkg, "motion"))
        continents = [f for f in read(gpkg, "continents") if f["geometry"] is not None]
        duration = float(timeline["duration"])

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
                    {"NAME": f["properties"].get("name")},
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
                    "phase": gpkg.parent.name,
                    "polar_limit": POLAR_LIMIT,
                    "reconstructed": "../reconstructed",
                    "next": "../next",
                    "plates": summary,
                },
                indent=2,
            )
            + "\n",
        )


def seed_layer(seed: Path, name: str) -> list:
    columns = {"PLATEID1": "plate_id", "NAME": "name"}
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
            int(plate_id), {"name": name, "polygons": [], "fids": []}
        )
        plate["name"] = plate["name"] or name
        plate["polygons"] += _on_sphere(feature["geometry"])
        plate["fids"].append(feature["fid"])
    if not plates:
        raise sh.core.exceptions.PlateDrawingError(
            str(path), "plates: nothing drawn yet"
        )
    return plates


def plate_motions(path: Path, plates: dict, features: list) -> dict:
    motions, arrows, problems = {}, {}, []
    for feature in features:
        if feature["geometry"] is None:
            continue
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
    if problems:
        raise sh.core.exceptions.PlateDrawingError(
            str(path),
            "{} problem(s) in the drawing:\n  ".format(len(problems))
            + "\n  ".join(problems),
        )
    return motions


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
