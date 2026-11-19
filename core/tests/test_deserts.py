import contextlib
import io
import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy
import orogen.grid
import shapely
import shapely.geometry
from orogen import deserts

import shamash as sh
from tests.test_hydrology import GRID, PLANET, continent_with_a_bowl, write_climate
from tests.test_areas import WEST, draw_areas
from tests.worlds import quiet_logging

KOPPEN = [
    {"code": 4, "name": "BWh", "rgb": [255, 0, 0]},
    {"code": 14, "name": "Cfb", "rgb": [0, 0, 255]},
]


def wind(towards: float, speed: float = 1.0) -> list:
    return [
        speed * math.sin(math.radians(towards)),
        speed * math.cos(math.radians(towards)),
    ]


def write_desert_climate(
    folder: Path, koppen: str, summer: float, winter: float, summer_speed: float = 5.0
):
    write_climate(folder, {"mean": 25.0, "swing": 10.0, "rain": 100.0})
    coarse = orogen.grid.Grid(5.0)
    code = next(entry["code"] for entry in KOPPEN if entry["name"] == koppen)
    with contextlib.redirect_stdout(io.StringIO()):
        coarse.write(
            folder / "koppen.asc",
            numpy.full((coarse.height, coarse.width), float(code)),
        )
    (folder / "koppen.json").write_text(json.dumps(KOPPEN))
    lon, lat = coarse.centres()
    for season, towards, speed in (
        ("northern_summer", summer, summer_speed),
        ("northern_winter", winter, 5.0),
    ):
        east, north = wind(towards)
        arrows = [
            {
                "type": "Feature",
                "properties": {"speed": speed},
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[x, y], [x + east, y + north]],
                },
            }
            for x, y in zip(lon.ravel().tolist(), lat.ravel().tolist())
        ]
        (folder / "winds_{}.geojson".format(season)).write_text(
            json.dumps({"type": "FeatureCollection", "features": arrows})
        )


def sand_seas(koppen: str, summer=240.0, winter=240.0, summer_speed=5.0) -> tuple:
    with (
        tempfile.TemporaryDirectory() as tmp,
        contextlib.redirect_stdout(io.StringIO()),
    ):
        write_desert_climate(
            Path(tmp) / "climate", koppen, summer, winter, summer_speed
        )
        summary = deserts.build(
            continent_with_a_bowl(),
            Path(tmp) / "climate",
            PLANET,
            GRID,
            Path(tmp) / "out",
        )
        ergs = json.loads((Path(tmp) / "out" / "ergs.geojson").read_text())["features"]
    return summary, [feature["properties"] for feature in ergs]


class Regime(unittest.TestCase):
    def test_one_steady_wind_builds_transverse_crests_across_it(self):
        ratio, trend, kind = deserts.regime(numpy.array([wind(240.0)]))
        self.assertEqual(kind, "transverse")
        self.assertAlmostEqual(ratio, 1.0)
        self.assertEqual(trend, 150)

    def test_two_winds_wider_than_a_right_angle_build_linear_dunes_along_their_mean(
        self,
    ):
        ratio, trend, kind = deserts.regime(numpy.array([wind(0.0), wind(120.0)]))
        self.assertEqual(kind, "linear")
        self.assertAlmostEqual(ratio, 0.5)
        self.assertEqual(trend, 60)

    def test_opposed_winds_build_star_dunes(self):
        ratio, _, kind = deserts.regime(numpy.array([wind(90.0), wind(270.0)]))
        self.assertEqual(kind, "star")
        self.assertAlmostEqual(ratio, 0.0)


