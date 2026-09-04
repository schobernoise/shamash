import math
from dataclasses import dataclass, field

import shamash as sh
from naturedynamics import constants as nd_constants
from naturedynamics.astrophysics import (
    photometry,
    planetary,
    stellar,
)

# NOTE: do not import shamash.services.celestial here. models/__init__
# imports this module, so a service import at module level closes the cycle
# models -> star -> services.celestial -> models. CelestialService was
# imported here but never used; if a star ever needs it, import it inside
# the function that uses it (as orbit.orbital_distance_unit does for Star).


@dataclass(kw_only=True, repr=False)
class Star(sh.models.Object):
    """A star. Required inputs are marked in each field's metadata."""

    mass: float = field(
        metadata={
            "si_unit": sh.utils.units.MassUnit.KG,
            "export_unit": sh.utils.units.MassUnit.MSOL,
            "required": True,
            "description": "The star's mass, in solar masses (Sol = 1 M☉). "
            "Drives every other stellar property.",
        }
    )
    current_age: float = field(
        metadata={
            "si_unit": sh.utils.units.TimeUnit.S,
            "export_unit": sh.utils.units.TimeUnit.GYR,
            "required": True,
            "description": "How far along the star's main-sequence lifetime "
            "it is. Must stay below max_age.",
        }
    )

    # Stellar wind, for magnetosphere calculations. Optional like the planet's
    # core fields: a star without them is still a valid star, and only the
    # magnetopause needs them. No unit enum exists for a mass loss rate
    # (kg/s), so it stays undeclared and exports plain.
    mass_loss_rate: float | None = field(
        default=None,
        metadata={
            "description": "How much mass the star's wind carries away, "
            "in kg/s. Sol ≈ 1.26e9 kg/s. Optional -- only "
            "Planet.magnetic_moment's magnetopause calculation needs it; "
            "everything else works without a modelled wind."
        },
    )
    wind_velocity: float | None = field(
        default=None,
        metadata={
            "si_unit": sh.utils.units.VelocityUnit.M_S,
            "export_unit": sh.utils.units.VelocityUnit.M_S,
            "description": "Speed of the stellar wind. Sol ≈ 400 km/s. "
            "Optional, like mass_loss_rate -- only needed for a planet's "
            "magnetopause standoff distance.",
        },
    )

    planets: list[str] = field(
        default_factory=list,
        metadata={
            "description": "Ids of the Planets orbiting this star. "
            "Informational only -- a Planet finds its own star via "
            "parent_star, not the other way around, so this list is "
            "never consulted by any calculation."
        },
    )
    orbits: list[str] = field(
        default_factory=list,
        metadata={
            "description": "Ids of the Orbits around this star. Same "
            "informational role as planets -- an Orbit points at its "
            "parent via parent_celestial_object, which is what's actually "
            "used."
        },
    )

    # We are going with Artifexian's simplified calculation here, to stay light on dependencies.
    # There is a Python Package that incorporates Star Evolution Grid Models,
    # Look Here: https://isochrones.readthedocs.io/en/latest/starmodel.html#Defining-a-star-model
    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.RSOL,
        description="The star's radius. Computed from mass via Artifexian's "
        "simplified main-sequence relation, not an input.",
    )
    def radius(self) -> float:
        """Radius (m) from mass (kg), via Artifexian's main-sequence relation.

        The relation is R/R_sun = (M/M_sun)^k -- a **ratio in and a ratio
        out** -- so mass converts to solar masses first and the result
        converts back to meters. Handing it kilograms directly puts every
        star above the M < 1 branch (1.99e30 is not < 1.0) and returns ~1e17
        "meters", which drives temperature to 0.35 K, star_color to black and
        star_class to a raise. Sol lands at 1.000 RSol / 5771 K against a
        real 5772 K; accuracy degrades at the ends of the main sequence
        (0.5 MSol gives 4152 K against a real ~3800), which is the simplified
        relation being simplified, not a bug.
        """
        mass_solar = self.mass / nd_constants.SOLAR_MASS
        exponent = 0.8 if mass_solar < 1.0 else 0.57
        return mass_solar**exponent * nd_constants.SOLAR_RADIUS

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.PowerUnit.W,
        export_unit=sh.utils.units.PowerUnit.W,
        description="How much light the star emits, computed from its mass "
        "and age. Sol = 1 L☉ = 3.846e26 W.",
    )
    def luminosity(self) -> float:
        """Luminosity (W) from mass (kg), temperature (K), and radius (m)."""
        return stellar.stellar_luminosity_by_age(self.mass, self.current_age)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TemperatureUnit.K,
        export_unit=sh.utils.units.TemperatureUnit.K,
        description="The star's effective surface temperature, computed "
        "from its luminosity and radius.",
    )
    def temperature(self) -> float:
        """Temperature (K) from mass (kg) and radius (m)."""
        return stellar.effective_temperature(
            luminosity=self.luminosity, radius=self.radius
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TemperatureUnit.K,
        export_unit=sh.utils.units.TemperatureUnit.K,
        description="Core temperature via the virial theorem. A leaf "
        "value -- nothing downstream (luminosity, magnitude, "
        "habitable_zone) consumes it. Sol reads 1.155e7 K against a real "
        "~1.57e7 K.",
    )
    def core_temperature(self) -> float:
        """Virial temperature (K) from mass (kg) and radius (m)."""
        return stellar.virial_temperature(self.mass, self.radius)

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="A blackbody-to-sRGB approximation of the star's "
        "colour, from its temperature. Exports as [[r,g,b], \"#hex\"]. "
        "Sol: #FFF1EA.",
    )
    def star_color(self) -> float:
        """Approximate (R, G, B) and Hex color from this star's temperature (K)."""
        return stellar.perceived_color(temperature=self.temperature)

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="Spectral classification (letter + subclass number, "
        "e.g. G2.9) from temperature alone, by matching against known "
        "class temperature ranges. Sol = G2.9.",
    )
    def star_class(self) -> tuple[nd_constants.STARCLASS, float]:
        for star_class, (high, low) in nd_constants.CLASS_TEMP_RANGES.items():
            if low <= self.temperature <= high:
                fraction = (high - self.temperature) / (high - low)
                subclass = round(fraction * 10, 1)
                return star_class, subclass
        raise ValueError(
            f"Temperature {self.temperature:.0f}K is outside supported range"
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TimeUnit.S,
        export_unit=sh.utils.units.TimeUnit.GYR,
        description="How long the star stays on the main sequence, "
        "computed from mass. current_age must stay below this.",
    )
    def max_age(self) -> float:
        """Main-sequence lifetime (s) from mass (kg).

        naturedynamics.stellar.main_sequence_lifetime returns years, but
        every duration stored on this model (e.g. current_age) is in
        seconds — converted here via naturedynamics.constants
        .EARTH_ORBITAL_PERIOD (seconds/year) so max_age and current_age
        stay directly comparable.
        """
        return (
            stellar.main_sequence_lifetime(self.mass)
            * nd_constants.EARTH_ORBITAL_PERIOD
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.DensityUnit.KG_M3,
        export_unit=sh.utils.units.DensityUnit.KG_M3,
        description="Mean density, from mass and (computed) radius, "
        "treating the star as a uniform sphere. Sol = 1408 kg/m³.",
    )
    def density(self) -> float:
        """Mean density (kg/m^3) from mass (kg) and radius (m), sphere volume."""
        return planetary.density_from_mass_radius(self.mass, self.radius)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.MAG,
        export_unit=sh.utils.units.IdentityUnit.MAG,
        description="(Bolometric) absolute magnitude: how bright the star "
        "would appear from 10 parsecs away. More negative = brighter. "
        "Sol ≈ 4.83.",
    )
    def magnitude(self) -> float:
        """Absolute magnitude, from luminosity (W) vs solar luminosity (W).

        naturedynamics.constants.SOLAR_ABSOLUTE_MAGNITUDE is the fixed
        calibration point of the magnitude scale (a defined reference,
        not derivable from other physical constants).
        """
        return photometry.absolute_magnitude(
            self.luminosity,
            nd_constants.SOLAR_LUMINOSITY,
            nd_constants.SOLAR_ABSOLUTE_MAGNITUDE,
        )

    # TODO This must produce logging WARNING if no Habitable Zone is set
    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.ASOL,
        description="The distance range (inner, outer) where a planet "
        "receives Earth-like levels of stellar heating.",
    )
    def habitable_zone(self) -> tuple[float, float]:
        """Conservative habitable zone bounds (m) from this star.

        Standard inverse-square-law formula, which takes luminosity in
        units of solar luminosity (self.luminosity is in watts, so it's
        divided by naturedynamics.constants.SOLAR_LUMINOSITY first) and
        naturally produces a result in AU — converted to meters here via
        naturedynamics.constants.ASTRONOMICAL_UNIT, like every other
        distance on this model, rather than being the one exception.
        """
        luminosity_lsun = self.luminosity / nd_constants.SOLAR_LUMINOSITY
        inner_au = (luminosity_lsun / 1.1) ** 0.5
        outer_au = (luminosity_lsun / 0.53) ** 0.5
        return (
            inner_au * nd_constants.ASTRONOMICAL_UNIT,
            outer_au * nd_constants.ASTRONOMICAL_UNIT,
        )

    # TODO This must also take habitable zone into account
    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="Whether this star could host an Earth-like biosphere "
        "at all: mass between 0.5 and 1.4 M☉, and at least 3.5 billion "
        "years old. Doesn't yet check habitable_zone itself -- see "
        "Planet.habitability for the fuller, per-planet picture.",
    )
    def star_supports_earthlike_life(self) -> bool:
        """Whether mass (kg) and current_age (s) fall in the range
        needed for earthlike-life-supporting stars: 0.5-1.4 solar masses
        (mass is compared in units of naturedynamics.constants.SOLAR_MASS)
        and old enough (>= 3.5 billion years) for life to have evolved."""
        mass_msun = self.mass / nd_constants.SOLAR_MASS
        if not (0.5 <= mass_msun <= 1.4):
            return False
        return self.current_age >= 3.5 * 1e9 * nd_constants.EARTH_ORBITAL_PERIOD

    # Relative properties, observer is required

    # TODO: Implement eccentricity, so distance can be calculated as a function
    def distances_from_orbit(self, observer_id) -> tuple[float]:
        """(Perihelion, aphelion) distance (m) to an Observer orbiting this star.

        Perihelion first — apparent_size/apparent_brightness/apparent_magnitude
        all map over this pair element-wise and inherit the ordering, so
        element 0 is always the closest/brightest/largest end.
        """
        observer = sh.god.summons(observer_id)
        if observer.parent_star == self._id:
            observing_orbit = sh.god.summons(observer.parent_orbit)
            return (
                observing_orbit.perihelion_distance,
                observing_orbit.aphelion_distance,
            )
        raise sh.core.exceptions.NoOrbitRelationError

    # def _distance_to(self, observer_id: str) -> float:
    #     """Straight-line distance (m) between this star and an observer.
    #
    #     observer_id: id of another registered Object (looked up via god).
    #     Both objects' `position` fields must be (x, y, z) tuples in meters.
    #     For now only observer on existing orbits can be calculated.
    #     """
    #     observer = sh.god.summons(observer_id)
    #     return math.dist(self.position, observer.position)

    def apparent_size(self, observer_id: str) -> tuple[float]:
        """Angular diameter (radians) as seen from observer_id in orbit,
        returns a tuple."""
        distances = self.distances_from_orbit(observer_id)
        return (
            photometry.angular_diameter(self.radius, distances[0]),
            photometry.angular_diameter(self.radius, distances[1]),
        )

    def apparent_brightness(self, observer_id: str) -> tuple[float]:
        """Flux (W/m^2) received at observer_id, via the inverse-square law."""
        distances = self.distances_from_orbit(observer_id)
        return (
            photometry.inverse_square_flux(self.luminosity, distances[0]),
            photometry.inverse_square_flux(self.luminosity, distances[1]),
        )

    def apparent_magnitude(self, observer_id: str) -> float:
        """Apparent magnitude at observer_id, via the distance modulus.

        distance is converted from meters to parsecs using
        naturedynamics.constants.PARSEC first.
        """
        distances_pc = [
            d / nd_constants.PARSEC for d in self.distances_from_orbit(observer_id)
        ]
        return (
            photometry.apparent_magnitude(self.magnitude, distances_pc[0]),
            photometry.apparent_magnitude(self.magnitude, distances_pc[1]),
        )
