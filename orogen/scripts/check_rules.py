import json
import sys
from pathlib import Path

import numpy

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from orogen.climate import SEA_ICE
from orogen.grid import Grid, great_circle, read_asc, read_png16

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
    codes, cell = read_asc(needed(climate / "koppen.asc"))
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


def sea_ice(grid: Grid, land, temperatures: dict) -> None:
    lat = grid.centres()[1]
    for season, temperature in temperatures.items():
        frozen = ~land & (temperature < SEA_ICE[0])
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


def main(body: Path) -> None:
    radius = json.loads(needed(body / "climate" / "planet.json").read_text())["radius"]
    grid, land, arid, temperatures = climate_grids(body)
    row("check", "ours", "Artifexian", "verdict")
    rain_reach(body, grid, land, arid, radius / 1000)
    endorheic(body)
    land_share(body, radius)
    sea_ice(grid, land, temperatures)
    row("annual swing by continentality", "pending", "Ross B Geo's table (Log 33)", "-")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
