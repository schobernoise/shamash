"""Reading one tectonics phase as shamash-core lays it out, the input of
every algorithm here:

    <phase>/gplates/tectonics.json         duration, step, the plates' rotations
    <phase>/reconstructed/<kind>_<t>Ma.geojson   plates and continents every step
    <phase>/next/plates.geojson            the present with gaps shared along ridges

Geometries are lon/lat shapely shapes within [-180, 180], keyed by plate id.
"""

import json
from pathlib import Path

from shapely.geometry import shape
from shapely.ops import unary_union


def settings(phase: Path) -> dict:
    return json.loads(
        (phase / "gplates" / "tectonics.json").read_text(encoding="utf-8")
    )


def plates(path: Path) -> dict:
    """{plate_id: geometry} of a GeoJSON of plates; a plate in several
    features (or parts) becomes one geometry."""
    found = {}
    for feature in json.loads(path.read_text(encoding="utf-8"))["features"]:
        found.setdefault(feature["properties"]["PLATEID1"], []).append(
            shape(feature["geometry"]).buffer(0)
        )
    return {plate_id: unary_union(parts) for plate_id, parts in found.items()}


def land(path: Path):
    """All continents of a GeoJSON as one geometry."""
    features = json.loads(path.read_text(encoding="utf-8"))["features"]
    return unary_union([shape(f["geometry"]).buffer(0) for f in features])


def snapshot(phase: Path, kind: str, t: float) -> Path:
    return phase / "reconstructed" / "{}_{:g}Ma.geojson".format(kind, round(t, 6))


def times(phase: Path) -> list:
    """Every snapshot time of the phase, oldest first."""
    found = [
        float(path.stem.split("_")[-1][:-2])
        for path in (phase / "reconstructed").glob("plates_*Ma.geojson")
    ]
    return sorted(found, reverse=True)
