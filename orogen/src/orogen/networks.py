import heapq
import json
import math
import time
from array import array
from pathlib import Path

import numpy
import shapely

from orogen import climate, depressions, rivers, runoff, settlements, suitability
from orogen.grid import Grid, great_circle

HEIGHT_SCALE = 1500.0
RELIEF_SCALE = 250.0
RIVER_SHARE = 0.25
SEA_SHARE = 0.1
HARBOUR_HOURS = 12.0
HARBOUR_REACH = 2
GRAVITY_EXPONENT = 2.0
CLASS_SHARES = (("highway", 0.15), ("road", 0.5))
LANE_SHARE = 0.5
DETOUR = 1.3
SIMPLIFY = 0.1


# Tobler's hiking function, v = 6 exp(-3.5 |S + 0.05|) km/h with S = dh/dx
# (Tobler 1993, "Three presentations on geographical analysis and modeling",
# NCGIA Technical Report 93-1, https://escholarship.org/uc/item/05r820mz; the
# formula as later papers cite it, the report not read), averaged over both
# directions since a road serves both.
def hours_per_km(slope) -> numpy.ndarray:
    uphill = numpy.exp(3.5 * numpy.abs(slope + 0.05)) / 6
    downhill = numpy.exp(3.5 * numpy.abs(-slope + 0.05)) / 6
    return (uphill + downhill) / 2


def relief(heights, grid: Grid) -> numpy.ndarray:
    _, mean = climate.regrid(heights, grid)
    _, square = climate.regrid(numpy.where(heights > 0, heights**2, 0.0), grid)
    return numpy.sqrt(numpy.maximum(square - numpy.maximum(mean, 0) ** 2, 0)).ravel()


def terrain(fine, climate_dir, planet, grid: Grid, given: dict) -> dict:
    heights = suitability.coarsened(fine, grid)
    lakes = given["lakes"] and Path(given["lakes"])
    rivers_path = given["rivers"] and Path(given["rivers"])
    lake_water = suitability.lake_mask(suitability.lake_shapes(lakes), grid)
    land = (heights.ravel() > 0) & ~lake_water
    found = runoff.downscaled(climate_dir, heights, grid, planet)
    return {
        "heights": numpy.maximum(heights.ravel(), 0),
        "relief": relief(fine, grid),
        "land": land,
        "water": ~land if given["settings"]["sea_lanes"] else numpy.zeros_like(land),
        "ice": land & (found["temperature_warmest_c"] <= 0),
        "navigable": suitability.river_discharge(rivers_path, grid)
        >= given["settings"]["navigable"],
    }


def step_costs(ground: dict, grid: Grid, radius: float) -> tuple:
    cell_km = radius / 1000 * math.radians(grid.resolution)
    neighbours, costs = [], []
    passable = (ground["land"] & ~ground["ice"]) | ground["water"]
    for dr, dc in depressions.OFFSETS:
        j = grid.neighbour(dr, dc)
        km = numpy.broadcast_to(
            grid.step_length(dr, dc) * cell_km, (grid.height, grid.width)
        ).ravel()
        h = ground["heights"]
        slope = (h[j] - h) / (1000 * km)
        rough = (ground["relief"] + ground["relief"][j]) / 2
        by_land = (
            km
            * hours_per_km(slope)
            * (1 + (h + h[j]) / 2 / HEIGHT_SCALE)
            * (1 + rough / RELIEF_SCALE)
        )
        flat = km * hours_per_km(0.0)
        by_river = numpy.where(
            ground["navigable"] & ground["navigable"][j], flat * RIVER_SHARE, numpy.inf
        )
        hours = numpy.where(
            ground["water"] & ground["water"][j],
            flat * SEA_SHARE,
            numpy.where(
                ground["land"] & ground["land"][j],
                numpy.minimum(by_land, by_river),
                numpy.inf,
            ),
        )
        neighbours.append(array("q", j.tolist()))
        costs.append(array("d", numpy.where(passable & passable[j], hours, numpy.inf)))
    return neighbours, costs


