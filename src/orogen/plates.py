import json
import math
from pathlib import Path

import numpy
import shapely
from shapely.geometry import MultiPolygon, mapping

from orogen import climate, noise, rotation, tiling
from orogen.grid import Grid

DEGREE_TO_FREQUENCY = 0.3
FLOW_OCTAVES = 1
ROTATIONAL_SHARE = 0.3
MIN_PLATE_SHARE = 0.02
SPIN_PENALTY = 3.0
FASTEST_TURN = 1.0
MAX_PLATE_SHARE = 0.25
PLATES_PER_DEGREE_SQUARED = 0.56
SPLIT_FREQUENCY = 2.5
MICROPLATES_PER_PLATE = 2.5
MICROPLATE_AREAS = (5e-4, 8e-3)
MICROPLATE_EXPONENT = 1 / 3
MICROPLATE_ROUGHNESS = 0.35
MICROPLATE_SPIN = 0.5
JUNCTION_WEIGHT = 3.0
CONTINENT_BIAS = 0.8
CONTINENT_FREQUENCY = 2.0
CONTINENT_OCTAVES = 5
MIN_CONTINENT_SHARE = 5e-4
SMOOTHING_CELLS = 0.8
ARROW_STEP = 2.0
FIRST_PLATE_ID = 101
SECONDS_PER_MYR = 1e6 * 31557600.0
NEIGHBOURS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def generate(planet: dict, grid: Grid, seed: int) -> dict:
    rng = numpy.random.default_rng(seed)
    frequency = DEGREE_TO_FREQUENCY * planet["degree"]
    potential = noise.on_sphere(grid, seed, frequency=frequency, octaves=FLOW_OCTAVES)
    stream = noise.on_sphere(
        grid, seed + 101, frequency=frequency, octaves=FLOW_OCTAVES
    )
    flow = velocity(potential, stream, grid)
    weights = numpy.cos(numpy.radians(grid.centres()[1]))
    if planet["regime"] == "mobile lid":
        labels = merged(morse_smale(potential), weights, MIN_PLATE_SHARE)
        labels = rigid(labels, flow, grid, weights, planet["degree"])
        labels = split(labels, grid, weights, seed)
        big = int(labels.max()) + 1
        labels, hosts = with_microplates(labels, flow, grid, weights, rng)
    else:
        labels, big, hosts = numpy.zeros(potential.shape, int), 1, {}
    spins = fitted_rotations(labels, flow, grid, weights)
    scale = speed_scale(spins, labels, grid, weights, planet)
    spins = {k: w * scale for k, w in spins.items()}
    for micro, host in hosts.items():
        if micro in spins and host in spins:
            spins[micro] = spins[host] + MICROPLATE_SPIN * numpy.linalg.norm(
                spins[host]
            ) * unit_random(rng)
    fastest = (
        math.radians(min(FASTEST_TURN, 160 / planet["duration"])) / SECONDS_PER_MYR
    )
    capped = sum(numpy.linalg.norm(w) > fastest for w in spins.values())
    spins = {
        k: w * min(1.0, fastest / max(numpy.linalg.norm(w), 1e-30))
        for k, w in spins.items()
    }
    if planet["regime"] != "mobile lid":
        spins = {}
    return {
        "plates": plate_polygons(labels, grid),
        "big_plates": big,
        "capped": int(capped) if planet["regime"] == "mobile lid" else 0,
        "spins": spins,
        "motion": arrows(spins, labels, grid, planet["duration"]),
        "continents": continents(potential, grid, weights, planet, seed),
        "potential": potential,
        "flow": flow * scale * planet["radius"],
    }


def velocity(potential, stream, grid: Grid) -> numpy.ndarray:
    downhill = -numpy.stack(gradient(potential, grid))
    east, north = gradient(stream, grid)
    return downhill + ROTATIONAL_SHARE * numpy.stack([-north, east])


def gradient(field, grid: Grid) -> tuple:
    step = math.radians(grid.resolution)
    lat = numpy.radians(grid.centres()[1])
    east = (numpy.roll(field, -1, axis=1) - numpy.roll(field, 1, axis=1)) / (
        2 * step * numpy.maximum(numpy.cos(lat), 0.05)
    )
    north = numpy.zeros_like(field)
    north[1:-1] = (field[:-2] - field[2:]) / (2 * step)
    return east, north


