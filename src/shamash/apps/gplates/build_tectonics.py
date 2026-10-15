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
- ../next/{plates,continents}.geojson: the 0 Ma state as the drawing of a
  next phase (`shamash map next-phase`). Rigid plates overlap where they
  converged and leave gaps where they diverged: an overlap goes to the plate
  carrying more continent, as oceanic crust is what subducts; a gap is new
  seafloor, shared between the plates around it along a mid-ocean ridge
  equidistant from them; continents that collided are merged, one feature
  per landmass. Overlap and gap are reported as a percentage of the
  surface, for the drawing too: plates that should tile the globe show 0%
  of each there, and a large overlap is an edge read the wrong way round
  (one wider than 180 deg).

Coordinates are the body's own latitude and longitude in degrees; GeoJSON
labels them WGS 84 because it can label nothing else.
"""

import json
import math
import sys
from pathlib import Path

import numpy
import pygplates
import shapely
from shapely.affinity import translate
from shapely.geometry import MultiPoint, MultiPolygon, Polygon, box, mapping, shape
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent

WORLD = box(-180, -90, 180, 90)

#: Central meridians to wrap about: pygplates' DateLineWrapper turns a ring
#: with an edge on its cut into its complement, so each polygon is wrapped
#: about whichever of these lies furthest from all its vertices.
MERIDIANS = (0.5, 1.3, 2.9, 4.7, 7.1)

#: The whole sphere in the plane of longitude and sine of latitude.
SPHERE = 720.0

#: Overlaps and gaps in a drawing smaller than this fraction of the surface
#: are not listed one by one (about 51 000 km2 on an Earth-sized world).
NOTICEABLE = 1e-4

#: How many of them are printed, largest first.
LISTED = 10

#: An overlap or gap is a sliver of imperfect snapping, resolved without
#: asking, when it is under this share of the smallest plate it touches. On
#: the first real drawing every one of 205 slivers was 4% or less, and the
#: two real mistakes (a plate drawn twice, a small plate drawn inside a big
#: one) were 98% and 99%.
SLIVER_SHARE = 0.1

#: Spacing, degrees, of the points along a gap's edge from which its new
#: seafloor is shared out between the plates around it.
RIDGE_SAMPLING = 0.5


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
        # buffer(0) mends self-touching rings
        land = folded(shape(item["geometry"]).buffer(0))
        name = item["properties"].get("NAME")
        for plate_id, plate in plates:
            pieces = parts(land.intersection(plate))
            if pieces:
                out.append(feature(name, plate_id, pieces))
        rest = parts(land.difference(unary_union([geometry for _, geometry in plates])))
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


def lonlat(polygon):
    """A PolygonOnSphere as shapely polygons inside [-180, 180] x [-90, 90]."""
    lons = [point.to_lat_lon()[1] for point in polygon.get_exterior_ring_points()]
    meridian = max(
        MERIDIANS, key=lambda m: min(abs((lon - m) % 360 - 180) for lon in lons)
    )
    wrapped = unary_union(
        [
            Polygon(
                [
                    (p.get_longitude(), p.get_latitude())
                    for p in ring.get_exterior_points()
                ]
            ).buffer(0)
            for ring in pygplates.DateLineWrapper(meridian).wrap(polygon)
        ]
    )
    return parts(folded(wrapped))


def folded(geometry):
    """A lon/lat shape folded into [-180, 180]: what lies beyond the
    antimeridian, as a ring unwrapped across it does, moves 360 deg back."""
    return unary_union(
        [translate(geometry, 360 * k).intersection(WORLD) for k in (-1, 0, 1)]
    )


def snapshot(collection, rotations, t):
    """{(plate_id, name): polygons} of a collection reconstructed to t Ma."""
    reconstructed, out = [], {}
    pygplates.reconstruct(collection, rotations, reconstructed, t)
    for item in reconstructed:
        feature = item.get_feature()
        key = (feature.get_reconstruction_plate_id(), feature.get_name() or None)
        out.setdefault(key, []).extend(lonlat(item.get_reconstructed_geometry()))
    return {key: polygons for key, polygons in out.items() if polygons}


def write_geojson(path, pieces):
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


def surface_fraction(geometry):
    """Area on the sphere, as a fraction of it: lon/lat polygons measured in
    Lambert's cylindrical equal-area plane (longitude, sine of latitude)."""
    plane = shapely.transform(
        geometry,
        lambda xy: numpy.column_stack([xy[:, 0], numpy.sin(numpy.radians(xy[:, 1]))]),
    )
    return plane.area / SPHERE


