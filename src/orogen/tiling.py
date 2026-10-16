"""How well a phase's plates tile the globe: the share of the surface they
overlap on and leave uncovered, measured in Lambert's cylindrical equal-area
plane, and the slivers of imperfect snapping along their shared edges,
resolved without asking. Rigid plates that tile the globe when drawn overlap
where they converged and leave gaps where they diverged, by the same area.
"""

import numpy
import shapely
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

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

#: Fragments smaller than this (square degrees) are slivers of a boundary
#: drawn slightly off, not land.
SLIVER = 1e-6


def parts(geometry) -> list:
    """The polygons of whatever an overlay returned, slivers dropped, and
    sliver holes filled."""
    if geometry.is_empty:
        return []
    if isinstance(geometry, Polygon):
        candidates = [geometry]
    else:
        candidates = [
            g for g in getattr(geometry, "geoms", []) if isinstance(g, Polygon)
        ]
    return [
        Polygon(p.exterior, [r for r in p.interiors if Polygon(r).area > SLIVER])
        for p in candidates
        if p.area > SLIVER
    ]


def surface_fraction(geometry) -> float:
    """Area on the sphere, as a fraction of it: lon/lat polygons measured in
    Lambert's cylindrical equal-area plane (longitude, sine of latitude)."""
    plane = shapely.transform(
        geometry,
        lambda xy: numpy.column_stack([xy[:, 0], numpy.sin(numpy.radians(xy[:, 1]))]),
    )
    return plane.area / SPHERE


def tiling(plates: dict) -> tuple:
    """(overlap, gap) of {key: polygons}, as fractions of the surface."""
    unions = [unary_union(polygons) for polygons in plates.values()]
    covered = surface_fraction(unary_union(unions))
    return max(0.0, sum(map(surface_fraction, unions)) - covered), max(0.0, 1 - covered)


def report(when, plates: dict) -> None:
    overlap, gap = tiling(plates)
    print(
        "{} the plates overlap on {:.2%} of the surface and leave {:.2%} "
        "uncovered".format(when, overlap, gap)
    )


def plate_label(plate_id, name, fids) -> str:
    """A plate as the user finds it in QGIS: id, name and fids."""
    return "{}{} (fid {})".format(
        plate_id, " " + name if name else "", ", ".join(map(str, fids))
    )


def drawn_world(polar_limit):
    """Where plates are drawn: shamash-core holds them within the polar limit."""
    return box(-180, -polar_limit, 180, polar_limit)


def without_slivers(drawn: list, polar_limit) -> tuple:
    """The drawing, (plate_id, name, shape, fids) tuples, with the slivers
    along its shared edges resolved, and how much of the surface that moved:
    (drawn, overlap, gap). An overlap sliver stays with the plate of lower
    id; a gap sliver joins the neighbour it shares the longest border with.
    Anything larger is left as drawn."""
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


def drawing_problems(drawn: list, polar_limit) -> list:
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
