"""The loader/exporter contract: what round-trips, and how it refuses.

`to_dict` is the single source of the serialized form and `formats.render`
the only place that turns it into text, so these tests are what keeps the
CLI, the API and the file on disk describing the same world.
"""

import json
import math
import tempfile
import unittest
from pathlib import Path

import yaml

import shamash as sh
from tests.worlds import computed, quiet_logging, seed_world


class RoundTrips(unittest.TestCase):
    def test_export_writes_exactly_what_dumps_returns(self):
        """`-e` and `-p` must be byte-identical in every format."""
        with tempfile.TemporaryDirectory() as tmp:
            for fmt in sh.services.formats.FORMATS:
                with self.subTest(format=fmt), computed() as loader:
                    path = Path(tmp) / "world.{}".format(fmt)
                    loader.export(path, fmt=fmt)
                    self.assertEqual(
                        path.read_text(encoding="utf-8"), loader.dumps(fmt=fmt)
                    )

    def test_a_dump_reloads_to_an_identical_dump(self):
        """The dump is a superset of what load accepts -- it carries every
        computed property too -- and re-loading has to ignore the extras
        rather than choke on them.
        """
        for fmt in ("yaml", "json"):
            with self.subTest(format=fmt):
                with computed() as loader:
                    first = loader.dumps(fmt=fmt)
                with sh.god.scope():
                    reloaded = sh.services.Worldloader()
                    reloaded.loads(first)
                    self.assertEqual(reloaded.dumps(fmt=fmt), first)

    def test_json_is_parsed_as_json_not_as_yaml(self):
        """PyYAML follows YAML 1.1, where json.dumps's `5e-05` is a *string*.
        Handing JSON to the YAML parser therefore fails far downstream on a
        field nobody edited -- the app could not read back what it wrote.
        """
        with computed() as loader:
            as_json = loader.dumps(fmt="json")
        self.assertIn("e-05", as_json)  # the shape that trips YAML 1.1
        with sh.god.scope():
            sh.services.Worldloader().loads(as_json)
            # A float, not the string '5e-05' -- which is what PyYAML would
            # have produced, and which dies later as a type error.
            self.assertIsInstance(
                sh.god.summons("solar_stable_habitable_orbit").inclination, float
            )

    def test_csv_covers_every_dumped_key_and_adds_none(self):
        with computed() as loader:
            data = loader.to_dict()
            rows = loader.dumps(fmt="csv").splitlines()[1:]
        seen = {
            (row.split(",")[0], row.split(",")[2].split("[")[0].split(".")[0])
            for row in rows
        }
        wanted = {
            (entry["id"], key)
            for entry in data["world"]["entities"]
            for key in entry
            if key not in ("type", "id")
        }
        self.assertEqual(seen, wanted)

    def test_diagnostics_reports_what_the_dump_omits(self):
        """A property that raises is omitted, which is right for a file and
        a silent 200 over HTTP. `_unavailable` is the answer, and it is off
        by default so the byte-identity above still holds.
        """
        with computed(diagnostics=True) as loader:
            unavailable = {
                name
                for entry in loader.to_dict()["world"]["entities"]
                for name in entry.get("_unavailable", {})
            }
        self.assertEqual(unavailable, {"true_anomaly", "brightness"})


class NonFiniteFloats(unittest.TestCase):
    """json.dumps writes bare NaN/Infinity, which JSON.parse rejects outright,
    so one unbounded property would hand the frontend a body it cannot read
    at all. YAML has .nan/.inf and round-trips them, which is exactly why
    the CLI never noticed.
    """

    PAYLOAD = {"world": {"name": "", "description": "", "entities": [], "x": math.nan}}

    def test_json_maps_them_to_null(self):
        rendered = sh.services.formats.render(self.PAYLOAD, "json")
        self.assertIsNone(json.loads(rendered)["world"]["x"])

    def test_yaml_keeps_them(self):
        rendered = sh.services.formats.render(self.PAYLOAD, "yaml")
        self.assertTrue(math.isnan(yaml.safe_load(rendered)["world"]["x"]))


