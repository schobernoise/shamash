import numpy
import shapely
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

SPHERE = 720.0

NOTICEABLE = 1e-4

LISTED = 10

SLIVER_SHARE = 0.1

SLIVER = 1e-6

NEEDLE = 1e-6


def cleaned(geometry, grid_size):
    for distance in (NEEDLE, -2 * NEEDLE, NEEDLE):
        geometry = geometry.buffer(distance, join_style="mitre")
    return shapely.set_precision(geometry, grid_size)


def invalid_reason(geometry: dict) -> str | None:
    shape = shapely.geometry.shape(geometry)
    return None if shape.is_valid else shapely.is_valid_reason(shape)


def land_share(geometries: list) -> float:
    return surface_fraction(
        unary_union([shapely.geometry.shape(g) for g in geometries])
    )


def parts(geometry) -> list:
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
    plane = shapely.transform(
        geometry,
        lambda xy: numpy.column_stack([xy[:, 0], numpy.sin(numpy.radians(xy[:, 1]))]),
    )
    return plane.area / SPHERE


def tiling(plates: dict) -> tuple:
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
    return "{}{} (fid {})".format(
        plate_id, " " + name if name else "", ", ".join(map(str, fids))
    )


def drawn_world(polar_limit):
    return box(-180, -polar_limit, 180, polar_limit)


def without_slivers(drawn: list, polar_limit) -> tuple:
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
