import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import numpy
import orogen.grid
from orogen import lights, networks, settlements, suitability

import shamash as sh
from tests.test_hydrology import PLANET
from tests.test_areas import draw_areas
from tests.worlds import point_wkb, quiet_logging, write_gpkg

GRID = orogen.grid.Grid(1.0)
FINE = orogen.grid.Grid(0.25)
DRY_SIDE = [[[0.0, -40.0], [60.0, -40.0], [60.0, 40.0], [0.0, 40.0], [0.0, -40.0]]]
SETTINGS = {"cities": 20, "largest": 1e6, "zipf": 1.0, "spacing": 800.0, "seed": 0}


def west_half_better() -> numpy.ndarray:
    lon, lat = GRID.centres()
    land = (abs(lon) < 60) & (abs(lat) < 40)
    return numpy.where(land, numpy.where(lon < 0, 1.0, 0.05), 0.0).ravel()


def placed(score, fixed=(), **changes) -> list:
    return settlements.place(
        score, GRID, PLANET["radius"], {**SETTINGS, **changes}, list(fixed)
    )[0]


def continent() -> numpy.ndarray:
    lon, lat = FINE.centres()
    return numpy.where((abs(lon) < 40) & (abs(lat) < 30), 200.0, -2000.0)


def write_climate(folder: Path) -> None:
    coarse = orogen.grid.Grid(5.0)
    lon, _ = coarse.centres()
    folder.mkdir(parents=True, exist_ok=True)
    with contextlib.redirect_stdout(io.StringIO()):
        for name, value in (
            ("temperature_mean_c", numpy.full(lon.shape, 15.0)),
            ("temperature_warmest_c", numpy.full(lon.shape, 22.0)),
            ("temperature_coldest_c", numpy.full(lon.shape, 8.0)),
            ("precipitation_mm", numpy.where(lon < 0, 1200.0, 60.0)),
            ("koppen", numpy.full(lon.shape, 14.0)),
        ):
            coarse.write(folder / "{}.asc".format(name), value)
    (folder / "koppen.json").write_text(
        json.dumps([{"code": 14, "name": "Cfb", "rgb": [0, 0, 255]}])
    )
    (folder / "planet.json").write_text(json.dumps(PLANET))


class Sizes(unittest.TestCase):
    def test_zipf_halves_the_second_and_thirds_the_third(self):
        self.assertEqual(
            settlements.zipf(4, 1200.0, 1.0).tolist(), [1200.0, 600.0, 400.0, 300.0]
        )

    def test_a_steeper_exponent_shrinks_the_ranks_faster(self):
        self.assertEqual(
            settlements.zipf(3, 900.0, 2.0).tolist(), [900.0, 225.0, 100.0]
        )

    def test_a_fixed_population_takes_the_nearest_rank_and_none_the_largest(self):
        pinned, remaining = settlements.ranked(
            [1200.0, 600.0, 400.0, 300.0],
            [{"name": "a", "population": 390.0}, {"name": "b", "population": None}],
        )
        self.assertEqual(
            [(c["name"], p) for c, p in pinned], [("a", 390.0), ("b", 1200.0)]
        )
        self.assertEqual(remaining, [600.0, 300.0])


class Placement(unittest.TestCase):
    def test_no_city_sits_inside_the_market_of_a_larger_one(self):
        cities = placed(west_half_better())
        for i, big in enumerate(cities):
            radius = settlements.market_radius(big["population"], 1e6, 800.0)
            for small in cities[i + 1 :]:
                km = orogen.grid.great_circle(
                    big["lon"], big["lat"], small["lon"], small["lat"], 6371.0
                )
                self.assertGreaterEqual(km, radius)

    def test_cities_go_where_the_land_is_better(self):
        cities = placed(west_half_better(), cities=30, spacing=300.0)
        self.assertGreater(sum(c["lon"] < 0 for c in cities), 24)

    def test_a_fixed_city_keeps_its_place_name_and_population(self):
        fixed = {"lon": 20.5, "lat": 10.5, "name": "Ur", "population": 700000.0}
        cities = placed(west_half_better(), [fixed])
        kept = [c for c in cities if c["fixed"]]
        self.assertEqual(len(kept), 1)
        self.assertEqual(
            (kept[0]["lon"], kept[0]["lat"], kept[0]["name"], kept[0]["population"]),
            (20.5, 10.5, "Ur", 700000.0),
        )
        self.assertEqual(len(cities), 20)

    def test_the_seed_moves_the_cities(self):
        first = [(c["lon"], c["lat"]) for c in placed(west_half_better(), seed=1)]
        second = [(c["lon"], c["lat"]) for c in placed(west_half_better(), seed=2)]
        self.assertNotEqual(first, second)

    def test_more_fixed_cities_than_cities_is_refused(self):
        fixed = [{"lon": 0.5, "lat": 0.5, "name": None, "population": None}] * 3
        with self.assertRaises(ValueError):
            placed(west_half_better(), fixed, cities=2)