def steepest(field, sign) -> numpy.ndarray:
    rows, cols = field.shape
    index = numpy.arange(field.size).reshape(field.shape)
    best, best_value = index.copy(), field.copy()
    for di, dj in NEIGHBOURS:
        i = numpy.clip(numpy.arange(rows) + di, 0, rows - 1)[:, None]
        j = (numpy.arange(cols) + dj) % cols
        neighbour = field[i, j]
        better = sign * (neighbour - best_value) > 0
        best = numpy.where(better, index[i, j], best)
        best_value = numpy.where(better, neighbour, best_value)
    return best.ravel()


def basins(pointer) -> numpy.ndarray:
    while True:
        jumped = pointer[pointer]
        if (jumped == pointer).all():
            return pointer
        pointer = jumped


def morse_smale(potential) -> numpy.ndarray:
    sinks = basins(steepest(potential, -1))
    sources = basins(steepest(potential, 1))
    return components((sources * potential.size + sinks).reshape(potential.shape))


def components(keys) -> numpy.ndarray:
    labels = numpy.arange(keys.size).reshape(keys.shape)
    while True:
        smallest = labels.copy()
        for shifted_labels, shifted_keys in shifts(labels, keys):
            same = shifted_keys == keys
            smallest = numpy.where(
                same, numpy.minimum(smallest, shifted_labels), smallest
            )
        if (smallest == labels).all():
            break
        labels = smallest
    return numpy.unique(labels, return_inverse=True)[1].reshape(keys.shape)


def shifts(*fields):
    for axis, step in ((1, 1), (1, -1), (0, 1), (0, -1)):
        if axis == 1:
            yield tuple(numpy.roll(f, step, axis=1) for f in fields)
        elif step == 1:
            yield tuple(numpy.vstack([f[:1], f[:-1]]) for f in fields)
        else:
            yield tuple(numpy.vstack([f[1:], f[-1:]]) for f in fields)


def borders(labels) -> dict:
    counts = {}
    for (shifted,) in shifts(labels):
        a, b = labels.ravel(), shifted.ravel()
        cross = a != b
        pairs, number = numpy.unique(
            numpy.stack([a[cross], b[cross]], axis=1), axis=0, return_counts=True
        )
        for (x, y), n in zip(pairs, number):
            counts[(int(x), int(y))] = counts.get((int(x), int(y)), 0) + int(n)
    return counts


def merged(labels, weights, smallest_share, within=None, keep=1) -> numpy.ndarray:
    labels = labels.copy()
    total = weights.sum() if within is None else weights[within].sum()
    while True:
        area = numpy.bincount(labels.ravel(), weights.ravel(), labels.max() + 1)
        present = numpy.flatnonzero(area > 0)
        candidates = [k for k in present if within is None or within[labels == k].any()]
        small = [k for k in candidates if area[k] / total < smallest_share]
        if not small or len(candidates) <= keep:
            break
        victim = min(small, key=lambda k: area[k])
        shared = {
            other: n
            for (one, other), n in borders(labels).items()
            if one == victim and (within is None or within[labels == other].any())
        }
        if not shared:
            break
        labels[labels == victim] = max(shared, key=shared.get)
    return numpy.unique(labels, return_inverse=True)[1].reshape(labels.shape)


def rigid(labels, flow, grid: Grid, weights, degree) -> numpy.ndarray:
    labels = labels.copy()
    r, v = cell_vectors(grid), tangent(flow, grid)
    spins = fitted_rotations(labels, flow, grid, weights)
    target = max(1, round(PLATES_PER_DEGREE_SQUARED * degree**2))
    while len(spins) > target:
        pairs = {(a, b) for a, b in borders(labels) if a < b}
        a, b = min(
            pairs, key=lambda pair: numpy.linalg.norm(spins[pair[0]] - spins[pair[1]])
        )
        labels[labels == b] = a
        del spins[b]
        spins[a] = rigid_fit((labels == a).ravel(), r, v, weights.ravel())
    return numpy.unique(labels, return_inverse=True)[1].reshape(labels.shape)