class DanglingParents(unittest.TestCase):
    """The two halves of one boundary, and the reason it is worth a test:
    a bad parent id fails in completely different ways depending on whether
    the lookup sits inside `_dump_entity`'s per-property guard.
    """

    def setUp(self):
        quiet_logging(self)

    def test_a_bad_parent_star_degrades_instead_of_raising(self):
        """The dump succeeds; the star-dependent properties simply go missing,
        and the loss spreads to everything that reaches the star *through*
        the planet -- its atmosphere, biosphere and magnetosphere.

        The exact count moves whenever the model grows a property, so this
        asserts the shape rather than a number.
        """
        world = seed_world(Planet={"parent_star": "no_such_star"})
        with computed(world, diagnostics=True) as loader:
            entries = {e["id"]: e for e in loader.to_dict()["world"]["entities"]}
        self.assertGreater(len(entries["earth"].get("_unavailable", {})), 5)
        for companion in ("earth_atmosphere", "earth_biosphere", "earth_magnetosphere"):
            with self.subTest(entity=companion):
                self.assertTrue(entries[companion].get("_unavailable"))

    def test_a_bad_orbit_parent_raises_from_the_dump(self):
        """`orbit.orbital_distance_unit` calls god.summons() to choose ASol
        or km, and it sits *outside* the per-property guard -- so this one
        fails the whole export, and over HTTP must be a 422 not a 500.
        """
        world = seed_world(Orbit={"parent_celestial_object": "no_such_body"})
        with self.assertRaises(sh.core.exceptions.EntityDoesNotExistError):
            with computed(world) as loader:
                loader.to_dict()


class MalformedWorlds(unittest.TestCase):
    """Everything that used to escape as a bare KeyError/TypeError, and one
    that used to travel as far as an arithmetic operation before dying.
    """

    CASES = {
        "unsigned exponent (the YAML 1.1 trap)": (
            "world:\n  entities:\n  - {type: Star, id: s, mass: 1.0e30, current_age: 1}\n",
            "InvalidValueError",
        ),
        "unit of the wrong dimension": (
            "world:\n  entities:\n  - {type: Star, id: s, mass: {value: 1, unit: km}, current_age: 1}\n",
            "InvalidUnitError",
        ),
        "unit belonging to no family": (
            "world:\n  entities:\n  - {type: Star, id: s, mass: {value: 1, unit: zz}, current_age: 1}\n",
            "InvalidUnitError",
        ),
        "required field absent": (
            "world:\n  entities:\n  - {type: Star, id: s}\n",
            "MissingRequiredFieldError",
        ),
        "unknown entity type": (
            "world:\n  entities:\n  - {type: Dragon, id: d}\n",
            "UnknownEntityTypeError",
        ),
        "entry with no id": (
            "world:\n  entities:\n  - {type: Star}\n",
            "MalformedWorldError",
        ),
        "entry that is not a mapping": (
            "world:\n  entities: [3]\n",
            "MalformedWorldError",
        ),
        "no entities list": ("world: {}\n", "MalformedWorldError"),
        "a bool where a number belongs": (
            "world:\n  entities:\n  - {type: Star, id: s, mass: true, current_age: 1}\n",
            "InvalidValueError",
        ),
    }

    def setUp(self):
        quiet_logging(self)

    def test_each_raises_its_documented_class(self):
        for label, (text, expected) in self.CASES.items():
            with self.subTest(world=label):
                with sh.god.scope():
                    with self.assertRaises(getattr(sh.core.exceptions, expected)):
                        sh.services.Worldloader().loads(text)

    def test_the_unsigned_exponent_error_says_so(self):
        """The message has to name the fix. This trap has already bitten the
        project's own seed world, and the symptom is a type error about a
        field the author never touched.
        """
        with sh.god.scope():
            with self.assertRaises(sh.core.exceptions.InvalidValueError) as caught:
                sh.services.Worldloader().loads(
                    self.CASES["unsigned exponent (the YAML 1.1 trap)"][0]
                )
        self.assertIn("e+", str(caught.exception))

    def test_an_unknown_species_names_them_all(self):
        world = seed_world(Atmosphere={"atm_composition": {"unobtainium": 5}})
        with self.assertRaises(sh.core.exceptions.UnknownSpeciesError):
            with computed(world):
                sh.god.summons("earth_atmosphere").atm_molar_mass

    def test_an_optional_field_may_be_absent(self):
        """None passes the number check: a planet with no modelled core is a
        valid planet, and it must still dump.
        """
        world = seed_world(Planet={"core_density": None})
        with computed(world) as loader:
            self.assertIn("core_density: null", loader.dumps())