class SandSeas(unittest.TestCase):
    def test_a_dry_basin_holds_a_sand_sea_of_transverse_dunes(self):
        summary, ergs = sand_seas("BWh")
        self.assertGreaterEqual(summary["ergs"], 1)
        self.assertEqual({erg["dune_type"] for erg in ergs}, {"transverse"})
        self.assertEqual({erg["crest_azimuth"] for erg in ergs}, {150})
        self.assertLess(summary["erg_share_of_arid"], 0.5)

    def test_seasons_blowing_against_each_other_build_star_dunes(self):
        _, ergs = sand_seas("BWh", summer=90.0, winter=270.0)
        self.assertEqual({erg["dune_type"] for erg in ergs}, {"star"})

    def test_a_wind_twice_as_fast_weighs_eight_times_as_much(self):
        _, ergs = sand_seas("BWh", summer=0.0, winter=120.0, summer_speed=10.0)
        self.assertEqual({erg["rdp_dp"] for erg in ergs}, {0.84})
        self.assertEqual({erg["dune_type"] for erg in ergs}, {"transverse"})

    def test_neighbouring_cells_join_into_one_outline(self):
        fine = orogen.grid.Grid(0.1)
        lon, lat = fine.centres()
        block = (abs(lon - 13.3) < 1) & (abs(lat - 7.7) < 1)
        outlines = deserts.outlines(block, fine, PLANET["radius"])
        self.assertEqual(len(outlines), 1)
        self.assertEqual(outlines[0][0].geom_type, "Polygon")

    def test_a_humid_climate_has_no_sand_seas(self):
        summary, ergs = sand_seas("Cfb")
        self.assertEqual((summary["ergs"], ergs), (0, []))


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
            GRID.write_png16(
                terrain / "dem.png", continent_with_a_bowl(), -11200.0, 9200.0
            )
        (terrain / "dem.json").write_text(json.dumps({"elevation": [-11200.0, 9200.0]}))
        write_desert_climate(
            sh.services.climate.climate_directory(self.directory, "earth"),
            "BWh",
            240.0,
            240.0,
        )

    def build(self) -> list:
        with sh.god.scope(), contextlib.redirect_stdout(io.StringIO()):
            sh.services.Worldloader().load(sh.services.BaseService.default_world_path())
            return sh.services.DesertService().build(self.directory)

    def test_the_sand_seas_are_drawn_on_a_locked_guide_layer(self):
        self.assertIn("earth", self.build())
        document = sh.services.svg.read(
            self.directory / "earth" / "inkscape" / "map.svg"
        )
        layer = next(
            element
            for element in document.iter()
            if element.get("id") == "shamash-deserts"
        )
        self.assertEqual(
            layer.get("{%s}insensitive" % sh.services.svg.SODIPODI), "true"
        )
        crests = next(
            element
            for element in layer.iter()
            if element.get("id") == "shamash-deserts-crests-path"
        )
        self.assertTrue(crests.get("d", "").startswith("M"))
        self.assertIn("shamash-deserts", sh.services.svg.generated_layers(document))

    def found(self) -> tuple:
        out = sh.services.deserts.deserts_directory(self.directory, "earth")
        return tuple(
            json.loads((out / name).read_text())["features"]
            for name in ("ergs.geojson", "crests.geojson")
        )

    def test_an_area_keeps_the_sand_seas_outside_it_and_numbers_new_ones_after(self):
        self.build()
        whole = next(f for f in self.found()[0] if f["properties"]["erg"] == 1)
        draw_areas(self.directory, "earth", WEST)
        sh.services.cartography.set_body_settings(
            self.directory, "earth", "deserts", {"area": 1}
        )
        climate = sh.services.climate.climate_directory(self.directory, "earth")
        write_desert_climate(climate, "Cfb", 240.0, 240.0)
        self.build()
        kept, kept_crests = self.found()
        west = shapely.Polygon(WEST[0])
        for feature in kept + kept_crests:
            self.assertFalse(
                shapely.geometry.shape(feature["geometry"]).intersects(
                    west.buffer(-1e-9)
                )
            )
        self.assertEqual([f["properties"]["erg"] for f in kept], [1, 3])
        share = kept[0]["properties"]["area_km2"] / whole["properties"]["area_km2"]
        self.assertAlmostEqual(share, 0.5, delta=0.1)
        write_desert_climate(climate, "BWh", 240.0, 240.0)
        self.build()
        ergs, crests = self.found()
        self.assertEqual(ergs[:2], kept)
        self.assertEqual([f["properties"]["erg"] for f in ergs], [1, 3, 4, 5])
        self.assertEqual({f["properties"]["erg"] for f in crests}, {1, 3, 4, 5})
        summary = json.loads(
            (
                sh.services.deserts.deserts_directory(self.directory, "earth")
                / "deserts.json"
            ).read_text()
        )
        self.assertEqual(summary["ergs"], 4)
        self.assertEqual(
            summary["erg_km2"], sum(f["properties"]["area_km2"] for f in ergs)
        )

    def test_a_body_without_a_climate_is_left_out(self):
        for path in sh.services.climate.climate_directory(
            self.directory, "earth"
        ).iterdir():
            path.unlink()
        self.assertEqual(self.build(), [])
