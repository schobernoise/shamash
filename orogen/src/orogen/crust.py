import math

import numpy
import shapely

from orogen import growth, phase, rotation, seafloor
from orogen.grid import QUERY_BAND, Grid, threaded

STEP = 2.0
NORMAL_THICKNESS = 35.0
THICKEST = 70.0
CRUST_DENSITY = 2800.0
MANTLE_DENSITY = 3300.0
SPREAD_ROUNDS = 20
THINNING = 25.0
LABEL_PASSES = 5
FLOW_FROM = 50.0
FLOW_FULL = 60.0
CHANNEL_THICKNESS = 15.0
CHANNEL_VISCOSITY = 1e18
GRAVITY = 9.81
SECONDS_PER_MYR = 1e6 * 31557600.0

FIELDS = ("lon", "lat", "continental", "age", "thickness", "then", "orogeny_age")


# Crust as samples that ride on the plates and resolve their overlaps, after
# Cortial, Peytavie, Galin & Guérin 2019, https://doi.org/10.1111/cgf.13614
# (their 2 Myr step, subduction of ocean under continent and of older ocean,
# continental collision, new ocean joining the plate beside it); thickening
# conserves crust instead of their surge.
def simulate(
    directory, drawn_plates, land, poles, progress=None, held=None, until=0.0
) -> dict:
    settings = phase.settings(directory)
    duration, spacing = float(settings["duration"]), float(settings["resolution"])
    cell_km = spacing * math.radians(float(settings["radius"])) / 1000
    crust = start(directory, spacing, drawn_plates, land, held)
    home = rotation.unit(crust["lon"], crust["lat"])
    owner = owners(crust, len(home))
    neighbours = lattice_neighbours(spacing)
    ranks = collision_ranks(crust)
    span = duration - until
    steps = max(round(span / STEP), 1 if span > 0 else 0)
    dt = span / steps if steps else 0.0
    lost = 0.0
    turns = {plate_id: turn(poles, plate_id, 0.0) for plate_id in owner}
    for done in range(1, steps + 1):
        elapsed = done * dt
        turns = {
            plate_id: turn(poles, plate_id, elapsed / duration) for plate_id in owner
        }
        world = moved(home, crust["plate"], turns)
        lost += resolve_overlaps(crust, home, world, turns, owner, spacing, ranks)
        crust, home = opened(crust, home, owner, turns, spacing, neighbours)
        alive = crust["alive"]
        crust["age"][alive & ~crust["continental"]] += dt
        crust["orogeny_age"][alive] += dt
        thinned(crust, dt)
        flowed(crust, owner, neighbours, cell_km, dt)
        if span - elapsed >= growth.GROWTH - 1e-9:
            crust["then"] = crust["thickness"].copy()
        if progress:
            progress(round(elapsed), round(span))
    world = moved(home, crust["plate"], turns)
    crust["lon"], crust["lat"] = rotation.lonlat(world)
    alive = crust["alive"]
    present = {name: crust[name][alive] for name in FIELDS}
    present["lost"] = lost / max(crust["thickness"][crust["continental"]].sum(), 1.0)
    return present


def owners(crust, lattice) -> dict:
    owner = {}
    for plate_id in numpy.unique(crust["plate"]):
        owner[plate_id] = numpy.full(lattice, -1)
        mine = numpy.flatnonzero(crust["plate"] == plate_id)
        owner[plate_id][crust["cell"][mine]] = mine
    return owner


def owned(owner_cells, cells, alive) -> numpy.ndarray:
    sample = owner_cells[cells]
    return numpy.where((sample >= 0) & alive[numpy.maximum(sample, 0)], sample, -1)


def thinned(crust, dt) -> None:
    on = crust["continental"] & crust["alive"]
    excess = crust["thickness"][on] - NORMAL_THICKNESS
    crust["thickness"][on] -= excess * (1 - numpy.exp(-dt / THINNING))