class Suitability(unittest.TestCase):
    def climate(self, mean, swing, rain) -> dict:
        return {
            "temperature_mean_c": numpy.array([mean]),
            "temperature_warmest_c": numpy.array([mean + swing]),
            "temperature_coldest_c": numpy.array([mean - swing]),
            "precipitation_mm": numpy.array([rain]),
        }

    def test_only_warm_and_wet_land_is_fully_cultivable(self):
        self.assertEqual(
            float(suitability.cultivable(self.climate(18, 8, 1200))[0]), 1.0
        )
        self.assertEqual(
            float(suitability.cultivable(self.climate(-8, 6, 1200))[0]), 0.0
        )
        self.assertEqual(float(suitability.cultivable(self.climate(25, 5, 40))[0]), 0.0)

    def test_an_unknown_factor_is_refused(self):
        found = {"habitable": numpy.ones(3, bool), "fertile": numpy.ones(3)}
        with self.assertRaises(ValueError):
            suitability.score(found, {"fertile": 1.0, "gold": 1.0})

    def test_water_and_ice_score_nothing(self):
        found = {"habitable": numpy.array([True, False]), "fertile": numpy.ones(2)}
        self.assertEqual(suitability.score(found, {"fertile": 1.0})[1], 0.0)


def ground(heights, relief=None, water=None, navigable=None) -> dict:
    flat = heights.ravel()
    land = flat > 0
    return {
        "heights": numpy.maximum(flat, 0),
        "relief": numpy.zeros(flat.size) if relief is None else relief.ravel(),
        "land": land,
        "water": ~land if water is None else water.ravel(),
        "ice": numpy.zeros(flat.size, bool),
        "navigable": (
            numpy.zeros(flat.size, bool) if navigable is None else navigable.ravel()
        ),
    }


def city(lon, lat, population=1000.0, port=False) -> dict:
    return {
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
        "properties": {"population": population, "port": port},
    }


def routed(found: dict, cities: list) -> list:
    neighbours, costs = networks.step_costs(found, GRID, PLANET["radius"])
    dist, owner, parent = networks.flood(
        neighbours,
        costs,
        networks.seeds(cities, found, GRID, PLANET["radius"] / 1000),
        GRID.width * GRID.height,
    )
    return networks.edges(dist, owner, parent, neighbours, costs, found)


def ridge_with_a_gap() -> tuple:
    lon, lat = GRID.centres()
    land = (abs(lon) < 40) & (abs(lat) < 40)
    ridge = (abs(lon) < 2) & ~((lat > -16) & (lat < -12))
    heights = numpy.where(land, numpy.where(ridge, 3000.0, 200.0), -1000.0)
    return heights, numpy.where(ridge, 1000.0, 0.0)


