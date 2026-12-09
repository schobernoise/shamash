import json
import sys
from pathlib import Path

import numpy

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


from orogen.grid import Grid, great_circle, read_asc, read_png16
from orogen.koppen import coarsened
from orogen.plates import components

# Artifexian, Worldbuilder's Log 31: wet ground reaches this far inland (km)
# behind onshore, offshore and coast-parallel winds.
RAIN_REACH_KM = {"onshore": 2000.0, "offshore": 1000.0, "parallel": 1500.0}
RAIN_REACH_TOLERANCE_KM = 500.0
ONSHORE_COSINE = 0.5
LONGEST_WALK_KM = 5000.0
# Log 41: no more than this share of land drains to no sea.
ENDORHEIC_MOST = 0.20
# Logs 22-23: the land share he tracks against the continents he drew.
LAND_SHARE_TOLERANCE = 0.02
# Log 28: sea ice reaches about 80 deg in summer and 70 in winter, and on
# cold-current coasts no further equatorward than 45.
SEA_ICE_EDGE = {"summer": 80.0, "winter": 70.0}
SEA_ICE_TOLERANCE = 5.0
SEA_ICE_FURTHEST = 45.0
SEASONS = {"summer": "temperature_warmest_c", "winter": "temperature_coldest_c"}
# Ross B Geo, Manual Temperature Mapping (Google Docs, no DOI), the guide
# behind Artifexian's Log 33, after the Conrad continentality index and
# Rivas-Martinez, Rivas-Saenz & Penas 2015's continentality map: zones from
# latitude, continent size and the land run to the sea, valid for a tilt of
# 15-35 deg; a retrograde spin swaps west and east.
GUIDE_TILT = (15.0, 35.0)
HYPEROCEANIC_LATITUDE = 10.0
SUBCONTINENTAL_AREA_KM2 = 4.5e6
SUBCONTINENTAL_AREA_BAND = (35.0, 70.0)
SUBCONTINENTAL_WEST_KM = 350.0  # 300-400
SUBCONTINENTAL_COAST_KM = 175.0  # 100-250, poleward and equatorward
SUBCONTINENTAL_RUN_KM = 2000.0
CONTINENTAL_AREA_KM2 = 10e6
CONTINENTAL_AREA_LATITUDE = 35.0
CONTINENTAL_LATITUDE = 40.0
CONTINENTAL_EXTENDED_LATITUDE = 35.0
CONTINENTAL_EXTENDED_SEA_KM = 1000.0
CONTINENTAL_WEST_KM = 1850.0  # 1700-2000
HYPERCONTINENTAL_LATITUDE = 50.0
HYPERCONTINENTAL_WEST_KM = 4000.0
HYPERCONTINENTAL_EAST_KM = 140.0  # 80-200 from a cold sea
ZONES = ("hyperoceanic", "oceanic", "subcontinental", "continental", "hypercontinental")
# Its Table 1: the warmest-minus-coldest month swing (deg C) per zone, in the
# latitude bands from BANDS[i] to BANDS[i + 1].
BANDS = (0, 20, 30, 40, 50, 60, 70, 90)
SWING = {
    "hyperoceanic": ((0, 6), (3, 9), (6, 9), (6, 12), (6, 12), (6, 12), (6, 12)),
    "oceanic": ((3, 12), (6, 15), (9, 21), (9, 24), (12, 27), (12, 30), (15, 30)),
    "subcontinental": (
        (12, 15),
        (15, 21),
        (21, 27),
        (24, 33),
        (27, 36),
        (30, 42),
        (33, 42),
    ),
    "continental": (
        (15, 18),
        (21, 27),
        (27, 36),
        (33, 42),
        (36, 48),
        (39, 51),
        (42, 54),
    ),
    "hypercontinental": (
        (18, 21),
        (27, 35),
        (35, 42),
        (42, 51),
        (48, 57),
        (51, 63),
        (54, 66),
    ),
}
# The same guide's baseline: the global mean at 40 deg, 0.7 deg C colder per
# degree poleward, 0.5 warmer per degree equatorward.
BASELINE_LATITUDE = 40.0
BASELINE_POLEWARD = 0.7
BASELINE_EQUATORWARD = 0.5
BASELINE_LATITUDES = (23.5, 40.0, 60.0, 80.0)
BASELINE_TOLERANCE = 3.0