def cell_of(grid: Grid, lon: float, lat: float) -> int:
    row = min(int((90 - lat) / grid.resolution), grid.height - 1)
    return row * grid.width + min(int((lon + 180) / grid.resolution), grid.width - 1)


def harbour(cell: int, water, grid: Grid, radius_km: float):
    row, col = divmod(cell, grid.width)
    lon, lat = (axis.ravel() for axis in grid.centres())
    near = [
        r * grid.width + c % grid.width
        for r in range(
            max(row - HARBOUR_REACH, 0), min(row + HARBOUR_REACH + 1, grid.height)
        )
        for c in range(col - HARBOUR_REACH, col + HARBOUR_REACH + 1)
    ]
    near = [j for j in near if water[j]]
    if not near:
        return None
    return min(
        near,
        key=lambda j: great_circle(lon[cell], lat[cell], lon[j], lat[j], radius_km),
    )


def seeds(cities: list, ground: dict, grid: Grid, radius_km: float) -> list:
    found = []
    for number, city in enumerate(cities):
        cell = cell_of(grid, *city["geometry"]["coordinates"])
        found.append((0.0, cell, number, -1))
        port = city["properties"]["port"] and ground["water"].any()
        water = harbour(cell, ground["water"], grid, radius_km) if port else None
        if water is not None:
            found.append((HARBOUR_HOURS, water, number, cell))
    return found


# Multi-source Dijkstra (Dijkstra 1959, https://doi.org/10.1007/BF01386390):
# every cell ends up with the city it is cheapest to reach from, so the regions
# form a Voronoi diagram in travel time and their adjacency a terrain-aware
# Delaunay graph between the cities.
def flood(neighbours, costs, starts: list, size: int) -> tuple:
    dist = array("d", [math.inf]) * size
    owner = array("q", [-1]) * size
    parent = array("q", [-1]) * size
    heap = []
    for hours, cell, city, previous in starts:
        if hours < dist[cell]:
            dist[cell], owner[cell], parent[cell] = hours, city, previous
            heapq.heappush(heap, (hours, cell))
    pairs = list(zip(neighbours, costs))
    while heap:
        hours, cell = heapq.heappop(heap)
        if hours > dist[cell]:
            continue
        city = owner[cell]
        for neighbour, cost in pairs:
            j = neighbour[cell]
            reached = hours + cost[cell]
            if reached < dist[j]:
                dist[j], owner[j], parent[j] = reached, city, cell
                heapq.heappush(heap, (reached, j))
    return (
        numpy.frombuffer(dist, float),
        numpy.frombuffer(owner, numpy.int64),
        numpy.frombuffer(parent, numpy.int64),
    )


def borders(dist, owner, neighbours, costs) -> list:
    found = []
    for neighbour, cost in zip(neighbours, costs):
        j = numpy.frombuffer(neighbour, numpy.int64)
        hours = dist + numpy.frombuffer(cost, float) + dist[j]
        meet = numpy.flatnonzero(
            numpy.isfinite(hours) & (owner >= 0) & (owner[j] >= 0) & (owner != owner[j])
        )
        found.append(
            numpy.column_stack(
                [
                    numpy.minimum(owner[meet], owner[j[meet]]),
                    numpy.maximum(owner[meet], owner[j[meet]]),
                    hours[meet],
                    meet,
                    j[meet],
                ]
            )
        )
    every = numpy.concatenate(found)
    every = every[numpy.lexsort((every[:, 2], every[:, 1], every[:, 0]))]
    first = numpy.ones(len(every), bool)
    first[1:] = (numpy.diff(every[:, 0]) != 0) | (numpy.diff(every[:, 1]) != 0)
    return [
        (int(a), int(b), float(hours), int(i), int(j))
        for a, b, hours, i, j in every[first]
    ]