class Routing(unittest.TestCase):
    def test_a_road_takes_the_gap_rather_than_the_ridge(self):
        heights, relief = ridge_with_a_gap()
        found = routed(ground(heights, relief), [city(-10.5, 10.5), city(10.5, 10.5)])
        self.assertEqual(len(found), 1)
        lon, lat = (axis.ravel() for axis in GRID.centres())
        crossing = [c for c in found[0]["cells"] if abs(lon[c]) < 2]
        self.assertTrue(all(-16 < lat[c] < -12 for c in crossing))

    def test_every_road_runs_cell_to_neighbouring_cell_between_its_cities(self):
        heights, relief = ridge_with_a_gap()
        cities = [city(-10.5, 10.5), city(10.5, 10.5), city(0.5, -30.5)]
        steps = [GRID.neighbour(dr, dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1)]
        for edge in routed(ground(heights, relief), cities):
            ends = [
                networks.cell_of(GRID, *cities[k]["geometry"]["coordinates"])
                for k in (edge["from"], edge["to"])
            ]
            self.assertEqual([edge["cells"][0], edge["cells"][-1]], ends)
            for a, b in zip(edge["cells"], edge["cells"][1:]):
                self.assertIn(b, {int(step[a]) for step in steps})

    def test_a_navigable_river_is_quicker_than_the_road_beside_it(self):
        lon, lat = GRID.centres()
        heights = numpy.where((abs(lon) < 40) & (abs(lat) < 40), 200.0, -1000.0)
        river = (abs(lat - 0.5) < 0.5) & (abs(lon) < 30)
        pair = [city(-20.5, 0.5), city(20.5, 0.5)]
        dry = routed(ground(heights), pair)[0]
        wet = routed(ground(heights, navigable=river), pair)[0]
        self.assertLess(wet["hours"], dry["hours"] / 2)
        self.assertEqual(wet["kind"], "river")

    def test_islands_meet_only_by_sea_and_only_with_sea_lanes(self):
        lon, lat = GRID.centres()
        heights = numpy.where(
            (abs(lat) < 5) & ((abs(lon + 15) < 5) | (abs(lon - 15) < 5)), 100.0, -1000.0
        )
        ports = [city(-10.5, 0.5, port=True), city(10.5, 0.5, port=True)]
        with_lanes = routed(ground(heights), ports)
        self.assertEqual([edge["kind"] for edge in with_lanes], ["sea"])
        without = routed(ground(heights, water=numpy.zeros(heights.shape, bool)), ports)
        self.assertEqual(without, [])
        landlocked = [city(-10.5, 0.5), city(10.5, 0.5)]
        self.assertEqual(routed(ground(heights), landlocked), [])

    def test_gravity_loads_the_link_between_the_two_big_cities_most(self):
        found = [
            {"from": 0, "to": 1, "hours": 10.0},
            {"from": 1, "to": 2, "hours": 10.0},
        ]
        load = networks.traffic(found, [1000.0, 1000.0, 10.0])
        self.assertGreater(load[0], 10 * load[1])
        self.assertAlmostEqual(load[1], (1000 * 10 / 100) + (1000 * 10 / 400))


def factor_grid(**values) -> dict:
    size = GRID.width * GRID.height
    found = {name: numpy.zeros(size) for name in suitability.FACTORS}
    found.update(values)
    found["habitable"] = numpy.ones(size, bool)
    return found


class Objects(unittest.TestCase):
    def steep_east(self) -> dict:
        lon, _ = GRID.centres()
        return factor_grid(steep=numpy.where(lon > 0, 1.0, 0.0).ravel())

    def test_objects_follow_their_recipe(self):
        recipe = {"count": 20, "spacing": 300.0, "weights": {"steep": 2.0}}
        placed = settlements.place_objects(
            self.steep_east(), GRID, PLANET["radius"], {"mines": recipe}, 0, []
        )
        self.assertEqual(len(placed), 20)
        self.assertGreater(sum(item["lon"] > 0 for item in placed), 17)

    def test_objects_keep_their_spacing_and_kinds_are_independent(self):
        recipes = {
            "mines": {"count": 15, "spacing": 900.0, "weights": {"steep": 1.0}},
            "forts": {"count": 15, "spacing": 900.0, "weights": {"steep": 1.0}},
        }
        placed = settlements.place_objects(
            self.steep_east(), GRID, PLANET["radius"], recipes, 0, []
        )
        for kind in recipes:
            same = [item for item in placed if item["kind"] == kind]
            for i, a in enumerate(same):
                for b in same[i + 1 :]:
                    km = orogen.grid.great_circle(
                        a["lon"], a["lat"], b["lon"], b["lat"], 6371.0
                    )
                    self.assertGreaterEqual(km, 900.0)
        self.assertEqual({item["kind"] for item in placed}, set(recipes))

    def test_adding_a_kind_moves_no_other_kind(self):
        mines = {"count": 6, "spacing": 300.0, "weights": {"steep": 1.0}}
        alone = settlements.place_objects(
            self.steep_east(), GRID, PLANET["radius"], {"mines": mines}, 0, []
        )
        both = settlements.place_objects(
            self.steep_east(),
            GRID,
            PLANET["radius"],
            {"forts": dict(mines), "mines": mines},
            0,
            [],
        )
        self.assertEqual(alone, [item for item in both if item["kind"] == "mines"])
        forts = [(i["lon"], i["lat"]) for i in both if i["kind"] == "forts"]
        self.assertNotEqual(forts, [(i["lon"], i["lat"]) for i in alone])

    def test_the_city_factor_draws_objects_to_cities(self):
        cities = [{"lon": 30.5, "lat": 10.5}]
        recipe = {"count": 5, "spacing": 0.0, "weights": {"city": 3.0}}
        placed = settlements.place_objects(
            factor_grid(), GRID, PLANET["radius"], {"inns": recipe}, 0, cities
        )
        for item in placed:
            self.assertLess(
                orogen.grid.great_circle(item["lon"], item["lat"], 30.5, 10.5, 6371.0),
                3 * suitability.CITY_REACH,
            )