def tiling(plates):
    """(overlap, gap) of the plates, as fractions of the surface."""
    unions = [unary_union(polygons) for polygons in plates.values()]
    covered = surface_fraction(unary_union(unions))
    return max(0.0, sum(map(surface_fraction, unions)) - covered), max(0.0, 1 - covered)


def report(when, plates):
    overlap, gap = tiling(plates)
    print(
        "{} the plates overlap on {:.2%} of the surface and leave {:.2%} "
        "uncovered".format(when, overlap, gap)
    )


def plate_label(plate_id, name, fids):
    """A plate as the user finds it in QGIS: id, name and fids."""
    return "{}{} (fid {})".format(
        plate_id, " " + name if name else "", ", ".join(map(str, fids))
    )


def drawn_world(polar_limit):
    """Where plates are drawn: densify held them within the polar limit."""
    return box(-180, -polar_limit, 180, polar_limit)


def without_slivers(drawn, polar_limit):
    """The drawing with the slivers along its shared edges resolved, and how
    much of the surface that moved: (drawn, overlap, gap). An overlap sliver
    stays with the plate of lower id; a gap sliver joins the neighbour it
    shares the longest border with. Anything larger is left as drawn."""
    shapes = {plate_id: shape for plate_id, _, shape, _ in drawn}
    size = {plate_id: surface_fraction(shape) for plate_id, shape in shapes.items()}
    overlap = gap = 0.0
    ids = sorted(shapes)
    for i, a in enumerate(ids):
        for b in ids[i + 1 :]:
            for piece in parts(shapes[a].intersection(shapes[b])):
                if surface_fraction(piece) < SLIVER_SHARE * min(size[a], size[b]):
                    shapes[b] = shapes[b].difference(piece)
                    overlap += surface_fraction(piece)
    edges = {plate_id: shape.buffer(1e-9) for plate_id, shape in shapes.items()}
    uncovered = drawn_world(polar_limit).difference(unary_union(list(shapes.values())))
    for piece in parts(uncovered):
        border = {
            plate_id: piece.boundary.intersection(edge).length
            for plate_id, edge in edges.items()
        }
        touching = [plate_id for plate_id, length in border.items() if length > 0]
        if touching and surface_fraction(piece) < SLIVER_SHARE * min(
            size[plate_id] for plate_id in touching
        ):
            neighbour = max(touching, key=border.get)
            shapes[neighbour] = shapes[neighbour].union(piece)
            gap += surface_fraction(piece)
    cleaned = [
        (plate_id, name, shapes[plate_id], fids) for plate_id, name, _, fids in drawn
    ]
    return cleaned, overlap, gap


def drawing_problems(drawn, polar_limit):
    """Every noticeable overlap and gap between the drawn plates, largest
    first, located and naming the plates' ids and QGIS fids."""
    found = []
    for i, (a, name_a, shape_a, fids_a) in enumerate(drawn):
        for b, name_b, shape_b, fids_b in drawn[i + 1 :]:
            overlap = shape_a.intersection(shape_b)
            if surface_fraction(overlap) > NOTICEABLE:
                found.append(
                    (
                        overlap,
                        "overlap: plates {} and {}".format(
                            plate_label(a, name_a, fids_a),
                            plate_label(b, name_b, fids_b),
                        ),
                    )
                )
    gaps = parts(
        drawn_world(polar_limit).difference(
            unary_union([shape for _, _, shape, _ in drawn])
        )
    )
    found += [
        (gap, "gap: no plate") for gap in gaps if surface_fraction(gap) > NOTICEABLE
    ]
    found.sort(key=lambda item: -surface_fraction(item[0]))
    return [
        "{:.2%} {}, around ({:.0f}, {:.0f})".format(
            surface_fraction(where),
            what,
            where.representative_point().x,
            where.representative_point().y,
        )
        for where, what in found
    ]


