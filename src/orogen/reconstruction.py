"""Reconstruct one tectonics phase: the plates and continents drawn at
`duration` Ma, each plate turned about its Euler pole at a constant rate
until the present (0 Ma), where its arrow ends.

Its input is what `shamash map tectonics` writes into <phase>/gplates/:
tectonics.json (duration, step, every plate's pole and total angle),
plates.geojson and continents.geojson (lon/lat, densified to 1 deg). It
splits each continent along the plates it lies on, resolves the slivers of
imperfect snapping, and writes:

- <phase>/reconstructed/{plates,continents}_<t>Ma.geojson every `step` Myr
  from `duration` to 0 Ma, which shamash-core brings back into QGIS and
  Inkscape. The 0 Ma pair is also the plates in present-day coordinates, as
  GPlates keeps features, so GPlates opens them beside rotations.rot.
- <phase>/next/{plates,continents}.geojson: the 0 Ma state as the drawing of
  a next phase (`ridges.next_state`).

Overlap and gap are reported as a percentage of the surface, for the drawing
too: plates that should tile the globe show 0% of each there, and a large
overlap is an edge read the wrong way round (one wider than 180 deg).
"""

import json
import sys
from pathlib import Path

from shapely.geometry import MultiPolygon, mapping, shape
from shapely.ops import unary_union

from orogen import phase, ridges, rotation, tiling


def build(directory: Path, overwrite: bool = False) -> None:
    inputs = directory / "gplates"
    settings = phase.settings(directory)
    duration, step = settings["duration"], settings["step"]
    polar_limit = settings["polar_limit"]
    out = (inputs / settings["reconstructed"]).resolve()
    if out.is_dir() and any(out.iterdir()) and not overwrite:
        raise RuntimeError(
            "would overwrite {}; pass --overwrite, or delete it".format(out)
        )
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*_*Ma.geojson"):
        old.unlink()

    drawn = [
        (
            item["properties"]["PLATEID1"],
            item["properties"].get("NAME"),
            rotation.folded(shape(item["geometry"]).buffer(0)),
            item["properties"].get("FIDS", []),
        )
        for item in read(inputs / "plates.geojson")
    ]
    drawn, sliver_overlap, sliver_gap = tiling.without_slivers(drawn, polar_limit)
    plates = [
        ((plate_id, name), rotation.pieces(geometry))
        for plate_id, name, geometry, _ in drawn
    ]
    continents = [
        (key, rotation.pieces(MultiPolygon(polygons)))
        for key, polygons in split_continents(
            [(plate_id, geometry) for plate_id, _, geometry, _ in drawn],
            read(inputs / "continents.geojson"),
        )
    ]
    poles = {
        plate["plate_id"]: (plate["pole"]["lat"], plate["pole"]["lon"], plate["angle"])
        for plate in settings["plates"]
    }

    for t in times(duration, step):
        for kind, features in (("plates", plates), ("continents", continents)):
            write_geojson(
                phase.snapshot(directory, kind, t),
                snapshot(features, poles, duration, t).items(),
            )
    print("wrote", out)

    print(
        "slivers along shared edges resolved: {:.2%} of the surface where plates "
        "overlapped, {:.2%} where none reached".format(sliver_overlap, sliver_gap)
    )
    tiling.report(
        "as drawn ({:g} Ma)".format(duration),
        snapshot(plates, poles, duration, duration),
    )
    problems = tiling.drawing_problems(drawn, polar_limit)
    for line in problems[: tiling.LISTED]:
        print("  " + line)
    if len(problems) > tiling.LISTED:
        print("  ... and {} smaller ones".format(len(problems) - tiling.LISTED))
    present_plates = snapshot(plates, poles, duration, 0.0)
    present_continents = snapshot(continents, poles, duration, 0.0)
    tiling.report("at 0 Ma", present_plates)
    following = (inputs / settings["next"]).resolve()
    following.mkdir(parents=True, exist_ok=True)
    grown, merged, seafloor = ridges.next_state(
        present_plates, present_continents, polar_limit
    )
    print(
        "new seafloor shared out along mid-ocean ridges for the next phase: "
        "{:.2%} of the surface".format(seafloor)
    )
    write_geojson(following / "plates.geojson", grown.items())
    write_geojson(following / "continents.geojson", merged)
    print("wrote", following)
    print(
        "open in GPlates (File > Save Project keeps it as a .gproj):\n"
        '  gplates -f "{}" -f "{}" -f "{}"'.format(
            (inputs / "rotations.rot").resolve(),
            phase.snapshot(directory, "plates", 0.0).resolve(),
            phase.snapshot(directory, "continents", 0.0).resolve(),
        )
    )


def snapshot(features, poles, duration, t) -> dict:
    """{(plate_id, name): polygons} of features, ((plate_id, name), pieces)
    pairs as drawn at `duration` Ma, turned to t Ma; plate 0 and plates
    without a pole stand still."""
    found = {}
    for (plate_id, name), drawn_pieces in features:
        lat, lon, angle = poles.get(plate_id, (90.0, 0.0, 0.0))
        turn = rotation.matrix(lat, lon, angle * (duration - t) / duration)
        found.setdefault((plate_id, name), []).extend(
            rotation.rotated(
                drawn_pieces, turn, "plate {} at {:g} Ma".format(plate_id, t)
            )
        )
    return {key: polygons for key, polygons in found.items() if polygons}


def read(path: Path) -> list:
    return json.loads(path.read_text(encoding="utf-8"))["features"]


def split_continents(plates: list, continents: list) -> list:
    """((plate_id, name), polygons) per piece of a continent on a plate,
    carried by that plate; whatever lies on no plate stays fixed (plate 0),
    with a warning."""
    out, stranded = [], 0
    everywhere = unary_union([geometry for _, geometry in plates])
    for item in continents:
        # buffer(0) mends self-touching rings
        land = rotation.folded(shape(item["geometry"]).buffer(0))
        name = item["properties"].get("NAME")
        for plate_id, plate in plates:
            pieces = tiling.parts(land.intersection(plate))
            if pieces:
                out.append(((plate_id, name), pieces))
        rest = tiling.parts(land.difference(everywhere))
        if rest:
            stranded += len(rest)
            out.append(((0, name), rest))
    if stranded:
        print(
            "warning: {} continent part(s) lie on no plate and stay fixed; "
            "make the plates tile the globe".format(stranded),
            file=sys.stderr,
        )
    return out


def times(duration, step) -> list:
    """duration, duration - step, ..., 0 Ma."""
    values, t = [], duration
    while t > 1e-9:
        values.append(t)
        t -= step
    return values + [0.0]


def write_geojson(path: Path, pieces) -> None:
    """pieces: ((plate_id, name), polygons) pairs, one feature each."""
    features = [
        {
            "type": "Feature",
            "properties": {"PLATEID1": plate_id, "NAME": name},
            "geometry": mapping(MultiPolygon(polygons)),
        }
        for (plate_id, name), polygons in pieces
    ]
    path.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}),
        encoding="utf-8",
    )