def split(labels, grid: Grid, weights, seed) -> numpy.ndarray:
    total = weights.sum()
    finer = noise.on_sphere(
        grid,
        seed + 202,
        frequency=SPLIT_FREQUENCY * DEGREE_TO_FREQUENCY * 3,
        octaves=FLOW_OCTAVES,
    )
    for _ in range(3):
        area = numpy.bincount(labels.ravel(), weights.ravel()) / total
        large = numpy.flatnonzero(area > MAX_PLATE_SHARE)
        if not large.size:
            break
        for plate in large:
            inside = labels == plate
            pieces = math.ceil(area[plate] / MAX_PLATE_SHARE)
            masked = numpy.where(inside, finer, finer.max() + 1)
            sub = components(
                numpy.where(
                    inside, basins(steepest(-masked, 1)).reshape(inside.shape), -1
                )
            )
            sub = merged(sub, weights, 1.0, within=inside, keep=pieces)
            offset = labels.max() + 1
            labels = numpy.where(inside, offset + sub, labels)
        labels = numpy.unique(labels, return_inverse=True)[1].reshape(labels.shape)
    return labels


# Bird 2003, https://doi.org/10.1029/2001GC000252
def with_microplates(labels, flow, grid: Grid, weights, rng) -> tuple:
    big = int(labels.max()) + 1
    count = round(MICROPLATES_PER_PLATE * big)
    lon, lat = grid.centres()
    points = rotation.unit(lon.ravel(), lat.ravel())
    east, north = gradient(flow[0], grid)[0], gradient(flow[1], grid)[1]
    convergence = numpy.maximum(0.0, -(east + north))
    edge = numpy.zeros(labels.shape, bool)
    distinct = numpy.zeros(labels.shape, int)
    seen = [labels]
    for (shifted,) in shifts(labels):
        edge |= shifted != labels
        distinct += numpy.all([shifted != s for s in seen], axis=0)
        seen.append(shifted)
    junction = distinct >= 2
    chance = (
        convergence / max(convergence.max(), 1e-12) + JUNCTION_WEIGHT * junction
    ) * edge
    chance = (chance * weights).ravel()
    hosts = {}
    if chance.sum() <= 0:
        return labels, hosts
    roughness = noise.on_sphere(
        grid, int(rng.integers(1 << 30)), frequency=6.0, octaves=2
    ).ravel()
    low, high = (a**-MICROPLATE_EXPONENT for a in MICROPLATE_AREAS)
    for seed_cell in rng.choice(
        labels.size, size=count, replace=False, p=chance / chance.sum()
    ):
        share = (low - rng.random() * (low - high)) ** (-1 / MICROPLATE_EXPONENT)
        reach = math.acos(1 - 2 * share)
        host = labels.ravel()[seed_cell]
        distance = numpy.arccos(numpy.clip(points @ points[seed_cell], -1, 1))
        bumps = 1 + MICROPLATE_ROUGHNESS * roughness
        inside = ((distance < reach * bumps) & (labels.ravel() == host)).reshape(
            labels.shape
        )
        if inside.sum() < 4:
            continue
        new = int(labels.max()) + 1
        labels = numpy.where(inside, new, labels)
        hosts[new] = int(host)
    return labels, hosts


def unit_random(rng) -> numpy.ndarray:
    v = rng.normal(size=3)
    return v / numpy.linalg.norm(v)


def cell_vectors(grid: Grid) -> numpy.ndarray:
    lon, lat = grid.centres()
    return rotation.unit(lon.ravel(), lat.ravel())


def tangent(flow, grid: Grid) -> numpy.ndarray:
    lon, lat = (numpy.radians(a.ravel()) for a in grid.centres())
    east = numpy.stack([-numpy.sin(lon), numpy.cos(lon), numpy.zeros_like(lon)], axis=1)
    north = numpy.stack(
        [
            -numpy.sin(lat) * numpy.cos(lon),
            -numpy.sin(lat) * numpy.sin(lon),
            numpy.cos(lat),
        ],
        axis=1,
    )
    return flow[0].ravel()[:, None] * east + flow[1].ravel()[:, None] * north


