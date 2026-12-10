import math

import numpy
import shapely

from orogen import dem, noise, plates, rotation, tiling
from orogen.grid import Grid

SUPERCONTINENT_SHARE = 0.8
FRAGMENT_SHARE = 0.1
NECK_KM = 300.0
MARGIN_KM = dem.PASSIVE_SHELF_WIDTH
MARGIN_CELLS = 1.5
WELL_SPACING = 36.0
OPEN_OCEAN = 15.0
UPWELLING_REACH = 70
LARGEST_TURN = 90.0
BREAKUP_TURN = 45.0


def fit(planet: dict, grid: Grid, seed: int, polygons: list) -> dict:
    drawn = [
        shapely.make_valid(shapely.Polygon(rings[0], rings[1:])) for rings in polygons
    ]
    rng = numpy.random.default_rng(seed)
    radius_km = planet["radius"] / 1000
    weights = numpy.cos(numpy.radians(grid.centres()[1]))
    land, groups, pieces = pieces_of(grid, drawn, radius_km)
    area = numpy.bincount(groups[land], weights[land])
    largest = int(area.argmax())
    breakup = area[largest] >= SUPERCONTINENT_SHARE * area.sum()
    frequency = plates.DEGREE_TO_FREQUENCY * planet["degree"]
    field = noise.on_sphere(
        grid, seed, frequency=frequency, octaves=plates.FLOW_OCTAVES
    )
    found = downwellings(land, grid, planet["degree"])
    if breakup:
        found.append(upwelling(groups == largest, grid))
    potential = field
    for well in found:
        potential = plates.towards(potential, grid, *well)
    stream = noise.on_sphere(
        grid, seed + 101, frequency=frequency, octaves=plates.FLOW_OCTAVES
    )
    flow = plates.velocity(potential, stream, grid)
    basins = plates.morse_smale(
        plates.with_wells(field, grid, [well[:3] for well in found], planet["degree"])
    )
    if breakup:
        whole = numpy.where(
            groups == largest, fragments(basins, groups == largest, weights), -1
        )
        whole = numpy.where(
            whole >= 0, whole, numpy.where(land, whole.max() + 1 + pieces, -1)
        )
    else:
        whole = numpy.where(land, pieces, -1)
    cores = with_margins(whole, grid, radius_km)
    labels = plates.components(numpy.where(cores >= 0, -2 - cores, basins))
    if planet["regime"] == "mobile lid":
        labels = plates.merged(labels, weights, plates.MIN_PLATE_SHARE)
        labels = plates.rigid(labels, flow, grid, weights, planet["degree"])
        labels = plates.split(labels, grid, weights, seed, cores)
        labels = kept_whole(labels, cores)
        big = int(labels.max()) + 1
        labels, hosts = plates.with_microplates(labels, flow, grid, weights, rng, land)
    else:
        labels, big, hosts = numpy.zeros(potential.shape, int), 1, {}
    return {
        **plates.moving(
            labels,
            big,
            hosts,
            flow,
            grid,
            weights,
            planet,
            rng,
            BREAKUP_TURN if breakup else LARGEST_TURN,
        ),
        "continents": [tiling.parts(shape) for shape in drawn],
        "potential": potential,
        "breakup": bool(breakup),
    }


def pieces_of(grid: Grid, drawn: list, radius_km: float) -> tuple:
    boxes = plates.cell_boxes(grid)
    shape = grid.centres()[0].shape
    polygon, cell = shapely.STRtree(boxes).query(
        numpy.array(drawn), predicate="intersects"
    )
    owner = numpy.full(boxes.size, -1)
    owner[cell[::-1]] = polygon[::-1]
    land = owner >= 0
    shore = numpy.zeros(boxes.size, bool)
    shore[near(~land.reshape(shape), grid, radius_km, NECK_KM / 2)[0]] = True
    inland = land & ~shore
    cores = plates.components(numpy.where(inland, owner, -1).reshape(shape)).ravel()
    piece = polygon.copy()
    offset = len(drawn)
    for k in numpy.unique(polygon):
        own = cell[polygon == k]
        held = own[inland[own]]
        if numpy.unique(cores[held]).size < 2:
            continue
        mask = numpy.zeros(boxes.size, bool)
        mask[held] = True
        reached, point, _ = near(mask.reshape(shape), grid, radius_km, math.inf, own)
        nearest = numpy.full(boxes.size, -1)
        nearest[reached] = cores[held][point]
        piece[polygon == k] = offset + nearest[own]
        offset += int(cores.max()) + 1
    return (
        land.reshape(shape),
        joined(polygon, cell, boxes.size).reshape(shape),
        joined(piece, cell, boxes.size).reshape(shape),
    )