# Thick crust's hot lower part flows and evens out the thickness above it, which
# keeps a plateau's interior flat: channel flow of a lower crust of thickness h
# and viscosity mu spreads like diffusion with K = h^3 rho g (1 - rho/rho_m) /
# (12 mu) (Clark & Royden 2000,
# https://doi.org/10.1130/0091-7613(2000)28%3C703:TOBTEM%3E2.0.CO;2).
def flowed(crust, owner, neighbours, cell_km, dt) -> None:
    thickness = crust["thickness"]
    on = crust["continental"] & crust["alive"]
    mobile = numpy.clip((thickness - FLOW_FROM) / (FLOW_FULL - FLOW_FROM), 0, 1) * on
    first, second = [], []
    for plate_id, owner_cells in owner.items():
        mine = numpy.flatnonzero((crust["plate"] == plate_id) & (mobile > 0))
        if mine.size == 0:
            continue
        found = owned(owner_cells, neighbours[crust["cell"][mine]], crust["alive"])
        pairs = numpy.column_stack([numpy.repeat(mine, found.shape[1]), found.ravel()])
        first.append(pairs[pairs[:, 1] >= 0])
    if not first:
        return
    pairs = numpy.unique(numpy.sort(numpy.vstack(first), axis=1), axis=0)
    pairs = pairs[pairs[:, 0] != pairs[:, 1]]
    weight = numpy.minimum(mobile[pairs[:, 0]], mobile[pairs[:, 1]])
    pairs, weight = pairs[weight > 0], weight[weight > 0]
    rate = channel_diffusivity() / cell_km**2
    substeps = max(1, math.ceil(8 * rate * dt))
    share = rate * dt / substeps * weight
    for _ in range(substeps):
        moving = share * (thickness[pairs[:, 0]] - thickness[pairs[:, 1]])
        numpy.subtract.at(thickness, pairs[:, 0], moving)
        numpy.add.at(thickness, pairs[:, 1], moving)


def channel_diffusivity() -> float:
    h = CHANNEL_THICKNESS * 1000
    per_second = h**3 * CRUST_DENSITY * GRAVITY * isostasy() / (12 * CHANNEL_VISCOSITY)
    return per_second * SECONDS_PER_MYR / 1e6


def start(directory, spacing, drawn_plates, land, held=None) -> dict:
    lon, lat = lattice_centres(spacing)
    plate = numpy.zeros(lon.size, dtype=int)
    for plate_id, geometry in drawn_plates:
        plate[shapely.contains_xy(geometry, lon, lat) & (plate == 0)] = plate_id
    if held is not None:
        plate = resolved(plate, lon, lat, held)
    continental = shapely.contains_xy(land, lon, lat)
    thickness = numpy.where(continental, NORMAL_THICKNESS, 0.0)
    age = numpy.where(continental, numpy.nan, seafloor.INITIAL_AGE)
    orogeny_age = numpy.full(lon.size, numpy.inf)
    carried = directory / "seed" / "crust.npz"
    if carried.is_file():
        was = numpy.load(carried)
        index = nearest_index(was["lon"], was["lat"], lon, lat)
        was_continental = was["continental"][index]
        stayed = continental & was_continental
        thickness = numpy.where(stayed, was["thickness"][index], thickness)
        orogeny_age = numpy.where(stayed, was["orogeny_age"][index], orogeny_age)
        age = numpy.where(
            continental, numpy.nan, numpy.where(was_continental, 0.0, was["age"][index])
        )
    return {
        "lon": lon,
        "lat": lat,
        "plate": plate,
        "cell": numpy.arange(lon.size),
        "alive": numpy.ones(lon.size, dtype=bool),
        "continental": continental,
        "age": age,
        "thickness": thickness,
        "then": thickness.copy(),
        "orogeny_age": orogeny_age,
    }


def lattice_rings(spacing) -> tuple:
    rows = round(180 / spacing)
    lat = -90 + (numpy.arange(rows) + 0.5) * 180 / rows
    per_row = numpy.maximum(
        1, numpy.round(360 / spacing * numpy.cos(numpy.radians(lat)))
    ).astype(int)
    return lat, per_row, numpy.concatenate([[0], numpy.cumsum(per_row)])