def needed(path: Path) -> Path:
    if not path.is_file():
        sys.exit("check_rules: {} is missing".format(path))
    return path


def verdict(ours: float, low: float, high: float) -> str:
    if low <= ours <= high:
        return "ok"
    return "off by {:+.3g}".format(ours - (low if ours < low else high))


def row(check: str, ours: str, target: str, judged: str) -> None:
    print("{:34} {:>18}   {:28} {}".format(check, ours, target, judged))


def climate_grids(body: Path) -> tuple:
    climate = body / "climate"
    rain, cell = read_asc(needed(climate / "precipitation_mm.asc"))
    codes = coarsened(read_asc(needed(climate / "koppen.asc"))[0], *rain.shape)
    names = {
        entry["code"]: entry["name"]
        for entry in json.loads(needed(climate / "koppen.json").read_text())
    }
    arid = numpy.isin(
        codes, [code for code, name in names.items() if name.startswith("B")]
    )
    temperatures = {
        season: read_asc(needed(climate / (name + ".asc")))[0]
        for season, name in SEASONS.items()
    }
    return Grid(cell), ~numpy.isnan(codes), arid, temperatures


def inland_normals(land: numpy.ndarray, grid: Grid) -> tuple:
    share = land.astype(float)
    east = (numpy.roll(share, -1, axis=1) - numpy.roll(share, 1, axis=1)) / 2
    north = numpy.vstack(
        [
            share[:1] - share[1:2],
            (share[:-2] - share[2:]) / 2,
            share[-2:-1] - share[-1:],
        ]
    )
    length = numpy.hypot(east, north)
    coastal = (
        land
        & (length > 0)
        & ~(
            numpy.roll(land, 1, 0)
            & numpy.roll(land, -1, 0)
            & numpy.roll(land, 1, 1)
            & numpy.roll(land, -1, 1)
        )
    )
    with numpy.errstate(invalid="ignore", divide="ignore"):
        return coastal, east / length, north / length


def nearest_winds(lon, lat, arrows: dict, radius_km: float) -> tuple:
    lines = [feature["geometry"]["coordinates"] for feature in arrows["features"]]
    start = numpy.array([line[0] for line in lines])
    end = numpy.array([line[1] for line in lines])
    east = ((end[:, 0] - start[:, 0] + 180) % 360 - 180) * numpy.cos(
        numpy.radians(start[:, 1])
    )
    north = end[:, 1] - start[:, 1]
    length = numpy.hypot(east, north)
    closest = numpy.array(
        [
            numpy.argmin(great_circle(x, y, start[:, 0], start[:, 1], radius_km))
            for x, y in zip(lon, lat)
        ]
    )
    return east[closest] / length[closest], north[closest] / length[closest]


def walked(lon, lat, east, north, land, arid, grid: Grid, radius_km: float) -> tuple:
    step = grid.resolution * numpy.pi / 180 * radius_km / 2
    reach = numpy.full(lon.size, numpy.nan)
    crossed = numpy.full(lon.size, numpy.nan)
    for walked_km in numpy.arange(0, LONGEST_WALK_KM, step):
        open_ = numpy.isnan(reach) & numpy.isnan(crossed)
        if not open_.any():
            break
        y = lat + north * walked_km / radius_km * 180 / numpy.pi
        x = lon + east * walked_km / radius_km * 180 / numpy.pi / numpy.cos(
            numpy.radians(numpy.clip(y, -89, 89))
        )
        row = numpy.clip(((90 - y) / grid.resolution).astype(int), 0, grid.height - 1)
        column = (((x + 180) % 360) / grid.resolution).astype(int) % grid.width
        crossed[open_ & ~land[row, column]] = walked_km
        reach[open_ & land[row, column] & arid[row, column]] = walked_km
    still_wet = numpy.isnan(reach) & numpy.isnan(crossed)
    crossed[still_wet] = LONGEST_WALK_KM
    return reach, crossed


