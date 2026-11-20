import unittest

import shamash as sh
from tests.worlds import quiet_logging

neighbourhood = sh.services.neighbourhood
KPC = 1e3 * 3.0857e16


def galaxy(entity_id: str):
    return sh.god.summons(entity_id)


class LocalGroup(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.enterContext(sh.god.scope())
        sh.services.Worldloader().load(sh.services.BaseService.default_world_path())

    def test_puts_the_solar_system_in_the_milky_way(self):
        neighbourhood.add_local_group()
        self.assertEqual(sh.god.summons("sol").parent_galaxy, "milky_way")
        self.assertEqual(galaxy("milky_way").solar_systems, ["sol"])
        self.assertEqual(galaxy("m31").solar_systems, [])

    def test_distances_from_home_match_the_catalogue(self):
        neighbourhood.add_local_group()
        for entity_id, catalogue_kpc in (("m31", 787), ("lmc", 50), ("ic_1613", 758)):
            with self.subTest(galaxy=entity_id):
                distance = galaxy(entity_id).distance_from_home / KPC
                self.assertAlmostEqual(distance, catalogue_kpc, delta=1)

    def test_adding_twice_adds_nothing_more(self):
        first = neighbourhood.add_local_group()
        galaxy("m31").x = 0.0
        self.assertEqual(len(first), 7)
        self.assertEqual(neighbourhood.add_local_group(), [])
        self.assertEqual(galaxy("m31").x, 0.0)

    def test_keeps_a_star_in_its_own_galaxy(self):
        neighbourhood.add_local_group()
        sh.god.summons("sol").parent_galaxy = "m31"
        neighbourhood.add_local_group()
        self.assertEqual(sh.god.summons("sol").parent_galaxy, "m31")

    def test_the_home_galaxy_cannot_be_deleted_from_under_its_stars(self):
        neighbourhood.add_local_group()
        with self.assertRaises(sh.core.exceptions.EntityHasDependentsError):
            sh.services.EditService().delete("milky_way")

    def test_no_distance_without_exactly_one_home(self):
        neighbourhood.add_local_group()
        sh.god.summons("sol").parent_galaxy = None
        with self.assertRaises(sh.core.exceptions.MissingModelDataError):
            galaxy("m31").distance_from_home
        sh.services.CreateService().create(
            "Star", values={"mass": "1:MSol", "current_age": "1:Gyr"}, entity_id="b"
        )
        sh.god.summons("b").parent_galaxy = "m31"
        sh.god.summons("sol").parent_galaxy = "milky_way"
        with self.assertRaises(sh.core.exceptions.MissingModelDataError):
            galaxy("lmc").distance_from_home


def in_units(value, unit):
    return sh.utils.units.from_si(value, unit)


class GalacticPlace(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.enterContext(sh.god.scope())
        sh.services.Worldloader().load(sh.services.BaseService.default_world_path())
        neighbourhood.add_local_group()
        self.sol = sh.god.summons("sol")

    def test_sol_gets_the_suns_place(self):
        units = sh.utils.units
        self.assertAlmostEqual(
            in_units(self.sol.galactic_radius, units.LengthUnit.KPC), 8.178
        )
        self.assertAlmostEqual(
            in_units(self.sol.galactic_height, units.LengthUnit.PC), 20.8
        )
        self.assertAlmostEqual(
            in_units(self.sol.galactic_azimuth, units.AngleUnit.DEG), 180
        )

    def test_sol_orbits_the_milky_way_at_its_tully_fisher_speed(self):
        units = sh.utils.units
        year = in_units(self.sol.galactic_year, units.TimeUnit.MYR)
        density = in_units(
            self.sol.local_stellar_surface_density, units.SurfaceDensityUnit.MSOL_PC2
        )
        self.assertAlmostEqual(year, 264.9, delta=0.5)
        self.assertAlmostEqual(density, 61.6, delta=0.2)
        self.assertAlmostEqual(
            in_units(self.sol.galactic_centre_distance, units.LengthUnit.KPC),
            8.17803,
            places=4,
        )

    def test_each_readout_is_missing_without_its_input(self):
        sh.god.summons("milky_way").scale_length = None
        with self.assertRaises(sh.core.exceptions.MissingModelDataError):
            self.sol.local_stellar_surface_density
        self.sol.galactic_radius = None
        with self.assertRaises(sh.core.exceptions.MissingModelDataError):
            self.sol.galactic_year
        self.sol.parent_galaxy = None
        with self.assertRaises(sh.core.exceptions.MissingModelDataError):
            self.sol.galactic_centre_distance

    def test_only_the_first_unplaced_star_gets_the_suns_place(self):
        with sh.god.scope():
            sh.services.Worldloader().load(sh.services.BaseService.default_world_path())
            sh.services.CreateService().create(
                "Star", values={"mass": "1:MSol", "current_age": "1:Gyr"}, entity_id="b"
            )
            neighbourhood.add_local_group()
            self.assertIsNotNone(sh.god.summons("sol").galactic_radius)
            self.assertEqual(sh.god.summons("b").parent_galaxy, "milky_way")
            self.assertIsNone(sh.god.summons("b").galactic_radius)

    def test_a_star_created_on_a_galaxy_is_one_of_its_solar_systems(self):
        sh.services.CreateService().create(
            "Star",
            parent_id="milky_way",
            values={"mass": "1:MSol", "current_age": "1:Gyr"},
            entity_id="b",
        )
        self.assertEqual(sh.god.summons("b").parent_galaxy, "milky_way")
        self.assertEqual(galaxy("milky_way").solar_systems, ["sol", "b"])

    def test_a_star_with_a_place_keeps_it(self):
        with sh.god.scope():
            sh.services.Worldloader().load(sh.services.BaseService.default_world_path())
            sh.god.summons("sol").galactic_radius = 3.0
            neighbourhood.add_local_group()
            self.assertEqual(sh.god.summons("sol").galactic_radius, 3.0)
            self.assertIsNone(sh.god.summons("sol").galactic_height)


class Choices(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        self.enterContext(sh.god.scope())

    def test_a_morphology_outside_the_hubble_types_is_refused(self):
        galaxy = {"type": "Galaxy", "id": "g", "mass": 1e40, "morphology": "Sx"}
        with self.assertRaises(sh.core.exceptions.InvalidChoiceError):
            sh.services.Worldloader().load_data({"world": {"entities": [galaxy]}})

    def test_spiral_arms_are_set_as_a_whole_number(self):
        galaxy = {"type": "Galaxy", "id": "g", "mass": 1e40}
        sh.services.Worldloader().load_data({"world": {"entities": [galaxy]}})
        sh.services.EditService().set_fields("g", {"spiral_arms": "3"})
        self.assertEqual(sh.god.summons("g").spiral_arms, 3)
        with self.assertRaises(sh.core.exceptions.InvalidValueError):
            sh.services.EditService().set_fields("g", {"spiral_arms": "2.5"})

    def test_spiral_arms_load_only_as_a_whole_number(self):
        for arms, loaded in ((3.0, 3), (4, 4)):
            with sh.god.scope():
                galaxy = {
                    "type": "Galaxy",
                    "id": "g",
                    "mass": 1e40,
                    "spiral_arms": arms,
                }
                sh.services.Worldloader().load_data({"world": {"entities": [galaxy]}})
                self.assertEqual(sh.god.summons("g").spiral_arms, loaded)
                self.assertIs(type(sh.god.summons("g").spiral_arms), int)
        galaxy = {"type": "Galaxy", "id": "g", "mass": 1e40, "spiral_arms": 3.5}
        with self.assertRaises(sh.core.exceptions.InvalidValueError):
            sh.services.Worldloader().load_data({"world": {"entities": [galaxy]}})


if __name__ == "__main__":
    unittest.main()