def lattice_centres(spacing) -> tuple:
    lat, per_row, _ = lattice_rings(spacing)
    lon = numpy.concatenate([-180 + (numpy.arange(n) + 0.5) * 360 / n for n in per_row])
    return lon, numpy.repeat(lat, per_row)


def lattice_cell(spacing, lon, lat) -> numpy.ndarray:
    ring_lat, per_row, starts = lattice_rings(spacing)
    rows = len(ring_lat)
    row = numpy.clip(((lat + 90) * rows / 180).astype(int), 0, rows - 1)
    column = (((lon + 180) % 360) / 360 * per_row[row]).astype(int) % per_row[row]
    return starts[row] + column


def lattice_neighbours(spacing) -> numpy.ndarray:
    lon, lat = lattice_centres(spacing)
    across = spacing / numpy.maximum(numpy.cos(numpy.radians(lat)), 1e-3)
    return numpy.column_stack(
        [
            lattice_cell(spacing, lon + across, lat),
            lattice_cell(spacing, lon - across, lat),
            lattice_cell(spacing, lon, numpy.minimum(lat + spacing, 89.999)),
            lattice_cell(spacing, lon, numpy.maximum(lat - spacing, -89.999)),
        ]
    )


def collision_ranks(crust) -> dict:
    plate = crust["plate"]
    return {
        plate_id: int(numpy.sum(crust["continental"][plate == plate_id]))
        for plate_id in numpy.unique(plate)
    }


def turn(poles, plate_id, share) -> numpy.ndarray:
    lat, lon, angle = poles.get(int(plate_id), (90.0, 0.0, 0.0))
    return rotation.matrix(lat, lon, angle * share)


def moved(home, plate, turns) -> numpy.ndarray:
    world = home.copy()
    for plate_id, matrix in turns.items():
        on = plate == plate_id
        world[on] = home[on] @ matrix.T
    return world


def resolve_overlaps(crust, home, world, turns, owner, spacing, ranks) -> float:
    plate, alive = crust["plate"], crust["alive"]
    entering, under = [], []
    for plate_id, matrix in turns.items():
        others = numpy.flatnonzero(alive & (plate != plate_id))
        cell = lattice_cell(spacing, *rotation.lonlat(world[others] @ matrix))
        sample = owned(owner[plate_id], cell, alive)
        entering.append(others[sample >= 0])
        under.append(sample[sample >= 0])
    first, second = numpy.concatenate(entering), numpy.concatenate(under)
    if not first.size:
        return 0.0
    loser, winner = subducted(crust, first, second, ranks)
    loser, once = numpy.unique(loser, return_index=True)
    winner = winner[once]
    collided = crust["continental"][loser]
    alive[loser] = False
    receives = collided & alive[winner]
    numpy.add.at(
        crust["thickness"], winner[receives], crust["thickness"][loser][receives]
    )
    crust["orogeny_age"][winner[receives]] = 0.0
    lost = crust["thickness"][loser][collided & ~receives].sum()
    return lost + spread(crust, home, spacing)


def subducted(crust, first, second, ranks) -> tuple:
    continental, age, plate = crust["continental"], crust["age"], crust["plate"]
    a_land, b_land = continental[first], continental[second]
    first_loses = numpy.where(
        a_land & b_land,
        overriding(plate[first], ranks) < overriding(plate[second], ranks),
        numpy.where(a_land | b_land, ~a_land, age[first] >= age[second]),
    )
    return (
        numpy.where(first_loses, first, second),
        numpy.where(first_loses, second, first),
    )


def overriding(plate, ranks) -> numpy.ndarray:
    return numpy.array([ranks[p] for p in plate]) * 1e6 + plate