def rain_reach(body: Path, grid: Grid, land, arid, radius_km: float) -> None:
    coastal, normal_east, normal_north = inland_normals(land, grid)
    lon, lat = (centre[coastal] for centre in grid.centres())
    inland_east, inland_north = normal_east[coastal], normal_north[coastal]
    reach, crossed = walked(
        lon, lat, inland_east, inland_north, land, arid, grid, radius_km
    )
    for season in ("northern_summer", "northern_winter"):
        arrows = json.loads(
            needed(body / "climate" / "winds_{}.geojson".format(season)).read_text()
        )
        wind_east, wind_north = nearest_winds(lon, lat, arrows, radius_km)
        cosine = wind_east * inland_east + wind_north * inland_north
        kinds = {
            "onshore": cosine >= ONSHORE_COSINE,
            "offshore": cosine <= -ONSHORE_COSINE,
        }
        kinds["parallel"] = ~kinds["onshore"] & ~kinds["offshore"]
        for kind, picked in kinds.items():
            target = RAIN_REACH_KM[kind]
            dried, wet_past = picked & ~numpy.isnan(reach), picked & (crossed >= target)
            decided = dried | wet_past
            label = "rain reach, {}, {}".format(kind, season)
            if not decided.any():
                row(label, "no coasts", "{:.0f} km".format(target), "-")
                continue
            ours = float(numpy.median(numpy.where(dried, reach, numpy.inf)[decided]))
            row(
                label,
                (
                    ">= {:.0f} km".format(target)
                    if numpy.isinf(ours)
                    else "{:.0f} km".format(ours)
                ),
                "{:.0f} km ({} coasts, {} too short)".format(
                    target, int(decided.sum()), int((picked & ~decided).sum())
                ),
                (
                    "ok"
                    if numpy.isinf(ours)
                    else verdict(
                        ours,
                        target - RAIN_REACH_TOLERANCE_KM,
                        target + RAIN_REACH_TOLERANCE_KM,
                    )
                ),
            )


def endorheic(body: Path) -> None:
    path = body / "hydrology" / "hydrology.json"
    if not path.is_file():
        row("endorheic share", "skipped", "no hydrology.json", "-")
        return
    summary = json.loads(path.read_text())
    if "endorheic_share" not in summary:
        sys.exit(
            "check_rules: {} predates endorheic_share; rerun shamash map hydrology".format(
                path
            )
        )
    ours = summary["endorheic_share"]
    row(
        "endorheic share",
        "{:.1%}".format(ours),
        "<= {:.0%}".format(ENDORHEIC_MOST),
        verdict(ours, 0.0, ENDORHEIC_MOST),
    )


def land_share(body: Path, radius: float) -> None:
    plates = body / "tectonics" / "phase-1" / "seed" / "plates.json"
    if not plates.is_file():
        row("land share", "skipped", "no generated plates", "-")
        return
    dem = json.loads(needed(body / "terrain" / "dem.json").read_text())
    heights = read_png16(needed(body / "terrain" / "dem.png"), *dem["elevation"])
    area = numpy.broadcast_to(Grid(dem["resolution"]).cell_areas(radius), heights.shape)
    ours = float(area[heights > 0].sum() / area.sum())
    target = json.loads(plates.read_text())["continental_fraction"]
    row(
        "land share of the DEM",
        "{:.1%}".format(ours),
        "{:.1%} continental_fraction".format(target),
        verdict(ours, target - LAND_SHARE_TOLERANCE, target + LAND_SHARE_TOLERANCE),
    )


