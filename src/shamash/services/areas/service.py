from __future__ import annotations

from pathlib import Path

import shamash as sh

AREA_LAYER = "areas"
GLOBAL = 0


def areas_path(directory: Path, body_id: str) -> Path:
    return directory / body_id / "areas.gpkg"


def area_features(directory: Path, body_id: str) -> list:
    path = areas_path(directory, body_id)
    if not path.is_file():
        return []
    return [
        {
            "fid": feature["fid"],
            "name": feature["properties"].get("name"),
            "polygons": sh.services.tectonics.gpkg.polygons(feature["geometry"]),
        }
        for feature in sh.services.tectonics.gpkg.read_layer(path, AREA_LAYER)
    ]


def area_polygons(directory: Path, body_id: str, fid: int) -> list | None:
    if fid == GLOBAL:
        return None
    path = areas_path(directory, body_id)
    features = area_features(directory, body_id)
    found = [feature for feature in features if feature["fid"] == fid]
    if not found:
        raise sh.core.exceptions.MapProjectError(
            str(path),
            "has no area fid {} (fids: {}); draw it in QGIS's areas layer or choose "
            "another".format(
                fid, ", ".join(str(f["fid"]) for f in features) or "none drawn"
            ),
        )
    if not found[0]["polygons"]:
        raise sh.core.exceptions.MapProjectError(
            str(path), "area fid {} has no polygon".format(fid)
        )
    return found[0]["polygons"]


def chosen_area(entry: dict, section: str, body_id: str, override=None) -> int:
    if override and body_id in override:
        return override[body_id]
    return int(
        sh.services.cartography.placement(
            entry, section, sh.services.cartography.PLACEMENTS[section]
        )["area"]
    )


def described(directory: Path, body_id: str, fid: int) -> str:
    if fid == GLOBAL:
        return "everywhere"
    name = next(
        (
            f["name"]
            for f in area_features(directory, body_id)
            if f["fid"] == fid and f["name"]
        ),
        None,
    )
    return "inside area fid {}{} of {}".format(
        fid,
        " ({})".format(name) if name else "",
        areas_path(directory, body_id),
    )


def without_area(settings: dict) -> dict:
    return {key: value for key, value in settings.items() if key != "area"}