def next_state(plates, continents, polar_limit):
    """The present as the drawing of a next phase: (plates, continents,
    seafloor). Plates are made disjoint, the one carrying more continent
    keeping an overlap, as oceanic crust is what subducts, and grown over the
    gaps between them (`ridged`); continents that touch are merged into one
    landmass each, under the name of their largest part. seafloor is the
    share of the surface the gaps covered."""
    land = unary_union([p for polygons in continents.values() for p in polygons])
    whole = {key: unary_union(polygons) for key, polygons in plates.items()}
    order = sorted(
        whole,
        key=lambda key: (-surface_fraction(whole[key].intersection(land)), key[0]),
    )
    disjoint, taken = {}, Polygon()
    for key in order:
        own = whole[key].difference(taken)
        if parts(own):
            disjoint[key] = own
        taken = taken.union(whole[key])
    grown, seafloor = ridged(disjoint, polar_limit)
    landmasses = [
        (
            (
                None,
                max(
                    continents,
                    key=lambda key: surface_fraction(
                        unary_union(continents[key]).intersection(piece)
                    ),
                )[1],
            ),
            [piece],
        )
        for piece in parts(land)
    ]
    return grown, landmasses, seafloor


def ridged(plates, polar_limit):
    """Plates grown over the gaps between them, as diverging plates grow:
    a gap is new seafloor, shared between the plates around it along the line
    equidistant from them -- the mid-ocean ridge. Returns ({key: polygons},
    the share of the surface the gaps covered). Distances are taken in the
    lon/lat plane, so a ridge near a pole is skewed towards it, and a gap cut
    by the antimeridian is shared out on each side separately."""
    shapes = dict(plates)
    edges = {key: shape.buffer(1e-9) for key, shape in shapes.items()}
    uncovered = drawn_world(polar_limit).difference(unary_union(list(shapes.values())))
    seafloor = 0.0
    for gap in parts(uncovered):
        seeds = {}
        for key, edge in edges.items():
            border = gap.boundary.intersection(edge)
            for line in getattr(border, "geoms", [border]):
                if line.geom_type != "LineString" or line.length == 0:
                    continue
                count = max(2, math.ceil(line.length / RIDGE_SAMPLING) + 1)
                for i in range(count):
                    point = line.interpolate(i / (count - 1), normalized=True)
                    seeds.setdefault((round(point.x, 9), round(point.y, 9)), key)
        owners = set(seeds.values())
        if not owners:
            continue
        if len(owners) == 1:
            shares = {owners.pop(): gap}
        else:
            cells = shapely.voronoi_polygons(
                MultiPoint(list(seeds)), extend_to=gap, ordered=True
            ).geoms
            shares = {}
            for cell, key in zip(cells, seeds.values()):
                shares.setdefault(key, []).append(cell)
            shares = {
                key: unary_union(cells).intersection(gap)
                for key, cells in shares.items()
            }
        for key, share in shares.items():
            shapes[key] = shapes[key].union(share)
        seafloor += surface_fraction(gap)
    return {
        key: parts(shape) for key, shape in shapes.items() if parts(shape)
    }, seafloor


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
            folded(shape(item["geometry"]).buffer(0)),
            item["properties"].get("FIDS", []),
        )
        for item in read(HERE / "plates.geojson")
    ]
    drawn, sliver_overlap, sliver_gap = without_slivers(drawn, settings["polar_limit"])
    plates = pygplates.FeatureCollection(
        [
            feature(name, plate_id, parts(geometry))
            for plate_id, name, geometry, _ in drawn
        ]
    )
    continents = pygplates.FeatureCollection(
        split_continents(
            [(plate_id, geometry) for plate_id, _, geometry, _ in drawn],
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
            present = snapshot(collection, rotations, t)
            write_geojson(out / "{}_{}.geojson".format(kind, label(t)), present.items())
    print("wrote", out)

    print(
        "slivers along shared edges resolved: {:.2%} of the surface where plates "
        "overlapped, {:.2%} where none reached".format(sliver_overlap, sliver_gap)
    )
    report("as drawn ({:g} Ma)".format(duration), snapshot(plates, rotations, duration))
    problems = drawing_problems(drawn, settings["polar_limit"])
    for line in problems[:LISTED]:
        print("  " + line)
    if len(problems) > LISTED:
        print("  ... and {} smaller ones".format(len(problems) - LISTED))
    present_plates = snapshot(plates, rotations, 0.0)
    present_continents = snapshot(continents, rotations, 0.0)
    report("at 0 Ma", present_plates)
    following = (HERE / settings["next"]).resolve()
    following.mkdir(parents=True, exist_ok=True)
    grown, merged, seafloor = next_state(
        present_plates, present_continents, settings["polar_limit"]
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
            HERE / "rotations.rot", HERE / "plates.gpml", HERE / "continents.gpml"
        )
    )


if __name__ == "__main__":
    build("--overwrite" in sys.argv[1:])