def sea_ice(body: Path, grid: Grid) -> None:
    path = body / "climate" / "sea_ice_months.asc"
    if not path.is_file():
        row("sea-ice edge", "skipped", "rerun shamash map climate", "-")
        return
    months = numpy.nan_to_num(read_asc(path)[0])
    lat = grid.centres()[1]
    for season, frozen in (("summer", months >= 12), ("winter", months >= 1)):
        for hemisphere, side in (("north", lat > 0), ("south", lat < 0)):
            edges = numpy.where(frozen & side, numpy.abs(lat), numpy.inf).min(axis=0)
            edges = edges[numpy.isfinite(edges)]
            if not edges.size:
                row(
                    "sea-ice edge, {}, {}".format(hemisphere, season),
                    "no ice",
                    "{:.0f} deg".format(SEA_ICE_EDGE[season]),
                    "-",
                )
                continue
            ours, target = float(numpy.median(edges)), SEA_ICE_EDGE[season]
            row(
                "sea-ice edge, {}, {}".format(hemisphere, season),
                "{:.1f} deg".format(ours),
                "{:.0f} deg, furthest {:.0f}".format(target, SEA_ICE_FURTHEST),
                verdict(ours, target - SEA_ICE_TOLERANCE, target + SEA_ICE_TOLERANCE)
                + (
                    ""
                    if edges.min() >= SEA_ICE_FURTHEST
                    else ", reaches {:.1f} deg".format(edges.min())
                ),
            )


def within_guide(planet: dict) -> bool:
    if "obliquity_deg" not in planet:
        row("continentality, baseline", "skipped", "rerun shamash map climate", "-")
        return False
    tilt = min(planet["obliquity_deg"], 180 - planet["obliquity_deg"])
    if GUIDE_TILT[0] <= tilt <= GUIDE_TILT[1]:
        return True
    row(
        "continentality, baseline",
        "out of scope",
        "tilt {:.1f} (guide: {:.0f}-{:.0f})".format(tilt, *GUIDE_TILT),
        "-",
    )
    return False


def runs(land: numpy.ndarray, wrap: bool = True) -> numpy.ndarray:
    count = numpy.zeros(land.shape)
    for _ in range(2 if wrap else 1):
        for column in range(0 if wrap else 1, land.shape[1]):
            count[:, column] = numpy.where(
                land[:, column - 1], count[:, column - 1] + 1, 0
            )
    return count


def land_runs(land, grid: Grid, radius_km: float, retrograde: bool) -> dict:
    lat = grid.centres()[1]
    cell_km = numpy.radians(grid.resolution) * radius_km
    across = cell_km * numpy.cos(numpy.radians(lat))
    west, east = runs(land) * across, runs(land[:, ::-1])[:, ::-1] * across
    north = runs(land.T, wrap=False).T * cell_km
    south = runs(land[::-1].T, wrap=False).T[::-1] * cell_km
    if retrograde:
        west, east = east, west
    return {
        "west": west,
        "east": east,
        "poleward": numpy.where(lat > 0, north, south),
        "equatorward": numpy.where(lat > 0, south, north),
    }


def continent_area(land, grid: Grid, radius_km: float, band) -> numpy.ndarray:
    lat = grid.centres()[1]
    labels = components(land) * 2 + (lat < 0)
    inside = land & (numpy.abs(lat) >= band[0]) & (numpy.abs(lat) <= band[1])
    area = numpy.broadcast_to(grid.cell_areas(radius_km), land.shape)
    return numpy.bincount(labels.ravel(), (area * inside).ravel())[labels]


