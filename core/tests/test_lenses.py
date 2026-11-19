import unittest

import shamash as sh
from tests.worlds import computed, quiet_logging, seed_world


class Lenses(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def test_seasons_follow_the_tilt(self):
        with computed():
            year = sh.services.lenses.seasons("earth")
        latitudes, table = year["latitudes"], year["insolation"]
        self.assertEqual((len(table), len(table[0])), (year["steps"], len(latitudes)))
        self.assertAlmostEqual(year["tilt"], 23.44, places=2)
        north, equator, south = (
            latitudes.index(90.0),
            latitudes.index(0.0),
            latitudes.index(-90.0),
        )
        june = min(
            range(year["steps"]), key=lambda i: abs(year["solar_longitude"][i] - 90)
        )
        self.assertGreater(table[june][north], table[june][equator])
        self.assertEqual(table[june][south], 0)
        march = min(range(year["steps"]), key=lambda i: abs(year["solar_longitude"][i]))
        for lat in (30.0, 60.0):
            with self.subTest(latitude=lat):
                north_value, south_value = (
                    table[march][latitudes.index(lat)],
                    table[march][latitudes.index(-lat)],
                )
                self.assertAlmostEqual(
                    north_value, south_value, delta=0.06 * north_value
                )

    def test_without_tilt_the_hemispheres_mirror_all_year(self):
        world = seed_world()
        for entity in world["world"]["entities"]:
            if entity["id"] == "earth":
                entity["axial_tilt"] = {"value": 0.0, "unit": "deg"}
        with computed(world):
            year = sh.services.lenses.seasons("earth")
        for row in year["insolation"][::12]:
            self.assertEqual(
                [round(v, 6) for v in row], [round(v, 6) for v in reversed(row)]
            )

    def test_the_air_dims_the_blue_and_leaves_reflect_their_colour(self):
        with computed():
            biosphere = next(
                key
                for key, e in sh.god.world.items()
                if type(e).__name__ == "Biosphere"
            )
            spectra = sh.services.lenses.plant_colour(biosphere)
        wavelengths = spectra["wavelengths_nm"]
        blue = min(range(len(wavelengths)), key=lambda i: abs(wavelengths[i] - 450))
        self.assertLess(spectra["surface"][blue], spectra["top_of_atmosphere"][blue])
        reflectance = spectra["leaf_reflectance"]
        visible = [i for i, w in enumerate(wavelengths) if w < 700]
        peak = wavelengths[max(visible, key=lambda i: reflectance[i])]
        self.assertTrue(500 < peak < 600, peak)
