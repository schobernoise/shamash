from __future__ import annotations

import json
import re
from pathlib import Path

import orogen.reconstruction
import orogen.texture
import orogen.tiling

import shamash as sh

INTENTS = ("land", "plates", "texture")
FIELDS = {
    "land": ("name",),
    "plates": ("plate_id", "name", "direction", "speed", "spin"),
}
TARGET_LAYERS = {"land": "continents", "plates": "plates"}
GEOPACKAGE = ".gpkg"
GEOJSON = (".geojson", ".json")
IMAGES = (".png", ".tif", ".tiff", ".jpg", ".jpeg")
WGS84_NAMES = (
    "urn:ogc:def:crs:OGC:1.3:CRS84",
    "urn:ogc:def:crs:OGC::CRS84",
    "urn:ogc:def:crs:EPSG::4326",
    "EPSG:4326",
)
NOTICED_CHANGE = 1e-6
TECTONICS_SECONDS_AT_ONE_DEGREE = 43
GRATICULE_DEGREES = 10


def layers(path: Path, body_id: str) -> list:
    if _is_image(path):
        return [{"name": path.stem, "kind": "image", "fields": [], "count": 1}]
    if _is_geojson(path):
        features = _geojson(path, body_id)
        return [
            {
                "name": path.stem,
                "kind": ", ".join(
                    sorted({f["geometry"]["type"] for f in features if f["geometry"]})
                ),
                "fields": sorted({key for f in features for key in f["properties"]}),
                "count": len(features),
            }
        ]
    _require_geopackage(path)
    return sh.services.tectonics.gpkg.layers(path)


def default_layer(path: Path, intent: str) -> str | None:
    if intent == "texture":
        return None
    return path.stem if _is_geojson(path) else TARGET_LAYERS[intent]


def report(
    directory: Path,
    body_id: str,
    intent: str,
    path: Path,
    layer: str,
    continents_layer: str | None = None,
    fields: dict | None = None,
) -> dict:
    return _prepared(directory, body_id, intent, path, layer, continents_layer, fields)[
        0
    ]


def place(
    directory: Path,
    body_id: str,
    intent: str,
    path: Path,
    layer: str,
    continents_layer: str | None = None,
    fields: dict | None = None,
    build: bool = False,
    duration: float | None = None,
    give_motion: bool = False,
) -> dict:
    found, features, continents = _prepared(
        directory, body_id, intent, path, layer, continents_layer, fields
    )
    if intent == "texture":
        return _placed_texture(directory, body_id, path, found)
    crs = sh.services.CartographyService().crs(body_id, "geographic")
    following = bool(sh.services.tectonics.snapshot_folders(directory, body_id))
    if duration is not None:
        _new_snapshot(directory, body_id, duration, following)
    if intent == "land":
        if found["needs_tectonics"] and not build and duration is None:
            raise sh.core.exceptions.MapProjectError(
                str(directory), build_question(body_id, found["seconds"])
            )
        target = sh.services.terrain.continents_path(directory, body_id)
        _write(
            target,
            (("continents", "MULTIPOLYGON", sh.services.cartography.NAMED),),
            {"continents": features},
            crs,
        )
        sh.services.cartography.set_body_settings(
            directory, body_id, "terrain", {"continents": 1}
        )
        if duration is not None:
            sh.services.TectonicsService().generate_body(
                directory, body_id, overwrite=True, following=following
            )
            found["generated"] = True
        elif (
            found["needs_tectonics"]
            and sh.services.tectonics.plate_source(directory, body_id) is None
        ):
            sh.services.TectonicsService().generate_body(directory, body_id)
            found["generated"] = True
    else:
        if found["problems"]:
            raise sh.core.exceptions.PlateDrawingError(
                str(path),
                "{} problem(s) in the drawing:\n  ".format(len(found["problems"]))
                + "\n  ".join(found["problems"]),
            )
        folder = _plates_folder(directory, body_id)
        if not folder.is_dir():
            if sh.services.tectonics.snapshot_folders(directory, body_id):
                sh.services.TectonicsService().start_next(directory, body_id)
            folder.mkdir(parents=True, exist_ok=True)
        target = folder / "plates.gpkg"
        if give_motion:
            features = _moved(directory, body_id, path, features, found)
        _write(
            target,
            sh.services.cartography.PLATE_LAYERS,
            {"plates": features, "continents": continents},
            crs,
        )
    found["placed"] = target.relative_to(directory).as_posix()
    sh.logger.info("%s: placed %s's %s as %s", body_id, path.name, layer, target)
    return found