def zones(land, grid: Grid, radius_km: float, obliquity: float) -> numpy.ndarray:
    latitude = numpy.abs(grid.centres()[1])
    run = land_runs(land, grid, radius_km, obliquity > 90)
    sub = (
        land
        & (latitude >= min(obliquity, 180 - obliquity))
        & (
            continent_area(land, grid, radius_km, SUBCONTINENTAL_AREA_BAND)
            >= SUBCONTINENTAL_AREA_KM2
        )
        & (run["west"] >= SUBCONTINENTAL_WEST_KM)
        & (run["poleward"] >= SUBCONTINENTAL_COAST_KM)
        & (run["equatorward"] >= SUBCONTINENTAL_COAST_KM)
        & (run["west"] + run["east"] >= SUBCONTINENTAL_RUN_KM)
    )
    continental = (
        sub
        & (
            continent_area(land, grid, radius_km, (CONTINENTAL_AREA_LATITUDE, 90.0))
            >= CONTINENTAL_AREA_KM2
        )
        & (
            (latitude >= CONTINENTAL_LATITUDE)
            | (
                (latitude >= CONTINENTAL_EXTENDED_LATITUDE)
                & (run["equatorward"] >= CONTINENTAL_EXTENDED_SEA_KM)
            )
        )
        & (run["west"] >= CONTINENTAL_WEST_KM)
    )
    hyper = (
        continental
        & (latitude >= HYPERCONTINENTAL_LATITUDE)
        & (run["west"] >= HYPERCONTINENTAL_WEST_KM)
        & (run["east"] >= HYPERCONTINENTAL_EAST_KM)
    )
    zone = numpy.full(land.shape, -1)
    zone[land] = ZONES.index("oceanic")
    zone[land & (latitude < HYPEROCEANIC_LATITUDE)] = ZONES.index("hyperoceanic")
    zone[sub] = ZONES.index("subcontinental")
    zone[continental] = ZONES.index("continental")
    zone[hyper] = ZONES.index("hypercontinental")
    return zone


def continentality(zone, grid: Grid, temperatures: dict) -> None:
    swing = temperatures["summer"] - temperatures["winter"]
    latitude = numpy.abs(grid.centres()[1])
    band = numpy.digitize(latitude, BANDS[1:-1])
    for index, name in enumerate(ZONES):
        for column, (low, high) in enumerate(SWING[name]):
            picked = (zone == index) & (band == column)
            if not picked.any():
                continue
            ours = float(numpy.median(swing[picked]))
            inside = float(((swing[picked] >= low) & (swing[picked] <= high)).mean())
            row(
                "swing, {} {}-{} deg".format(name, BANDS[column], BANDS[column + 1]),
                "{:.1f} C".format(ours),
                "{}-{} C ({} cells, {:.0%} in)".format(
                    low, high, int(picked.sum()), inside
                ),
                verdict(ours, low, high),
            )


def baseline(body: Path, grid: Grid, mean_c: numpy.ndarray) -> None:
    summary = json.loads(needed(body / "climate" / "climate.json").read_text())
    average = summary["global_mean_temperature_c"]
    lat = grid.centres()[1][:, 0]
    weights = numpy.cos(numpy.radians(grid.centres()[1]))
    for hemisphere, sign in (("north", 1), ("south", -1)):
        for latitude in BASELINE_LATITUDES:
            row_index = int(numpy.argmin(numpy.abs(lat - sign * latitude)))
            ours = float(numpy.average(mean_c[row_index], weights=weights[row_index]))
            off = latitude - BASELINE_LATITUDE
            target = average - off * (
                BASELINE_POLEWARD if off > 0 else BASELINE_EQUATORWARD
            )
            row(
                "baseline, {} {:g} deg".format(hemisphere, latitude),
                "{:.1f} C".format(ours),
                "{:.1f} C".format(target),
                verdict(ours, target - BASELINE_TOLERANCE, target + BASELINE_TOLERANCE),
            )


def main(body: Path) -> None:
    planet = json.loads(needed(body / "climate" / "planet.json").read_text())
    radius = planet["radius"]
    grid, land, arid, temperatures = climate_grids(body)
    row("check", "ours", "Artifexian", "verdict")
    rain_reach(body, grid, land, arid, radius / 1000)
    endorheic(body)
    land_share(body, radius)
    sea_ice(body, grid)
    if within_guide(planet):
        zone = zones(land, grid, radius / 1000, planet["obliquity_deg"])
        if len(sys.argv) > 2:
            grid.write(Path(sys.argv[2]), numpy.where(zone < 0, numpy.nan, zone))
        continentality(zone, grid, temperatures)
        mean_c = read_asc(needed(body / "climate" / "temperature_mean_c.asc"))[0]
        baseline(body, grid, mean_c)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