def fitted_rotations(labels, flow, grid: Grid, weights) -> dict:
    r, v, w, cells = (
        cell_vectors(grid),
        tangent(flow, grid),
        weights.ravel(),
        labels.ravel(),
    )
    return {int(k): rigid_fit(cells == k, r, v, w) for k in numpy.unique(cells)}


def rigid_fit(inside, r, v, w) -> numpy.ndarray:
    rk, wk = r[inside], w[inside]
    a = (wk[:, None, None] * (numpy.eye(3) - rk[:, :, None] * rk[:, None, :])).sum(
        axis=0
    )
    b = (wk[:, None] * numpy.cross(rk, v[inside])).sum(axis=0)
    centre = (wk[:, None] * rk).sum(axis=0)
    centre /= numpy.linalg.norm(centre)
    return numpy.linalg.solve(
        a + SPIN_PENALTY * wk.sum() * numpy.outer(centre, centre), b
    )


def speed_scale(spins, labels, grid: Grid, weights, planet) -> float:
    r, cells, w = cell_vectors(grid), labels.ravel(), weights.ravel()
    speed = numpy.zeros(len(cells))
    for k, spin in spins.items():
        m = cells == k
        speed[m] = numpy.linalg.norm(numpy.cross(spin, r[m]), axis=1)
    mean = (speed * w).sum() / w.sum()
    target = planet["plate_speed"] * 1e-3 / 31557600.0 / planet["radius"]
    return target / mean if mean > 0 else 0.0


def arrows(spins, labels, grid: Grid, duration) -> list:
    r, cells = cell_vectors(grid), labels.ravel()
    out = []
    for k, spin in spins.items():
        rate = float(numpy.linalg.norm(spin))
        if rate == 0:
            continue
        angle = math.degrees(rate * duration * SECONDS_PER_MYR)
        if angle > 170:
            raise ValueError(
                "plate {} turns {:.0f} deg in {:g} Myr, more than one arrow can "
                "express; shorten tectonics.duration".format(
                    FIRST_PLATE_ID + k, angle, duration
                )
            )
        pole = spin / rate
        start, exact = arrow_start(pole, r[cells == k])
        pole_lon, pole_lat = rotation.lonlat(pole[None, :])
        end = rotation.matrix(float(pole_lat[0]), float(pole_lon[0]), angle) @ start
        lon, lat = rotation.lonlat(great_circle(start, end))
        lon = numpy.unwrap(lon, period=360)
        out.append(
            (
                FIRST_PLATE_ID + k,
                [(float(x), float(y)) for x, y in zip(lon, lat)],
                exact,
            )
        )
    return out


def great_circle(start, end) -> numpy.ndarray:
    arc = math.acos(float(numpy.clip(start @ end, -1, 1)))
    steps = max(1, math.ceil(math.degrees(arc) / ARROW_STEP))
    across = end - (start @ end) * start
    norm = numpy.linalg.norm(across)
    if norm < 1e-12:
        return numpy.stack([start, end])
    along = numpy.linspace(0, arc, steps + 1)[:, None]
    return numpy.cos(along) * start + numpy.sin(along) * across / norm


def arrow_start(pole, plate) -> numpy.ndarray:
    across = numpy.cross(
        pole, [0.0, 0.0, 1.0] if abs(pole[2]) < 0.9 else [1.0, 0.0, 0.0]
    )
    across /= numpy.linalg.norm(across)
    turn = numpy.linspace(0, 2 * math.pi, 720, endpoint=False)[:, None]
    equator = numpy.cos(turn) * across + numpy.sin(turn) * numpy.cross(pole, across)
    centre = plate.mean(axis=0)
    centre /= numpy.linalg.norm(centre)
    nearest_cell = (equator @ plate.T).max(axis=1)
    on_plate = nearest_cell > math.cos(math.radians(1.0))
    closeness = equator @ centre
    if on_plate.any():
        return (
            equator[numpy.flatnonzero(on_plate)[numpy.argmax(closeness[on_plate])]],
            True,
        )
    return centre, False


def cell_boxes(grid: Grid) -> numpy.ndarray:
    lon, lat = grid.centres()
    half = grid.resolution / 2
    return shapely.box(lon - half, lat - half, lon + half, lat + half).ravel()


