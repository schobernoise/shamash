"""The `create` verb's domain logic: what may host what, and what it refuses.

The legality rule is the part worth pinning hardest. It names no entity
type -- each parent-pointing field declares what the child reads off its
parent -- so these tests assert the *consequences* of the declarations, and
one of them asserts that the consequences move when the models do.
"""

import unittest
from unittest import mock

import shamash as sh
from shamash.services.create.service import legal_parent_types
from tests.worlds import computed, quiet_logging, scripted

ATMOSPHERE = {"atm_composition": {"o_2": 21.0}, "atmospheric_pressure": 101325.0}


class ParentRules(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def test_a_parent_that_cannot_host_the_child_is_refused(self):
        cases = {
            "an atmosphere on a star": ("Atmosphere", "sol", "surface_temperature"),
            "an orbit on an atmosphere": ("Orbit", "earth_atmosphere", "mass"),
            "a biosphere on a moon": ("Biosphere", "earth_moon_1", "parent_star"),
            "a moon on a star": ("Moon", "sol", "parent_star"),
        }
        for label, (entity_type, parent, missing) in cases.items():
            with self.subTest(case=label), computed():
                service = sh.services.CreateService(ask=scripted())
                with self.assertRaises(sh.core.exceptions.InvalidParentError) as caught:
                    service.create(entity_type, parent)
                self.assertIn(missing, caught.exception.details["missing"])

    def test_a_legal_parent_is_accepted(self):
        """Earth already has an atmosphere, so this also shows the order:
        the parent rule is decided first, and only then is the conflict
        worth asking about.
        """
        with computed():
            entity = sh.services.CreateService(ask=scripted(conflict="replace")).create(
                "Atmosphere", "earth", values=ATMOSPHERE
            )
            self.assertEqual(entity.parent_moon_or_planet, "earth")

    def test_the_rule_follows_the_models(self):
        """The whole point of declaring a capability rather than a type list:
        the day a Moon can compute a surface_temperature, moon atmospheres
        become legal and the refusal stops being produced, with nothing here
        or in the rule to update.
        """
        field = sh.utils.parent_fields(sh.models.Atmosphere)[0]
        self.assertEqual(legal_parent_types(field), ["Planet"])
        with mock.patch.object(
            sh.models.Moon,
            "surface_temperature",
            property(lambda self: (0.0, 0.0)),
            create=True,
        ):
            self.assertEqual(legal_parent_types(field), ["Moon", "Planet"])
        self.assertEqual(legal_parent_types(field), ["Planet"])

    def test_an_unknown_type_lists_the_ones_that_exist(self):
        with computed():
            with self.assertRaises(sh.core.exceptions.UnknownEntityTypeError) as caught:
                sh.services.CreateService(ask=scripted()).create("Dragon", "earth")
        self.assertIn("Star", str(caught.exception))


class Backrefs(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def test_a_new_moon_reaches_its_planets_tidal_total(self):
        """`Planet.moons` is the one back-reference that is not cosmetic:
        max_total_tidal_forces sums over it, so a moon missing from the list
        is a planet reporting a tidal force quietly too low.
        """
        with computed():
            earth = sh.god.summons("earth")
            before = earth.max_total_tidal_forces
            sh.services.CreateService(
                ask=scripted(orbit="*new*", strategy="add", semi_major_axis="500000:km")
            ).create(
                "Moon",
                "earth",
                entity_id="new_moon",
                values={
                    "mass": "1:MMoon",
                    "density": "3300",
                    "albedo_bond": "0.11",
                    "albedo_gemoetric": "0.12",
                },
            )
            self.assertIn("new_moon", earth.moons)
            self.assertGreater(earth.max_total_tidal_forces, before)

    def test_a_new_orbit_joins_its_parents_list(self):
        with computed():
            sh.services.CreateService(ask=scripted(strategy="add")).create(
                "Orbit",
                "sol",
                entity_id="far_orbit",
                values={"semi_major_axis": "5.2:ASol"},
            )
            self.assertIn("far_orbit", sh.god.summons("sol").orbits)


class Conflicts(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def test_replacing_a_companion_reuses_its_id(self):
        """So the body ends up with exactly one, not an orphan plus a new
        one -- god.summons_companion returns the first match, and two would
        be a world quietly disagreeing with itself.
        """
        with computed():
            entity = sh.services.CreateService(ask=scripted(conflict="replace")).create(
                "Atmosphere", "earth", values=ATMOSPHERE
            )
            self.assertEqual(entity._id, "earth_atmosphere")
            self.assertEqual(len(sh.god.summons_all_of_type(sh.models.Atmosphere)), 1)

    def test_declining_to_replace_leaves_the_original(self):
        with computed():
            service = sh.services.CreateService(ask=scripted(conflict="abort"))
            with self.assertRaises(sh.core.exceptions.EntityAlreadyExistsError):
                service.create("Atmosphere", "earth", values=ATMOSPHERE)
            self.assertEqual(len(sh.god.summons_all_of_type(sh.models.Atmosphere)), 1)

    def test_an_orbit_collision_asks_and_retries(self):
        with computed():
            orbit = sh.services.CreateService(ask=scripted(strategy="add")).create(
                "Orbit",
                "sol",
                entity_id="second_orbit",
                values={"semi_major_axis": "1.5:ASol"},
            )
            self.assertEqual(orbit._id, "second_orbit")
            self.assertEqual(len(sh.god.summons_all_of_type(sh.models.Orbit)), 3)

    def test_a_free_orbit_is_offered_before_making_another(self):
        """Otherwise a world fills up with orbits no body ever occupies."""
        with computed():
            service = sh.services.CreateService(
                ask=scripted(strategy="add", semi_major_axis="1.5:ASol")
            )
            free = service.create(
                "Orbit",
                "sol",
                entity_id="vacant",
                values={"semi_major_axis": "1.5:ASol"},
            )
            self.assertEqual(
                [o._id for o in service._unoccupied_orbits("sol")], [free._id]
            )


class Refusals(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)

    def test_a_taken_id_is_refused_rather_than_overwritten(self):
        """god.creates writes straight into the registry, so a typo would
        delete an entity instead of reporting a collision.
        """
        with computed():
            with self.assertRaises(sh.core.exceptions.EntityAlreadyExistsError):
                sh.services.CreateService(ask=scripted()).create(
                    "Biosphere", "earth", entity_id="sol"
                )

    def test_a_field_the_type_lacks_is_refused(self):
        """The loader ignores unrecognised keys on purpose -- that is what
        lets a full export re-load. A value typed at a CLI is the opposite
        case: it is a typo, and dropping it would create the entity with a
        default nobody chose.
        """
        with computed():
            with self.assertRaises(sh.core.exceptions.UnknownFieldError):
                sh.services.CreateService(ask=scripted()).create(
                    "Biosphere", "earth", values={"masss": 5}
                )

    def test_refuse_to_ask_reports_what_it_needed(self):
        """The default asker, and what an HTTP caller or a pipeline gets."""
        with self.assertRaises(
            sh.core.exceptions.AdditionalInputRequiredError
        ) as caught:
            sh.services.refuse_to_ask([{"name": "strategy", "question": "which one?"}])
        self.assertEqual(
            [q["name"] for q in caught.exception.details["questions"]], ["strategy"]
        )
        self.assertIn("which one?", str(caught.exception))

    def test_an_answer_that_was_never_offered_is_refused(self):
        """A pre-seeded answer skips the menu that would have validated it,
        so --answer strategy=bogus would otherwise reach create_single_orbit
        and die as a bare ValueError, i.e. a 500.
        """
        service = sh.services.InteractionService(answers={"strategy": "bogus"})
        with self.assertRaises(sh.core.exceptions.InvalidAnswerError):
            service.ask(
                [{"name": "strategy", "question": "?", "options": {"add": "add"}}]
            )

    def test_a_pre_answered_run_needs_no_terminal(self):
        """The terminal check is per *unanswered* question, not up front."""
        with mock.patch("sys.stdin.isatty", return_value=False):
            answered = sh.services.InteractionService(answers={"strategy": "add"}).ask(
                [{"name": "strategy", "question": "?", "options": {"add": "add"}}]
            )
        self.assertEqual(answered, {"strategy": "add"})