def _moved(directory: Path, body_id: str, path: Path, features: list, found: dict) -> list:
    plates = sh.services.tectonics.plate_ids(path, features)
    still = sh.services.tectonics.motion_report(plates)[1]
    given = sh.services.tectonics.given_motions(
        directory, body_id, {plate_id: plates[plate_id] for plate_id in still}
    )
    by_fid = {fid: given[p] for p in given for fid in plates[p]["fids"]}
    found["moved"] = sorted(given)
    sh.logger.info(
        "%s: plates %s given motion from %s's Tectonics%s",
        body_id,
        ", ".join(map(str, found["moved"])) or "none",
        body_id,
        (
            "; still standing: {}".format(
                ", ".join(map(str, sorted(set(still) - set(given))))
            )
            if set(still) - set(given)
            else ""
        ),
    )
    return [
        dict(f, properties={**f["properties"], **by_fid.get(f["fid"], {})})
        for f in features
    ]


def _new_snapshot(directory: Path, body_id: str, duration: float, following: bool) -> None:
    if following and not _plates_folder(directory, body_id).is_dir():
        if sh.services.TectonicsService().start_next(directory, body_id) is None:
            raise sh.core.exceptions.MapProjectError(
                str(directory),
                "{}'s latest snapshot is not reconstructed; build Tectonics first".format(
                    body_id
                ),
            )
    sh.services.cartography.set_body_settings(
        directory,
        body_id,
        "tectonics",
        {"duration": duration, "drawn": orogen.reconstruction.DRAWN_AT_END},
    )
    sh.logger.info(
        "%s: the drawing is the land at the end of a new snapshot %g Myr long "
        "(tectonics.drawn 1)",
        body_id,
        duration,
    )


def _placed_texture(directory: Path, body_id: str, path: Path, found: dict) -> dict:
    if found["problem"]:
        raise sh.core.exceptions.MapProjectError(str(path), found["problem"])
    target = sh.services.texture.output(directory, body_id)
    for kept in (target, target.with_name("texture.json")):
        if kept.exists():
            kept.replace(kept.with_name(kept.name + ".bak"))
    orogen.texture.imported(path, found["size"][0], target.parent)
    sh.services.CartographyService().refresh(directory)
    found["placed"] = target.relative_to(directory).as_posix()
    sh.logger.info("%s: placed %s as %s", body_id, path.name, target)
    return found


def repairs(found: dict) -> list:
    lines = []
    for change in found.get("repaired", []):
        where = "{} fid {}".format(change["layer"], change["fid"])
        if change["change"] == -1.0:
            lines.append("{}: nothing left after repair, left out".format(where))
        elif change["reason"]:
            lines.append(
                "{}: repaired ({}), area {:+.4%}".format(
                    where, change["reason"], change["change"]
                )
            )
        else:
            lines.append(
                "{}: needles cleaned, area {:+.4%}".format(where, change["change"])
            )
    return lines