def spread(crust, home, spacing) -> float:
    thickness, plate = crust["thickness"], crust["plate"]
    takes = crust["continental"] & crust["alive"]
    lon, lat = rotation.lonlat(home)
    for reach in range(1, SPREAD_ROUNDS + 1):
        excess = numpy.where(takes, numpy.maximum(thickness - THICKEST, 0.0), 0.0)
        giving = numpy.flatnonzero(excess)
        if not giving.size:
            return 0.0
        thickness[giving] = THICKEST
        for plate_id in numpy.unique(plate[giving]):
            mine = giving[plate[giving] == plate_id]
            room = numpy.flatnonzero(
                takes & (plate == plate_id) & (thickness < THICKEST)
            )
            giver, taker = pairs_within(
                lon[mine],
                lat[mine],
                lon[room],
                lat[room],
                reach * spacing if reach < SPREAD_ROUNDS else 360.0,
            )
            capacity = THICKEST - thickness[room]
            offered = numpy.bincount(
                giver, weights=capacity[taker], minlength=mine.size
            )
            amount = excess[mine][giver] * capacity[taker] / offered[giver]
            asked = numpy.bincount(taker, weights=amount, minlength=room.size)
            sent = (
                amount
                * numpy.minimum(capacity / numpy.maximum(asked, 1e-9), 1.0)[taker]
            )
            numpy.add.at(thickness, room[taker], sent)
            kept = excess[mine] - numpy.bincount(
                giver, weights=sent, minlength=mine.size
            )
            thickness[mine] += kept
    excess = numpy.where(takes, numpy.maximum(thickness - THICKEST, 0.0), 0.0)
    thickness -= excess
    return excess.sum()


def pairs_within(from_lon, from_lat, lon, lat, degrees) -> tuple:
    copies = numpy.concatenate([lon - 360, lon, lon + 360])
    tree = shapely.STRtree(shapely.points(copies, numpy.tile(lat, 3)))
    giver, hit = tree.query(
        shapely.points(from_lon, from_lat), predicate="dwithin", distance=degrees
    )
    return giver, hit % len(lon)


def opened(crust, home, owner, turns, spacing, neighbours) -> tuple:
    alive = crust["alive"]
    lon, lat = lattice_centres(spacing)
    places = rotation.unit(lon, lat)
    covering = numpy.full(len(places), -1)
    for plate_id, matrix in turns.items():
        cell = lattice_cell(spacing, *rotation.lonlat(places @ matrix))
        covering[owned(owner[plate_id], cell, alive) >= 0] = plate_id
    joins = covering.copy()
    for _ in range(LABEL_PASSES):
        open_places = numpy.flatnonzero(joins < 0)
        if not open_places.size:
            break
        for k in range(neighbours.shape[1]):
            beside_plate = joins[neighbours[open_places, k]]
            take = (joins[open_places] < 0) & (beside_plate >= 0)
            joins[open_places[take]] = beside_plate[take]
    added_home, added_plate, added_cell = [], [], []
    for plate_id, matrix in turns.items():
        new = numpy.flatnonzero((covering < 0) & (joins == plate_id))
        at_home = places[new] @ matrix
        cell, first = numpy.unique(
            lattice_cell(spacing, *rotation.lonlat(at_home)), return_index=True
        )
        added_home.append(at_home[first])
        added_plate.append(numpy.full(cell.size, plate_id))
        added_cell.append(cell)
    cell = numpy.concatenate(added_cell)
    count = cell.size
    added = {
        "lon": numpy.zeros(count),
        "lat": numpy.zeros(count),
        "plate": numpy.concatenate(added_plate),
        "cell": cell,
        "alive": numpy.ones(count, dtype=bool),
        "continental": numpy.zeros(count, dtype=bool),
        "age": numpy.zeros(count),
        "thickness": numpy.zeros(count),
        "then": numpy.zeros(count),
        "orogeny_age": numpy.full(count, numpy.inf),
    }
    first_new = len(crust["plate"])
    grown = {name: numpy.concatenate([crust[name], added[name]]) for name in crust}
    for plate_id in turns:
        mine = numpy.flatnonzero(added["plate"] == plate_id)
        owner[plate_id][cell[mine]] = first_new + mine
    return grown, numpy.concatenate([home] + added_home)