def plate_polygons(labels, grid: Grid) -> list:
    boxes, cells = cell_boxes(grid), labels.ravel()
    ids = numpy.unique(cells)
    unions = numpy.array(
        [shapely.coverage_union_all(boxes[cells == k]) for k in ids], dtype=object
    )
    smooth = shapely.coverage_simplify(unions, SMOOTHING_CELLS * grid.resolution)
    return [
        (FIRST_PLATE_ID + int(k), tiling.parts(shapely.make_valid(g)))
        for k, g in zip(ids, smooth)
    ]


# Gurnis 1988, https://doi.org/10.1038/332695a0
def continents(potential, grid: Grid, weights, planet, seed) -> list:
    score = (
        noise.on_sphere(
            grid,
            seed + 303,
            frequency=CONTINENT_FREQUENCY * DEGREE_TO_FREQUENCY * planet["degree"],
            octaves=CONTINENT_OCTAVES,
        )
        - CONTINENT_BIAS * potential
    )
    order = numpy.argsort(score.ravel())[::-1]
    covered = numpy.cumsum(weights.ravel()[order]) / weights.sum()
    land = numpy.zeros(score.size, bool)
    land[order[covered <= planet["continental_fraction"]]] = True
    land = land.reshape(score.shape)
    pieces = components(land.astype(int))
    area = numpy.bincount(pieces.ravel(), weights.ravel()) / weights.sum()
    boxes = cell_boxes(grid)
    out = []
    for k in numpy.unique(pieces[land]):
        if area[k] < MIN_CONTINENT_SHARE:
            continue
        blob = shapely.coverage_union_all(boxes[pieces.ravel() == k])
        out.append(
            tiling.parts(
                shapely.make_valid(
                    shapely.simplify(blob, SMOOTHING_CELLS * grid.resolution)
                )
            )
        )
    return out


def write(result, seed_dir: Path, convection_dir: Path, grid: Grid, crs=None) -> None:
    seed_dir.mkdir(parents=True, exist_ok=True)
    convection_dir.mkdir(parents=True, exist_ok=True)
    plates = [
        {
            "type": "Feature",
            "properties": {"PLATEID1": k, "NAME": None},
            "geometry": mapping(MultiPolygon(parts)),
        }
        for k, parts in result["plates"]
        if parts
    ]
    lands = [
        {
            "type": "Feature",
            "properties": {"NAME": None},
            "geometry": mapping(MultiPolygon(parts)),
        }
        for parts in result["continents"]
        if parts
    ]
    motion = [
        {
            "type": "Feature",
            "properties": {"PLATEID1": k},
            "geometry": {"type": "LineString", "coordinates": line},
        }
        for k, line, _ in result["motion"]
    ]
    for name, features in (
        ("plates", plates),
        ("continents", lands),
        ("motion", motion),
    ):
        (seed_dir / (name + ".geojson")).write_text(
            json.dumps({"type": "FeatureCollection", "features": features}),
            encoding="utf-8",
        )
    grid.write(convection_dir / "convection.asc", result["potential"], crs)
    speeds = numpy.hypot(*result["flow"])
    typical = float(numpy.median(speeds)) if speeds.any() else 1.0
    (convection_dir / "flow.geojson").write_text(
        json.dumps(climate.arrows(result["flow"], grid, typical, compressed=True)),
        encoding="utf-8",
    )


def summary(result, weights=None) -> dict:
    areas = sorted(
        (
            tiling.surface_fraction(shapely.union_all(parts))
            for _, parts in result["plates"]
            if parts
        ),
        reverse=True,
    )
    return {
        "plates": len(areas),
        "big_plates": result["big_plates"],
        "capped": result["capped"],
        "arrows_off_their_equator": sum(not exact for _, _, exact in result["motion"]),
        "largest_share": round(areas[0], 3) if areas else 0.0,
        "over_4_percent": sum(a > 0.04 for a in areas),
        "continents": len(result["continents"]),
        "continental_share": round(
            sum(
                tiling.surface_fraction(shapely.union_all(parts))
                for parts in result["continents"]
                if parts
            ),
            3,
        ),
    }