def describe(found: dict) -> list:
    if found["intent"] == "texture":
        return _texture_lines(found)
    lines = [
        "{}, layer {}: {} features as {}".format(
            found["file"], found["layer"], found["features"], found["intent"]
        )
    ]
    if found["intent"] == "land":
        expected = (
            "no Tectonics to compare with"
            if found["continental_fraction"] is None
            else "Tectonics' continental_fraction is {:.0%}".format(
                found["continental_fraction"]
            )
        )
        lines.append(
            "land on {:.1%} of the surface; {}".format(found["land_share"], expected)
        )
        if found["needs_tectonics"]:
            lines.append("no tectonic snapshot yet: Terrain needs one")
    else:
        lines.append(
            "{} plates, {} continents".format(found["plates"], found["continents"])
        )
        lines.append(
            "slivers along shared edges resolved: {:.2%} of the surface where plates "
            "overlapped, {:.2%} where none reached".format(
                found["sliver_overlap"], found["sliver_gap"]
            )
        )
        lines.append(
            "the plates overlap on {:.2%} of the surface and leave {:.2%} uncovered".format(
                found["overlap"], found["gap"]
            )
        )
        lines += ["  " + problem for problem in found["problems_of_tiling"]]
        if found["still"]:
            lines.append(
                "standing still: plates {}".format(", ".join(map(str, found["still"])))
            )
        lines += found["problems"]
        if found["starts_next"]:
            lines.append("temp/ is started from the latest snapshot first")
    lines.append(
        "places {}{}".format(
            found["target"], ", the old one kept as .bak" if found["replaces"] else ""
        )
    )
    return lines


def _texture_lines(found: dict) -> list:
    image = found["image"]
    return [
        "{}: a {} image, {} × {} pixels ({})".format(
            found["file"],
            image["format"],
            image["width"],
            image["height"],
            image["mode"],
        ),
        (
            "refused: it {}".format(found["problem"])
            if found["problem"]
            else "resampled to {} × {}, the body's width".format(*found["size"])
        ),
        "places {}{}".format(
            found["target"], ", the old one kept as .bak" if found["replaces"] else ""
        ),
    ]


def build_question(body_id: str, seconds: int) -> str:
    return (
        "{} has no tectonic snapshot yet, and Terrain needs one. Placing the land also "
        "generates plates and builds Tectonics (about {} s).".format(
            sh.god.summons(body_id).name or body_id, seconds
        )
    )


def skeleton(body_id: str, target: Path) -> Path:
    named = sh.services.cartography.NAMED
    file_layers = sh.services.cartography.PLATE_LAYERS + (
        ("graticule", "MULTILINESTRING", named),
        ("antimeridian", "MULTILINESTRING", named),
    )
    gpkg = sh.services.tectonics.gpkg
    gpkg.create(
        target, file_layers, sh.services.CartographyService().crs(body_id, "geographic")
    )
    for lon in range(-180 + GRATICULE_DEGREES, 180, GRATICULE_DEGREES):
        _line(target, "graticule", [[lon, -90], [lon, 90]], _degrees(lon, "E", "W"))
    for lat in range(-90 + GRATICULE_DEGREES, 90, GRATICULE_DEGREES):
        _line(target, "graticule", [[-180, lat], [180, lat]], _degrees(lat, "N", "S"))
    gpkg.insert(
        target,
        "antimeridian",
        {
            "type": "MultiLineString",
            "coordinates": [[[-180, -90], [-180, 90]], [[180, -90], [180, 90]]],
        },
        {"name": "±180°"},
    )
    return target


def _line(path: Path, layer: str, points: list, name: str) -> None:
    sh.services.tectonics.gpkg.insert(
        path,
        layer,
        {"type": "MultiLineString", "coordinates": [points]},
        {"name": name},
    )


def _degrees(value: int, positive: str, negative: str) -> str:
    return "{}°{}".format(
        abs(value), "" if value == 0 else positive if value > 0 else negative
    )