def traced(parent, cell: int) -> list:
    cells = []
    while cell >= 0:
        cells.append(cell)
        cell = int(parent[cell])
    return cells


def edges(dist, owner, parent, neighbours, costs, ground) -> list:
    found = []
    for a, b, hours, i, j in borders(dist, owner, neighbours, costs):
        cells = traced(parent, i)[::-1] + traced(parent, j)
        if owner[i] != a:
            cells = cells[::-1]
        on_water = ground["water"][cells]
        on_river = ground["navigable"][cells]
        kind = "sea" if on_water.any() else "river" if on_river.mean() > 0.5 else "land"
        found.append({"from": a, "to": b, "hours": hours, "cells": cells, "kind": kind})
    return found


def link(links: list, edge: dict, number: int) -> None:
    links[edge["from"]].append((edge["to"], edge["hours"], number))
    links[edge["to"]].append((edge["from"], edge["hours"], number))


def reached(links: list, source: int, limit=math.inf) -> tuple:
    hours = {source: 0.0}
    via = {}
    heap = [(0.0, source)]
    while heap:
        spent, city = heapq.heappop(heap)
        if spent > hours[city]:
            continue
        for other, cost, number in links[city]:
            arrival = spent + cost
            if arrival <= limit and arrival < hours.get(other, math.inf):
                hours[other], via[other] = arrival, (city, number)
                heapq.heappush(heap, (arrival, other))
    return hours, via


# Gravity model of flows between places, after Zipf 1946's P1 P2 / D
# (https://doi.org/10.2307/2087063): T_ij ~ P_i P_j / c_ij^GRAVITY_EXPONENT,
# the exponent 2 a common later choice, not Zipf's 1. Each flow is routed
# along the cheapest chain of edges.
def traffic(found: list, populations: list) -> list:
    links = [[] for _ in populations]
    for number, edge in enumerate(found):
        link(links, edge, number)
    load = [0.0] * len(found)
    for source in range(len(populations)):
        hours, via = reached(links, source)
        for target, spent in hours.items():
            if target <= source:
                continue
            flow = populations[source] * populations[target] / spent**GRAVITY_EXPONENT
            city = target
            while city != source:
                city, number = via[city]
                load[number] += flow
    return load


def classified(found: list, load: list) -> list:
    for edge, flow in zip(found, load):
        edge["traffic"] = flow
    by_land = sorted(
        (e for e in found if e["kind"] != "sea"), key=lambda e: -e["traffic"]
    )
    for rank, edge in enumerate(by_land):
        share = rank / max(len(by_land), 1)
        edge["class"] = next(
            (name for name, top in CLASS_SHARES if share < top), "track"
        )
    by_sea = sorted(
        (e for e in found if e["kind"] == "sea"), key=lambda e: -e["traffic"]
    )
    for rank, edge in enumerate(by_sea):
        edge["class"] = "lane" if rank < LANE_SHARE * len(by_sea) else None
    return [edge for edge in found if edge["class"]]


# The greedy spanner of Althöfer, Das, Dobkin, Joseph & Soares 1993
# (https://doi.org/10.1007/BF02189308), highways and sea lanes always kept.
def without_detours(drawn: list, cities: int) -> list:
    links = [[] for _ in range(cities)]
    kept = [edge for edge in drawn if edge["class"] == "lane"]
    roads = [edge for edge in drawn if edge["class"] != "lane"]
    for edge in sorted(roads, key=lambda e: (e["class"] != "highway", e["hours"])):
        around = reached(links, edge["from"], DETOUR * edge["hours"])[0]
        if edge["class"] == "highway" or edge["to"] not in around:
            link(links, edge, len(kept))
            kept.append(edge)
    return kept[::-1]