def joined(label, cell, size) -> numpy.ndarray:
    parent = {k: k for k in label.tolist()}

    def root(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    first = numpy.full(size, -1)
    for k, c in zip(label.tolist(), cell.tolist()):
        if first[c] < 0:
            first[c] = k
        else:
            parent[root(k)] = root(int(first[c]))
    out = numpy.full(size, -1)
    roots = numpy.array([root(int(k)) if k >= 0 else -1 for k in first])
    out[first >= 0] = numpy.unique(roots[first >= 0], return_inverse=True)[1]
    return out


def near(mask, grid: Grid, radius_km: float, reach_km: float, among=None) -> tuple:
    lon, lat = grid.centres()
    return grid.nearest(lon[mask], lat[mask], radius_km, reach_km, among)


def downwellings(land, grid: Grid, degree: float) -> list:
    lon, lat = (axis.ravel() for axis in grid.centres())
    points = rotation.unit(lon, lat)
    coast = land & ~numpy.all([s for (s,) in plates.shifts(land)], axis=0)
    cell, _, degrees = near(
        coast, grid, 180 / math.pi, math.inf, numpy.flatnonzero(~land)
    )
    far = numpy.zeros(land.size)
    far[cell] = degrees
    found, free = [], ~land.ravel()
    while len(found) < degree:
        best = int(numpy.where(free, far, -1).argmax())
        if far[best] < OPEN_OCEAN or not free[best]:
            break
        found.append((float(lon[best]), float(lat[best]), -1, float(far[best])))
        free &= (
            numpy.degrees(numpy.arccos(numpy.clip(points @ points[best], -1, 1)))
            > WELL_SPACING
        )
    return found


def upwelling(supercontinent, grid: Grid) -> tuple:
    lon, lat = grid.centres()
    points = rotation.unit(lon[supercontinent], lat[supercontinent])
    centre = points.mean(axis=0)
    centre /= numpy.linalg.norm(centre)
    reach = numpy.degrees(numpy.arccos(numpy.clip(points @ centre, -1, 1)))
    return (
        math.degrees(math.atan2(centre[1], centre[0])),
        math.degrees(math.asin(centre[2])),
        1,
        float(numpy.percentile(reach, UPWELLING_REACH)),
    )


def fragments(basins, supercontinent, weights) -> numpy.ndarray:
    pieces = plates.components(numpy.where(supercontinent, basins, -1))
    merged = plates.merged(pieces, weights, FRAGMENT_SHARE, within=supercontinent)
    return numpy.where(supercontinent, merged, -1)


def with_margins(cores, grid: Grid, radius_km: float) -> numpy.ndarray:
    reach = max(MARGIN_KM, MARGIN_CELLS * math.radians(grid.resolution) * radius_km)
    cell, point, _ = near(cores >= 0, grid, radius_km, reach)
    out = numpy.full(cores.size, -1)
    out[cell] = cores[cores >= 0][point]
    return numpy.where(cores >= 0, cores, out.reshape(cores.shape))


def kept_whole(labels, whole) -> numpy.ndarray:
    labels = labels.copy()
    for piece in numpy.unique(whole[whole >= 0]):
        inside = whole == piece
        labels[inside] = numpy.bincount(labels[inside]).argmax()
    return numpy.unique(labels, return_inverse=True)[1].reshape(labels.shape)
