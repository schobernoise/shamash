from dataclasses import dataclass, field

import shamash as sh
from naturedynamics.astrophysics import planetary, stellar

ASOL = sh.utils.units.LengthUnit.ASOL
KM = sh.utils.units.LengthUnit.KM


def belt_span(asteroid) -> tuple:
    inner, outer = sh.god.summons(asteroid.parent_asteroid_belt).edges()
    return sh.utils.span(inner, outer)


@dataclass(kw_only=True, repr=False)
class AsteroidBelt(sh.models.Metaphysical):
    parent_star: str = field(
        metadata={
            "required": True,
            "parent_needs": ("planets",),
            "description": "Id of the Star whose belt this is. A star has "
            "one belt, and only with a gas giant: its edges are the "
            "innermost giant's 4:1 and 2:1 resonances.",
        }
    )

    def edges(self) -> tuple[float, float]:
        return sh.god.summons(self.parent_star).asteroid_belt

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=ASOL,
        description="The belt's inner edge, at the innermost gas giant's "
        "4:1 resonance. Sol: 2.06 AU.",
    )
    def inner_edge(self) -> float:
        return self.edges()[0]

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=ASOL,
        description="The belt's outer edge, at the innermost gas giant's "
        "2:1 resonance. Sol: 3.28 AU.",
    )
    def outer_edge(self) -> float:
        return self.edges()[1]


@dataclass(kw_only=True, repr=False)
class Asteroid(sh.models.Metaphysical):
    parent_asteroid_belt: str = field(
        metadata={
            "required": True,
            "parent_needs": ("inner_edge",),
            "description": "Id of the AsteroidBelt this asteroid circles in.",
        }
    )
    semi_major_axis: float = field(
        metadata={
            "plausible": belt_span,
            "si_unit": sh.utils.units.LengthUnit.M,
            "export_unit": ASOL,
            "required": True,
            "description": "Average distance from the star, in ASol. "
            "Must lie between the belt's edges.",
        }
    )
    eccentricity: float = field(
        default=0.1,
        metadata={
            "minimum": 0.0,
            "maximum": 0.99,
            # most main-belt asteroids lie below 0.3 (unverified)
            "plausible": sh.utils.span(0, 0.4),
            "description": "How elliptical the orbit is, 0 a circle.",
        },
    )
    radius: float = field(
        default=50_000.0,
        metadata={
            # 1 km to Ceres' 470 km (unverified)
            "plausible": sh.utils.span(1, 470, KM, "log"),
            "si_unit": sh.utils.units.LengthUnit.M,
            "export_unit": KM,
            "exclusive_minimum": 0.0,
            "description": "Mean radius, in km. Ceres, the largest: 470 km.",
        },
    )
    density: float = field(
        default=2000.0,
        metadata={
            # porous rubble piles to iron asteroids like Psyche (unverified)
            "plausible": sh.utils.span(1000, 7500, sh.utils.units.DensityUnit.KG_M3),
            "si_unit": sh.utils.units.DensityUnit.KG_M3,
            "export_unit": sh.utils.units.DensityUnit.KG_M3,
            "exclusive_minimum": 0.0,
            "description": "Mean density, in kg/m³. Rubble piles near 2000, "
            "metal-rich asteroids up to about 7500.",
        },
    )

    def star(self):
        return sh.god.summons(sh.god.summons(self.parent_asteroid_belt).parent_star)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.MassUnit.KG,
        export_unit=sh.utils.units.MassUnit.KG,
        description="Mass of a uniform sphere of the radius and density.",
    )
    def mass(self) -> float:
        return planetary.sphere_mass_from_radius_density(self.radius, self.density)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TimeUnit.S,
        export_unit=sh.utils.units.TimeUnit.YEAR,
        description="Time for one orbit around the star (Kepler's third law).",
    )
    def orbital_period(self) -> float:
        return planetary.kepler_third_law(self.semi_major_axis, self.star().mass)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=ASOL,
        description="Closest distance to the star.",
    )
    def perihelion_distance(self) -> float:
        return stellar.perihelion_distance(self.semi_major_axis, self.eccentricity)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=ASOL,
        description="Farthest distance from the star.",
    )
    def aphelion_distance(self) -> float:
        return stellar.aphelion_distance(self.semi_major_axis, self.eccentricity)

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="Whether the semi-major axis lies between the belt's "
        "edges. False when the belt moved after the asteroid was placed "
        "(its gas giant changed).",
    )
    def in_belt(self) -> bool:
        inner, outer = sh.god.summons(self.parent_asteroid_belt).edges()
        return inner <= self.semi_major_axis <= outer
