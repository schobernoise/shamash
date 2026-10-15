"""Reconstruct one body's plates with pygplates.

Written by `shamash map tectonics` into <id>/tectonics/gplates/, next to the
tectonics.json, rotations.rot, plates.geojson and continents.geojson it reads;
runs under any Python that has pygplates and shapely (`pip install
pygplates shapely`; pygplates 1.0 has wheels up to Python 3.13), never
shamash's:

    python build_tectonics.py [--overwrite]

It splits each continent along the plates it lies on -- with shapely, in
the lon/lat plane it was drawn in, because pygplates' own partitioner turns
a split polygon into polylines -- turns the drawing -- the state at `duration` Ma --
into present-day coordinates, and writes:

- plates.gpml, continents.gpml: the features as GPlates stores them, to
  open beside rotations.rot (the command is printed at the end);
- ../reconstructed/{plates,continents}_<t>Ma.geojson every `step` Myr from
  `duration` to 0 Ma, which `shamash map qgis`/`map grid` bring back into
  QGIS and Inkscape. 0 Ma is the present: where the arrows end.

Coordinates are the body's own latitude and longitude in degrees; GeoJSON
labels them WGS 84 because it can label nothing else.
"""

import json
import sys
from pathlib import Path

import pygplates
from shapely.geometry import MultiPolygon, Polygon, shape

HERE = Path(__file__).resolve().parent


#: Continent fragments smaller than this (square degrees) are slivers of a
#: boundary drawn slightly off, not land.
SLIVER = 1e-6


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))["features"]


def feature(name, plate_id, polygons):
    """A pygplates feature holding one polygon geometry per part; only the
    exterior ring of each is kept, as GPlates draws holes as separate
    features anyway."""
    out = pygplates.Feature()
    if name:
        out.set_name(name)
    out.set_reconstruction_plate_id(plate_id)
    out.set_geometry(
        [
            pygplates.PolygonOnSphere(
                [(lat, lon) for lon, lat in polygon.exterior.coords]
            )
            for polygon in polygons
        ]
    )
    return out


def parts(geometry):
    """The polygons of whatever an intersection returned, slivers dropped."""
    if geometry.is_empty:
        return []
    if isinstance(geometry, Polygon):
        candidates = [geometry]
    else:
        candidates = [
            g for g in getattr(geometry, "geoms", []) if isinstance(g, Polygon)
        ]
    return [p for p in candidates if p.area > SLIVER]


def split_continents(plates, continents):
    """Continent features, one per (continent, plate) piece, carried by that
    plate; whatever lies on no plate stays fixed (plate 0), with a warning."""
    out, stranded = [], 0
    for item in continents:
        land = shape(item["geometry"]).buffer(0)  # buffer(0) mends self-touching rings
        name = item["properties"].get("NAME")
        for plate_id, plate in plates:
            pieces = parts(land.intersection(plate))
            if pieces:
                out.append(feature(name, plate_id, pieces))
        rest = parts(
            land.difference(MultiPolygon([p for _, g in plates for p in parts(g)]))
        )
        if rest:
            stranded += len(rest)
            out.append(feature(name, 0, rest))
    if stranded:
        print(
            "warning: {} continent part(s) lie on no plate and stay fixed; "
            "make the plates tile the globe".format(stranded),
            file=sys.stderr,
        )
    return out


def times(duration, step):
    """duration, duration - step, ..., 0 Ma."""
    values, t = [], duration
    while t > 1e-9:
        values.append(t)
        t -= step
    return values + [0.0]


def label(t):
    return "{:g}Ma".format(round(t, 6))


def build(overwrite):
    settings = json.loads((HERE / "tectonics.json").read_text(encoding="utf-8"))
    duration, step = settings["duration"], settings["step"]
    out = (HERE / settings["reconstructed"]).resolve()
    if out.is_dir() and any(out.iterdir()) and not overwrite:
        raise RuntimeError(
            "would overwrite {}; pass --overwrite, or delete it".format(out)
        )
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*_*Ma.geojson"):
        old.unlink()

    rotations = pygplates.RotationModel(str(HERE / "rotations.rot"))
    drawn = [
        (
            item["properties"]["PLATEID1"],
            item["properties"].get("NAME"),
            shape(item["geometry"]).buffer(0),
        )
        for item in read(HERE / "plates.geojson")
    ]
    plates = pygplates.FeatureCollection(
        [feature(name, plate_id, parts(geometry)) for plate_id, name, geometry in drawn]
    )
    continents = pygplates.FeatureCollection(
        split_continents(
            [(plate_id, geometry) for plate_id, _, geometry in drawn],
            read(HERE / "continents.geojson"),
        )
    )
    # Everything above is the drawing, i.e. the state at `duration` Ma;
    # GPlates keeps features in present-day coordinates.
    for collection in (plates, continents):
        pygplates.reverse_reconstruct(collection, rotations, duration)
    plates.write(str(HERE / "plates.gpml"))
    continents.write(str(HERE / "continents.gpml"))

    for t in times(duration, step):
        for kind, collection in (("plates", plates), ("continents", continents)):
            target = out / "{}_{}.geojson".format(kind, label(t))
            pygplates.reconstruct(collection, rotations, str(target), t)
    print("wrote", out)
    print(
        "open in GPlates (File > Save Project keeps it as a .gproj):\n"
        '  gplates -f "{}" -f "{}" -f "{}"'.format(
            HERE / "rotations.rot", HERE / "plates.gpml", HERE / "continents.gpml"
        )
    )


if __name__ == "__main__":
    build("--overwrite" in sys.argv[1:])
