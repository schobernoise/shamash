import json
from pathlib import Path

from shapely.geometry import shape
from shapely.ops import unary_union


def settings(phase: Path) -> dict:
    return json.loads(
        (phase / "gplates" / "tectonics.json").read_text(encoding="utf-8")
    )


def plates(path: Path) -> dict:
    found = {}
    for feature in json.loads(path.read_text(encoding="utf-8"))["features"]:
        found.setdefault(feature["properties"]["PLATEID1"], []).append(
            shape(feature["geometry"]).buffer(0)
        )
    return {plate_id: unary_union(parts) for plate_id, parts in found.items()}


def land(path: Path):
    features = json.loads(path.read_text(encoding="utf-8"))["features"]
    return unary_union([shape(f["geometry"]).buffer(0) for f in features])


def snapshot(phase: Path, kind: str, t: float) -> Path:
    return phase / "reconstructed" / "{}_{:g}Ma.geojson".format(kind, round(t, 6))


def times(phase: Path) -> list:
    found = [
        float(path.stem.split("_")[-1][:-2])
        for path in (phase / "reconstructed").glob("plates_*Ma.geojson")
    ]
    return sorted(found, reverse=True)