class Lights(unittest.TestCase):
    def city(self, lon, lat, population) -> dict:
        return {
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {"population": population},
        }

    def test_cities_glow_by_population_and_the_dark_stays_dark(self):
        rgba = lights.image(
            [self.city(0.0, 0.0, 1e6), self.city(90.0, 0.0, 1e4)],
            [],
            3600,
            PLANET["radius"],
        )
        alpha = rgba[..., 3]
        big, small = alpha[900, 1800], alpha[900, 2700]
        self.assertGreater(big, small)
        self.assertGreater(small, 0)
        self.assertEqual(alpha[900, 900], 0)
        self.assertGreater(
            (alpha[:, 1700:1900] > 0).sum(), (alpha[:, 2600:2800] > 0).sum()
        )


class Service(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / "earth"
        with sh.god.scope(), contextlib.redirect_stdout(io.StringIO()):
            sh.services.Worldloader().load(sh.services.BaseService.default_world_path())
            sh.services.CartographyService().init_project(
                "earth", self.directory, width=720, moon_width=360
            )
            terrain = sh.services.terrain.terrain_directory(self.directory, "earth")
            terrain.mkdir(parents=True)
            FINE.write_png16(terrain / "dem.png", continent(), -11200.0, 9200.0)
        (terrain / "dem.json").write_text(json.dumps({"elevation": [-11200.0, 9200.0]}))
        write_climate(sh.services.climate.climate_directory(self.directory, "earth"))

    def build(self) -> list:
        with sh.god.scope(), contextlib.redirect_stdout(io.StringIO()):
            sh.services.Worldloader().load(sh.services.BaseService.default_world_path())
            return sh.services.NetworkService().build(self.directory)

    def cities(self) -> list:
        path = sh.services.networks.networks_directory(self.directory, "earth")
        return json.loads((path / "cities.geojson").read_text())["features"]

    def test_cities_settle_the_wet_side_and_are_drawn_on_a_locked_layer(self):
        self.assertEqual(self.build(), ["earth"])
        cities = self.cities()
        self.assertEqual(len(cities), 100)
        west = sum(c["geometry"]["coordinates"][0] < 0 for c in cities)
        self.assertGreater(west, 80)
        document = sh.services.svg.read(
            self.directory / "earth" / "inkscape" / "map.svg"
        )
        layer = next(e for e in document.iter() if e.get("id") == "shamash-networks")
        drawn = {e.get("id") for e in layer.iter()}
        self.assertIn("shamash-networks-highway-path", drawn)
        night = sh.services.svg.channel(document, "night")
        self.assertIn(
            sh.services.networks.NIGHT_IMAGE_ID, {e.get("id") for e in night.iter()}
        )
        roads = sh.services.networks.networks_directory(self.directory, "earth")
        routes = json.loads((roads / "roads.geojson").read_text())["features"]
        self.assertTrue(routes)
        self.assertEqual(
            layer.get("{%s}insensitive" % sh.services.svg.SODIPODI), "true"
        )

    def test_a_city_drawn_in_the_gpkg_is_kept(self):
        write_gpkg(
            sh.services.networks.fixed_cities_path(self.directory, "earth"),
            "cities",
            [(point_wkb(30.125, -10.125), {"name": "Eridu", "population": None})],
            ("name", "population"),
        )
        self.build()
        kept = [c for c in self.cities() if c["properties"]["fixed"]]
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]["properties"]["name"], "Eridu")
        self.assertEqual(kept[0]["properties"]["rank"], 1)
        self.assertEqual(kept[0]["geometry"]["coordinates"], [30.125, -10.125])

    def area_run(self, **settings) -> None:
        if not sh.services.areas.areas_path(self.directory, "earth").is_file():
            draw_areas(self.directory, "earth", DRY_SIDE)
        sh.services.cartography.set_body_settings(
            self.directory, "earth", "networks", {"area": 1, **settings}
        )
        self.build()

    def test_an_area_places_new_cities_only_inside_and_keeps_the_rest(self):
        self.build()
        before = self.cities()

        def side(cities, east):
            return sorted(
                (
                    tuple(c["geometry"]["coordinates"]),
                    c["properties"]["population"],
                    c["properties"]["name"],
                )
                for c in cities
                if (c["geometry"]["coordinates"][0] > 0) == east
            )

        self.area_run(cities=5, seed=1, largest=50000)
        after = self.cities()
        self.assertEqual(side(after, False), side(before, False))
        self.assertEqual(len(side(after, True)), 5)
        self.assertNotEqual(side(after, True), side(before, True))
        self.assertEqual(
            [c["properties"]["rank"] for c in after], list(range(1, len(after) + 1))
        )
        roads = sh.services.networks.networks_directory(self.directory, "earth")
        routes = json.loads((roads / "roads.geojson").read_text())["features"]
        ends = {r["properties"]["from"] for r in routes} | {
            r["properties"]["to"] for r in routes
        }
        east_ranks = {
            c["properties"]["rank"]
            for c in after
            if c["geometry"]["coordinates"][0] > 0
        }
        self.assertTrue(ends & east_ranks)

    def test_a_fixed_city_outside_the_area_is_placed_once(self):
        self.build()
        write_gpkg(
            sh.services.networks.fixed_cities_path(self.directory, "earth"),
            "cities",
            [(point_wkb(-30.125, -10.125), {"name": "Eridu", "population": 5e5})],
            ("name", "population"),
        )
        for _ in range(2):
            self.area_run(cities=5)
            eridu = [c for c in self.cities() if c["properties"]["name"] == "Eridu"]
            self.assertEqual(len(eridu), 1)
            self.assertEqual(eridu[0]["geometry"]["coordinates"], [-30.125, -10.125])

    def test_objects_from_map_yml_are_placed_and_drawn(self):
        manifest = sh.services.cartography.manifest_path(self.directory, "earth")
        text = manifest.read_text().replace(
            "objects: {}\n",
            "objects:\n  mines: {count: 4, spacing: 200, weights: {flat: 1}}\n",
        )
        manifest.write_text(text)
        self.build()
        placed = sh.services.networks.networks_directory(self.directory, "earth")
        found = json.loads((placed / "objects.geojson").read_text())["features"]
        self.assertEqual(len(found), 4)
        document = sh.services.svg.read(
            self.directory / "earth" / "inkscape" / "map.svg"
        )
        self.assertIn(
            "shamash-networks-objects-path", {e.get("id") for e in document.iter()}
        )

    def test_bad_object_recipes_are_refused(self):
        manifest = sh.services.cartography.manifest_path(self.directory, "earth")
        original = manifest.read_text()
        for recipe in (
            "{count: 4, spacing: 200, weights: {gold: 1}}",
            "{count: 0, spacing: 200, weights: {flat: 1}}",
            "{count: 4, spacing: -1, weights: {flat: 1}}",
            "{count: 4, weights: {flat: 1}}",
            "{count: 4, spacing: 200, weights: {}}",
        ):
            manifest.write_text(
                original.replace(
                    "objects: {}\n",
                    "objects:\n  mines: {}\n".format(recipe),
                )
            )
            with (
                self.subTest(recipe=recipe),
                self.assertRaises(sh.core.exceptions.MapProjectError),
            ):
                sh.services.cartography.read_manifest(self.directory)

    def test_bad_network_settings_are_refused(self):
        for values in (
            {"cities": 0},
            {"cities": 2.5},
            {"zipf": 0.0},
            {"largest": -1.0},
        ):
            with (
                self.subTest(values=values),
                self.assertRaises(sh.core.exceptions.MapProjectError),
            ):
                sh.services.cartography.set_body_settings(
                    self.directory, "earth", "networks", values
                )