def in_sight(start, end, lon, lat, water, grid: Grid) -> bool:
    east = (lon[end] - lon[start] + 180) % 360 - 180
    north = lat[end] - lat[start]
    samples = max(2, int(2 * math.hypot(east, north) / grid.resolution))
    share = numpy.linspace(0, 1, samples)
    x = (lon[start] + share * east + 180) % 360 - 180
    y = lat[start] + share * north
    return all(water[cell_of(grid, a, b)] for a, b in zip(x.tolist(), y.tolist()))


def straightened(cells: list, water, grid: Grid) -> list:
    wet = [number for number, cell in enumerate(cells) if water[cell]]
    if not wet:
        return cells
    first, last = wet[0], wet[-1]
    lon, lat = (axis.ravel() for axis in grid.centres())
    kept, at = [first], first
    while at < last:
        reach = next(
            k
            for k in range(last, at, -1)
            if k == at + 1 or in_sight(cells[at], cells[k], lon, lat, water, grid)
        )
        kept.append(reach)
        at = reach
    return cells[:first] + [cells[k] for k in kept] + cells[last + 1 :]


def geojson(kept: list, grid: Grid, water) -> dict:
    lon, lat = (axis.ravel() for axis in grid.centres())
    top = max((edge["traffic"] for edge in kept), default=1.0) or 1.0
    features = []
    for edge in kept:
        cells = (
            straightened(edge["cells"], water, grid)
            if edge["kind"] == "sea"
            else edge["cells"]
        )
        pieces = [
            shapely.LineString(piece).simplify(SIMPLIFY)
            for piece in rivers.parts(lon[cells], lat[cells])
        ]
        if not pieces:
            continue
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "class": edge["class"],
                    "kind": edge["kind"],
                    "traffic": round(edge["traffic"] / top, 6),
                    "hours": round(edge["hours"], 1),
                    "from": edge["from"] + 1,
                    "to": edge["to"] + 1,
                },
                "geometry": shapely.geometry.mapping(
                    pieces[0] if len(pieces) == 1 else shapely.MultiLineString(pieces)
                ),
            }
        )
    return {"type": "FeatureCollection", "features": features}


def build(
    heights, climate_dir: Path, planet: dict, out: Path, given: dict, progress=None
) -> dict:
    started = time.perf_counter()
    report = progress or (lambda done, total, label: None)
    grid = Grid(settlements.NETWORK_RESOLUTION)
    cities = json.loads((out / "cities.geojson").read_text(encoding="utf-8"))[
        "features"
    ]
    ground = terrain(heights, climate_dir, planet, grid, given)
    neighbours, costs = step_costs(ground, grid, planet["radius"])
    prepared = time.perf_counter()
    report(1, 3, "ground costed")
    dist, owner, parent = flood(
        neighbours,
        costs,
        seeds(cities, ground, grid, planet["radius"] / 1000),
        grid.width * grid.height,
    )
    flooded = time.perf_counter()
    report(2, 3, "cities' reach flooded")
    found = edges(dist, owner, parent, neighbours, costs, ground)
    load = traffic(found, [city["properties"]["population"] for city in cities])
    kept = without_detours(classified(found, load), len(cities))
    report(3, 3, "roads classified")
    (out / "roads.geojson").write_text(
        json.dumps(geojson(kept, grid, ground["water"])), encoding="utf-8"
    )
    connected = {e["from"] for e in kept} | {e["to"] for e in kept}
    summary = {
        "roads": {
            name: sum(e["class"] == name for e in kept)
            for name in ("highway", "road", "track", "lane")
        },
        "river_routes": sum(e["kind"] == "river" for e in kept),
        "unconnected": len(cities) - len(connected),
        "seconds": {
            "preparing": round(prepared - started, 1),
            "routing": round(flooded - prepared, 1),
            "edges_and_traffic": round(time.perf_counter() - flooded, 1),
        },
    }
    (out / "networks.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print("wrote", out / "networks.json")
    return summary
