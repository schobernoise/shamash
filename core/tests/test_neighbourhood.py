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


if __name__ == "__main__":
    unittest.main()
