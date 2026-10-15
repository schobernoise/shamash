"""Plate tectonics for a map project: from plates drawn in QGIS to the
input of a GPlates reconstruction.

The user draws, per body, in <id>/tectonics/plates.gpkg (created by the QGIS
script `shamash map qgis` writes):

- plates: polygons with an optional plate_id and a name. Together they
  should tile the globe; a plate across the antimeridian is one feature
  with two parts.
- motion: one line per moving plate, from where a point of the plate is at
  the start of the timeline to where it is at its end. A plate with no
  arrow stands still; plate_id may be left empty, the arrow's start point
  then says which plate it moves.
- continents: polygons of continental crust, carried by whichever plates
  they lie on (build_tectonics.py splits one that straddles a boundary).

`prepare` turns each arrow into a constant rotation about an Euler pole --
the great circle through the arrow's ends, the shortest way there -- and
writes <id>/tectonics/gplates/: rotations.rot (the GPlates PLATES4 rotation
format), plates.geojson and continents.geojson (lon/lat, densified to 1 deg
so GPlates' great-circle edges follow the lines as they were drawn in the
plane), tectonics.json, and build_tectonics.py, which runs under a Python
with pygplates and does the reconstruction. shamash never imports pygplates.

GPlates' time runs backwards, in Ma before the present. The drawing is the
state at `duration` Ma, the present (0 Ma) is where the arrows end, so a
plate's total rotation is identity at 0 Ma and the arrow's rotation
reversed at `duration` Ma; build_tectonics.py reverse-reconstructs the
drawing from `duration` Ma to present-day coordinates, as GPlates stores
features. Animating from `duration` to 0 in GPlates then moves the plates
forwards, along the arrows.
"""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

from naturedynamics.geophysics import plate_kinematics

import shamash as sh

#: Plate 0 is the fixed reference every rotation is relative to (GPlates'
#: anchor plate); ids from here up are handed to plates drawn without one.
FIRST_PLATE_ID = 101

#: Longest straight edge, degrees, before it is split for GPlates.
DENSIFY_DEGREES = 1.0

#: Highest latitude a vertex keeps. A vertex on a pole has no longitude, and
#: pygplates' DateLineWrapper turns a ring through one into its complement; a
#: drawn polar edge becomes a circle 0.01 deg (about 1 km) around the pole.
POLAR_LIMIT = 89.99

LAYERS = ("plates", "motion", "continents")

SCRIPT = "build_tectonics.py"


#: A body's phases are <id>/tectonics/phase-1, phase-2, ...: each one a
#: drawing, its GPlates input and its reconstruction, and the next one starts
#: from the previous one's present (`map next-phase`).
PHASE = "phase-"


def tectonics_directory(directory: Path, body_id: str) -> Path:
    return directory / body_id / "tectonics"


def phases(directory: Path, body_id: str) -> list:
    """A body's phase directories, first to latest; phase-1 even before it
    exists, since that is where the first drawing goes."""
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
    """The latest phase of a body that has been reconstructed (its present
    and its next/ both written), or None."""
    for phase in reversed(phases(directory, body_id)):
        if (phase / "reconstructed" / "plates_0Ma.geojson").is_file() and (
            phase / "next" / "plates.geojson"
        ).is_file():
            return phase
    return None


class TectonicsService:
    """Plate reconstructions of a map project's bodies."""

    def prepare(self, directory: Path, python: str | None = None) -> list:
        """Write the GPlates input of every body that has plates drawn, and
        return their ids; with `python` (one that has pygplates and shapely)
        also run each body's build_tectonics.py. A project with nothing drawn
        yet is a warning, not an error: setup.sh runs this on every project."""
        manifest = sh.services.cartography.read_manifest(directory)
        prepared = []
        for body_id, entry in manifest["bodies"].items():
            gpkg = phases(directory, body_id)[-1] / "plates.gpkg"
            if not gpkg.is_file():
                continue
            if not any(
                f["geometry"]
                for f in sh.services.tectonics.gpkg.read_layer(gpkg, "plates")
            ):
                sh.logger.info("%s: no plates drawn in %s, skipped", body_id, gpkg)
                continue
            timeline = sh.services.cartography.placement(
                entry, "tectonics", sh.services.cartography.TECTONICS
            )
            self._prepare_body(directory, body_id, gpkg, timeline)
            prepared.append(body_id)
        if not prepared:
            sh.logger.warning(
                "%s: no body has plates drawn in its latest tectonics phase; run "
                "`shamash map qgis` and qgis/build_project.py to create one, then "
                "draw the plates in it",
                directory,
            )
        for body_id in prepared:
            script = phases(directory, body_id)[-1] / "gplates" / SCRIPT
            if python:
                subprocess.run([python, str(script), "--overwrite"], check=True)
            else:
                sh.logger.info(
                    "Reconstruct with a Python that has pygplates (or set "
                    "GPLATES_PYTHON): python %s --overwrite",
                    script,
                )
        return prepared

    def next_phase(self, directory: Path) -> list:
        """Start the next phase of every body whose latest one has been
        reconstructed: its present (build_tectonics.py's next/) becomes the
        new phase's seed/, which qgis/build_project.py turns into its
        plates.gpkg. Returns the new phase directories; refuses a project
        where no body has a reconstruction to start from."""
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
                "`shamash map tectonics` with GPLATES_PYTHON set first",
            )
        return started

    def _prepare_body(self, directory, body_id, gpkg, timeline) -> None:
        body = sh.god.summons(body_id)
        name = body.name or body_id
        read = sh.services.tectonics.gpkg.read_layer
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
            # Fastest point of the plate: 90 deg from its pole, R * angle / time.
            speed = body.radius * angle / (duration * 1e6)  # m per year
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
        shutil.copyfile(sh.services.cartography.APPS / "gplates" / SCRIPT, out / SCRIPT)


def plate_ids(path: Path, features: list) -> dict:
    """{plate_id: {"name", "polygons", "fids"}}: features sharing a plate_id
    are parts of one plate; one without gets the next free id from
    FIRST_PLATE_ID, in fid order, so ids are stable while nothing is
    added before it."""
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
    """{plate_id: (pole unit vector or None, angle rad)} from the motion
    arrows: first vertex to last, along the great circle between them. Every
    arrow is checked before any is refused, so one run names every mistake."""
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
    """(plate_id, (pole, angle)) of one arrow; a ValueError says what is wrong."""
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
    """A plate as the user can find it in QGIS: its id, name and fids."""
    plate = plates[plate_id]
    return "{}{} (fid {})".format(
        plate_id,
        " " + plate["name"] if plate["name"] else "",
        ", ".join(map(str, plate["fids"])),
    )


def unwrapped(ring: list) -> list:
    """A ring as drawn in any of QGIS's views, in one continuous run of
    longitude: every step goes the short way round, so an edge drawn across
    the antimeridian in a view centred on 180 deg is 2 deg, not 358. A ring
    that winds once around a pole, drawn in a polar view, is closed through
    the pole on its side of the equator. An edge from -180 to 180 runs along
    the map's edge on purpose and is kept."""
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
    """A ring held to within POLAR_LIMIT of the poles, with every edge longer
    than `step` degrees split evenly in the lon/lat plane it was drawn in."""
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