def _prepared(
    directory, body_id, intent, path, layer, continents_layer, fields
) -> tuple:
    if intent not in INTENTS:
        raise ValueError(
            "import takes {}, not {!r}".format(" or ".join(INTENTS), intent)
        )
    if intent == "texture":
        return _texture_found(directory, body_id, path), [], []
    features, repairs = _repaired(
        _read(path, layer, TARGET_LAYERS[intent], body_id), layer
    )
    features = _mapped(path, features, intent, fields)
    found = {
        "body": body_id,
        "intent": intent,
        "file": path.name,
        "layer": layer,
        "features": len(features),
        "repaired": repairs,
        "generated": False,
    }
    continents = []
    if intent == "land":
        tectonics = sh.god.summons_companion(body_id, sh.models.Tectonics)
        target = sh.services.terrain.continents_path(directory, body_id)
        found.update(
            land_share=orogen.tiling.land_share([f["geometry"] for f in features]),
            continental_fraction=tectonics.continental_fraction if tectonics else None,
            needs_tectonics=not sh.services.tectonics.snapshot_folders(
                directory, body_id
            ),
            seconds=_tectonics_seconds(directory, body_id),
        )
    else:
        plates = sh.services.tectonics.plate_ids(path, features)
        problems, still = sh.services.tectonics.motion_report(plates)
        if continents_layer:
            continents, more = _repaired(
                _read(path, continents_layer, "continents", body_id), continents_layer
            )
            continents = _mapped(path, continents, "land", None)
            repairs += more
        target = _plates_folder(directory, body_id) / "plates.gpkg"
        found.update(
            _tiling(
                [
                    (plate_id, plate["name"], plate["polygons"], plate["fids"])
                    for plate_id, plate in sorted(plates.items())
                ],
                sh.services.tectonics.POLAR_LIMIT,
            ),
            plates=len(plates),
            still=sorted(still),
            problems=problems,
            continents=len(continents),
            starts_next=not _plates_folder(directory, body_id).is_dir()
            and bool(sh.services.tectonics.snapshot_folders(directory, body_id)),
        )
    found["target"] = target.relative_to(directory).as_posix()
    found["replaces"] = target.is_file()
    return found, features, continents


def _texture_found(directory: Path, body_id: str, path: Path) -> dict:
    try:
        image = orogen.texture.image_report(path)
    except ValueError as error:
        raise sh.core.exceptions.MapProjectError(
            str(path), "is no image that can be read ({})".format(error)
        ) from error
    width = sh.services.cartography.read_manifest(directory)["bodies"][body_id]["width"]
    target = sh.services.texture.output(directory, body_id)
    return {
        "body": body_id,
        "intent": "texture",
        "file": path.name,
        "layer": None,
        "image": image,
        "problem": orogen.texture.image_problem(image),
        "size": [width, width // 2],
        "generated": False,
        "target": target.relative_to(directory).as_posix(),
        "replaces": target.is_file(),
    }


def _tiling(plates: list, polar_limit) -> dict:
    found = orogen.reconstruction.drawn_report(plates, polar_limit)
    found["problems_of_tiling"] = found.pop("problems")
    return found


def _read(path: Path, layer: str, target: str, body_id: str) -> list:
    if _is_geojson(path):
        features = _geojson(path, body_id)
    else:
        _require_geopackage(path)
        features = sh.services.tectonics.gpkg.read_unrepaired(path, layer)
    drawn = [f for f in features if f["geometry"] is not None]
    sh.services.tectonics.gpkg.require_drawable(path, target, drawn)
    return drawn


def _repaired(features: list, layer: str) -> tuple:
    kept, changes = [], []
    for feature in features:
        geometry, reason, change = orogen.reconstruction.repaired(feature["geometry"])
        if not geometry["coordinates"]:
            change = -1.0
        if reason or abs(change) > NOTICED_CHANGE:
            changes.append(
                {
                    "layer": layer,
                    "fid": feature["fid"],
                    "reason": reason,
                    "change": change,
                }
            )
        if geometry["coordinates"]:
            kept.append(dict(feature, geometry=geometry))
    return kept, changes


def _mapped(path: Path, features: list, intent: str, fields: dict | None) -> list:
    allowed = FIELDS[intent]
    fields = dict(fields or {})
    unknown = sorted(set(fields) - set(allowed))
    if unknown:
        raise ValueError(
            "a {} import maps {}, not {}".format(
                intent, ", ".join(allowed), ", ".join(unknown)
            )
        )
    present = {key for f in features for key in f["properties"]}
    absent = sorted(column for column in fields.values() if column not in present)
    if absent:
        raise sh.core.exceptions.MapProjectError(
            str(path), "has no column {}".format(", ".join(map(repr, absent)))
        )
    chosen = {target: fields.get(target, target) for target in allowed}
    mapped = [
        dict(f, properties={t: f["properties"].get(c) for t, c in chosen.items()})
        for f in features
    ]
    if intent == "plates":
        _require_whole_ids(path, mapped)
    return mapped


def _require_whole_ids(path: Path, features: list) -> None:
    wrong = []
    for feature in features:
        value = feature["properties"]["plate_id"]
        if value is None:
            continue
        try:
            whole = float(value) == int(float(value))
        except (TypeError, ValueError):
            whole = False
        if not whole:
            wrong.append(feature["fid"])
            continue
        feature["properties"]["plate_id"] = int(float(value))
    if wrong:
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "plate_id must be a whole number; fids {} are not".format(
                ", ".join(map(str, wrong))
            ),
        )