def resolved(plate, lon, lat, held) -> numpy.ndarray:
    for plate_id, continent in held:
        plate[shapely.contains_xy(continent, lon, lat)] = plate_id
    loose = plate == 0
    on = numpy.flatnonzero(~loose)
    plate[loose] = plate[on][nearest_index(lon[on], lat[on], lon[loose], lat[loose])]
    return plate


def nearest_index(from_lon, from_lat, lon, lat) -> numpy.ndarray:
    copies = numpy.concatenate([from_lon - 360, from_lon, from_lon + 360])
    tree = shapely.STRtree(shapely.points(copies, numpy.tile(from_lat, 3)))
    found = threaded(
        lambda band: tree.query_nearest(
            shapely.points(lon[band], lat[band]), all_matches=False
        )[1],
        numpy.arange(len(lon)),
        QUERY_BAND,
    )
    return numpy.concatenate(found) % len(from_lon)


def write(directory, crust, following) -> None:
    numpy.savez_compressed(
        following / "crust.npz", **{name: crust[name] for name in FIELDS}
    )
    spacing = float(phase.settings(directory)["resolution"])
    grid = Grid(spacing)
    out = following.parent / "crust"
    out.mkdir(exist_ok=True)
    lon, lat = (axis.ravel() for axis in grid.centres())
    index = nearest_index(crust["lon"], crust["lat"], lon, lat).reshape(
        grid.height, grid.width
    )
    continental = crust["continental"][index]
    grid.write(out / "crust.asc", continental.astype(float))
    grid.write(
        out / "ocean_age_myr.asc",
        numpy.where(continental, numpy.nan, crust["age"][index]),
    )
    grid.write(
        out / "thickness_km.asc",
        numpy.where(continental, crust["thickness"][index], numpy.nan),
    )
    since = crust["orogeny_age"][index]
    grid.write(
        out / "orogeny_age_myr.asc",
        numpy.where(numpy.isfinite(since), since, numpy.nan),
    )


def ocean_ages(directory, grid, land=None) -> numpy.ndarray:
    land = phase.present_land(directory) if land is None else land
    return numpy.where(grid.rasterise(land), numpy.nan, on_grid(directory, grid)["age"])


def isostasy() -> float:
    return (MANTLE_DENSITY - CRUST_DENSITY) / MANTLE_DENSITY


def on_grid(directory, grid) -> dict:
    path = directory / "next" / "crust.npz"
    if not path.is_file():
        raise FileNotFoundError(
            "{}: no crust; build Tectonics again (crust since shamash-desktop "
            "0.4.0-rc.3)".format(path)
        )
    crust = numpy.load(path)
    coarse = Grid(float(phase.settings(directory)["resolution"]))
    lon, lat = (axis.ravel() for axis in coarse.centres())
    found = {}
    for name, kind in (("age", False), ("thickness", True), ("then", True)):
        of_kind = crust["continental"] == kind
        index = nearest_index(crust["lon"][of_kind], crust["lat"][of_kind], lon, lat)
        values = crust[name][of_kind][index].reshape(coarse.height, coarse.width)
        found[name] = resampled(values, coarse, grid)
    return found


def resampled(values, coarse, fine) -> numpy.ndarray:
    c_lon, c_lat = coarse.centres()
    f_lon, f_lat = fine.centres()
    rising = c_lat[::-1, 0]
    rows = numpy.column_stack(
        [numpy.interp(f_lat[:, 0], rising, column) for column in values[::-1].T]
    )
    lon = numpy.concatenate([[c_lon[0, -1] - 360], c_lon[0], [c_lon[0, 0] + 360]])
    return numpy.vstack(
        [
            numpy.interp(f_lon[0], lon, numpy.concatenate([[row[-1]], row, [row[0]]]))
            for row in rows
        ]
    )