def _geojson(path: Path, body_id: str) -> list:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise sh.core.exceptions.MapProjectError(
            str(path), "not GeoJSON ({})".format(error)
        ) from error
    if not isinstance(data, dict) or data.get("type") != "FeatureCollection":
        raise sh.core.exceptions.MapProjectError(
            str(path), "must be a GeoJSON FeatureCollection"
        )
    name = ((data.get("crs") or {}).get("properties") or {}).get("name")
    body_crs = re.match(
        r'\w+\["([^"]+)"', sh.services.CartographyService().crs(body_id, "geographic")
    ).group(1)
    if "crs" in data and name not in WGS84_NAMES + (body_crs,):
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "has the CRS {!r}; {}".format(
                name, sh.services.tectonics.gpkg.DRAWINGS_CRS
            ),
        )
    features = data.get("features") or []
    if any(not isinstance(f, dict) or f.get("type") != "Feature" for f in features):
        raise sh.core.exceptions.MapProjectError(
            str(path), "holds an item that is no Feature"
        )
    return [
        {
            "fid": fid,
            "geometry": f.get("geometry"),
            "properties": f.get("properties") or {},
        }
        for fid, f in enumerate(features, 1)
    ]


def _write(path: Path, file_layers: tuple, features: dict, crs: str) -> None:
    if path.exists():
        path.replace(path.with_name(path.name + ".bak"))
    gpkg = sh.services.tectonics.gpkg
    gpkg.create(path, file_layers, crs)
    for layer, _, columns in file_layers:
        names = [name for name, _ in columns]
        for feature in features.get(layer, []):
            gpkg.insert(
                path,
                layer,
                feature["geometry"],
                {name: feature["properties"].get(name) for name in names},
            )


def _plates_folder(directory: Path, body_id: str) -> Path:
    return (
        sh.services.tectonics.tectonics_directory(directory, body_id)
        / sh.services.tectonics.TEMP
    )


def _tectonics_seconds(directory: Path, body_id: str) -> int:
    entry = sh.services.cartography.read_manifest(directory)["bodies"][body_id]
    settings = sh.services.cartography.placement(
        entry, "tectonics", sh.services.cartography.TECTONICS
    )
    return round(TECTONICS_SECONDS_AT_ONE_DEGREE / float(settings["resolution"]) ** 2)


def _is_image(path: Path) -> bool:
    return path.suffix.lower() in IMAGES


def _is_geojson(path: Path) -> bool:
    return path.suffix.lower() in GEOJSON


def _require_geopackage(path: Path) -> None:
    if path.suffix.lower() != GEOPACKAGE:
        raise sh.core.exceptions.MapProjectError(
            str(path), "is neither a GeoPackage (.gpkg) nor GeoJSON (.geojson, .json)"
        )
