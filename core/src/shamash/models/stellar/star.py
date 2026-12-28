import math
from dataclasses import dataclass, field

import shamash as sh
from naturedynamics import constants as nd_constants
from naturedynamics.astrophysics import (
    galactic,
    orbital,
    photometry,
    planetary,
    stellar,
)

# Mizuno 1980, https://doi.org/10.1143/PTP.64.544: past a critical core mass the
# envelope collapses onto the core and a giant forms; ~2-12 Earth masses with the
# envelope's opacity (read from papers citing it). 10 is the usual shorthand, and
# lets Uranus and Neptune count.
GAS_GIANT_MASS = 10 * nd_constants.EARTH_MASS
ASTEROID_BELT_RESONANCES = (1 / 4, 1 / 2)
KUIPER_BELT_RESONANCES = (3 / 2, 2)


@dataclass(kw_only=True, repr=False)
class Star(sh.models.Object):
    mass: float = field(
        metadata={
            # hydrogen-burning limit (unverified); Figer 2005, https://arxiv.org/abs/astro-ph/0503193
            "plausible": sh.utils.span(0.075, 150, sh.utils.units.MassUnit.MSOL, "log"),
            "si_unit": sh.utils.units.MassUnit.KG,
            "export_unit": sh.utils.units.MassUnit.MSOL,
            "required": True,
            "description": "The star's mass, in solar masses (Sol = 1 M☉). "
            "Drives every other stellar property.",
        }
    )
    current_age: float = field(
        metadata={
            # up to the age of the universe (unverified)
            "plausible": sh.utils.span(0, 13.8, sh.utils.units.TimeUnit.GYR),
            "si_unit": sh.utils.units.TimeUnit.S,
            "export_unit": sh.utils.units.TimeUnit.GYR,
            "required": True,
            "description": "How far along the star's main-sequence lifetime "
            "it is. Must stay below max_age.",
        }
    )

    mass_loss_rate: float | None = field(
        default=None,
        metadata={
            # 0.06 to 10 times Sol's 1.26e9 kg/s: Wood 2018, https://arxiv.org/abs/1809.01109
            "plausible": sh.utils.span(7.6e7, 1.26e10, scale="log"),
            "description": "How much mass the star's wind carries away, "
            "in kg/s. Sol ≈ 1.26e9 kg/s. Optional -- only "
            "Planet.magnetic_moment's magnetopause calculation needs it; "
            "everything else works without a modelled wind."
        },
    )
    wind_velocity: float | None = field(
        default=None,
        metadata={
            # Sol only: slow wind (Cranmer 2017) to the Ulysses peak,
            # https://www.esa.int/ESA_Multimedia/Images/2008/06/Solar_wind_speeds_measured_by_Ulysses
            "plausible": sh.utils.span(250, 860, sh.utils.units.VelocityUnit.KM_S),
            "si_unit": sh.utils.units.VelocityUnit.M_S,
            "export_unit": sh.utils.units.VelocityUnit.M_S,
            "description": "Speed of the stellar wind. Sol ≈ 400 km/s. "
            "Optional, like mass_loss_rate -- only needed for a planet's "
            "magnetopause standoff distance.",
        },
    )

    parent_galaxy: str | None = field(
        default=None,
        metadata={
            "parent_needs": ("solar_systems",),
            "description": "Id of the Galaxy this star is in. Optional -- a "
            "world without a stellar neighbourhood leaves it out.",
        },
    )
    galactic_radius: float | None = field(
        default=None,
        metadata={
            # out to the edge of the Milky Way's star-forming disc (unverified)
            "plausible": sh.utils.span(0, 50, sh.utils.units.LengthUnit.KPC),
            "si_unit": sh.utils.units.LengthUnit.M,
            "export_unit": sh.utils.units.LengthUnit.KPC,
            "description": "How far the star is from its galaxy's centre, "
            "in the disc's plane. The Sun: 8.178 kpc.",
        },
    )
    galactic_azimuth: float | None = field(
        default=None,
        metadata={
            "plausible": sh.utils.span(0, 360, sh.utils.units.AngleUnit.DEG),
            "si_unit": sh.utils.units.AngleUnit.RAD,
            "export_unit": sh.utils.units.AngleUnit.DEG,
            "description": "The star's direction from its galaxy's centre, "
            "from the galaxy's x axis. The Sun: 180°.",
        },
    )
    galactic_height: float | None = field(
        default=None,
        metadata={
            # thick-disc stars reach ~1 kpc: Bland-Hawthorn & Gerhard 2016, https://doi.org/10.1146/annurev-astro-081915-023441
            "plausible": sh.utils.span(-2000, 2000, sh.utils.units.LengthUnit.PC),
            "si_unit": sh.utils.units.LengthUnit.M,
            "export_unit": sh.utils.units.LengthUnit.PC,
            "description": "How far the star is above its galaxy's mid-plane. "
            "The Sun: 20.8 pc.",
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

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.RSOL,
        # the mass span through this relation: 0.097 RSol at 0.075 MSol, 47.4 at
        # 150 MSol past the end of its life
        plausible=sh.utils.span(0.09, 50, sh.utils.units.LengthUnit.RSOL, "log"),
        description="The star's radius, from its mass via a table of real "
        "dwarf stars, and its age: a star grows as it brightens. The Sun: "
        "0.85 R☉ at birth, 1 R☉ today, 1.37 R☉ at 10 billion years.",
        sources=(
            sh.utils.sources.PECAUT_MAMAJEK_2013,
            sh.utils.sources.SCHRODER_SMITH_2008,
        ),
    )
    def radius(self) -> float:
        return stellar.stellar_radius_by_age(
            self.mass, self.current_age / nd_constants.EARTH_ORBITAL_PERIOD
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.PowerUnit.W,
        export_unit=sh.utils.units.PowerUnit.W,
        # 1.5e-4 LSol (this relation at 0.075 MSol) to 6e6 LSol (R136a1, unverified);
        # a star near 150 MSol past the end of its life overshoots it
        plausible=sh.utils.span(5.7e22, 2.3e33, scale="log"),
        description="How much light the star emits, from its mass via a "
        "table of real dwarf stars, and its age: a star brightens as it "
        "lives. Sol = 1 L☉ = 3.828e26 W; 0.71 L☉ at birth, 1.89 L☉ at 10 "
        "billion years.",
        sources=(sh.utils.sources.PECAUT_MAMAJEK_2013, sh.utils.sources.GOUGH_1981),
    )
    def luminosity(self) -> float:
        return stellar.stellar_luminosity_by_age(
            self.mass, self.current_age / nd_constants.EARTH_ORBITAL_PERIOD
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TemperatureUnit.K,
        export_unit=sh.utils.units.TemperatureUnit.K,
        # 2055 K, this model at 0.075 MSol;
        # the hottest O dwarfs (Martins 2005, unverified), https://arxiv.org/abs/astro-ph/0503346
        plausible=sh.utils.span(2000, 45000, scale="log"),
        description="The star's effective surface temperature, computed "
        "from its luminosity and radius. It follows the mass alone: a star "
        "brightens by growing.",
    )
    def temperature(self) -> float:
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
        description="How long the star stays on the main sequence: the "
        "Sun's 10 billion years, scaled by mass over luminosity. "
        "current_age must stay below this.",
    )
    def max_age(self) -> float:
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
        return photometry.absolute_magnitude(
            self.luminosity,
            nd_constants.SOLAR_LUMINOSITY,
            nd_constants.SOLAR_ABSOLUTE_MAGNITUDE,
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.ASOL,
        description="The distance range (inner, outer) where a planet like "
        "Earth can keep liquid water: a runaway greenhouse inside it, the "
        "strongest CO₂ greenhouse too weak outside it. From the star's "
        "luminosity and temperature. Sol: 0.951-1.677 AU.",
        sources=(sh.utils.sources.KOPPARAPU_2014,),
    )
    def habitable_zone(self) -> tuple[float, float]:
        return stellar.habitable_zone(self.luminosity, self.temperature)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.ASOL,
        description="Where water ice condensed in the star's protoplanetary "
        "disk, from its luminosity (Hayashi 1981). Rocky worlds form inside "
        "it, gas giants beyond it. Sol ≈ 2.7 AU.",
        sources=(sh.utils.sources.HAYASHI_1981,),
    )
    def frost_line(self) -> float:
        return stellar.snow_line(self.luminosity)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.ASOL,
        description="The (inner, outer) edges of the asteroid belt: the "
        "innermost gas giant's 4:1 and 2:1 mean-motion resonances. Sol: "
        "2.06-3.28 AU from Jupiter. Needs a planet of at least 10 Earth "
        "masses.",
        sources=(sh.utils.sources.MIZUNO_1980,),
    )
    def asteroid_belt(self) -> tuple[float, float]:
        return self._belt(self._gas_giant_orbits()[0], ASTEROID_BELT_RESONANCES)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.ASOL,
        description="The (inner, outer) edges of the Kuiper belt: the "
        "outermost gas giant's 2:3 and 1:2 mean-motion resonances. Sol: "
        "39.4-47.7 AU from Neptune. Needs a planet of at least 10 Earth "
        "masses.",
        sources=(sh.utils.sources.MIZUNO_1980,),
    )
    def kuiper_belt(self) -> tuple[float, float]:
        return self._belt(self._gas_giant_orbits()[-1], KUIPER_BELT_RESONANCES)

    def _gas_giant_orbits(self) -> list:
        orbits = sorted(
            (
                sh.god.summons(planet.parent_orbit)
                for planet in sh.god.summons_all_of_type(sh.models.Planet)
                if planet.parent_star == self._id and planet.mass >= GAS_GIANT_MASS
            ),
            key=lambda orbit: orbit.semi_major_axis,
        )
        if not orbits:
            raise sh.core.exceptions.MissingModelDataError(
                self._id, ["a planet of at least 10 Earth masses"], kind="a gas giant"
            )
        return orbits

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.KPC,
        description="Straight-line distance to the centre of the star's galaxy.",
    )
    def galactic_centre_distance(self) -> float:
        radius, height = self._galactic_place("galactic_radius", "galactic_height")
        return math.hypot(radius, height)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TimeUnit.S,
        export_unit=sh.utils.units.TimeUnit.MYR,
        description="How long the star takes to orbit its galaxy's centre, "
        "at the rotation speed the galaxy's mass gives.",
        sources=(sh.utils.sources.MCGAUGH_2012,),
    )
    def galactic_year(self) -> float:
        (radius,) = self._galactic_place("galactic_radius")
        speed = galactic.baryonic_tully_fisher_velocity(self.galaxy().mass)
        return galactic.circular_orbit_period(radius, speed)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.SurfaceDensityUnit.KG_M2,
        export_unit=sh.utils.units.SurfaceDensityUnit.MSOL_PC2,
        description="Mass of stars per area of the galaxy's disc where the "
        "star is, from an exponential disc.",
        sources=(sh.utils.sources.FREEMAN_1970,),
    )
    def local_stellar_surface_density(self) -> float:
        (radius,) = self._galactic_place("galactic_radius")
        galaxy = self.galaxy()
        if galaxy.scale_length is None:
            raise sh.core.exceptions.MissingModelDataError(
                galaxy._id, ["scale_length"], kind="a disc"
            )
        return galactic.exponential_disc_surface_density(
            galaxy.mass, galaxy.scale_length, radius
        )

    def galaxy(self):
        if self.parent_galaxy is None:
            raise sh.core.exceptions.MissingModelDataError(
                self._id, ["parent_galaxy"], kind="a galaxy"
            )
        return sh.god.summons(self.parent_galaxy)

    def _galactic_place(self, *names) -> tuple:
        self.galaxy()
        missing = [name for name in names if getattr(self, name) is None]
        if missing:
            raise sh.core.exceptions.MissingModelDataError(
                self._id, missing, kind="a place in its galaxy"
            )
        return tuple(getattr(self, name) for name in names)

    @staticmethod
    def _belt(orbit, resonances) -> tuple[float, float]:
        inner, outer = resonances
        return (
            orbital.resonance_semi_major_axis(orbit.semi_major_axis, inner),
            orbital.resonance_semi_major_axis(orbit.semi_major_axis, outer),
        )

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
        mass_msun = self.mass / nd_constants.SOLAR_MASS
        if not (0.5 <= mass_msun <= 1.4):
            return False
        return self.current_age >= 3.5 * 1e9 * nd_constants.EARTH_ORBITAL_PERIOD

    def distances_from_orbit(self, observer_id) -> tuple[float]:
        observer = sh.god.summons(observer_id)
        if observer.parent_star == self._id:
            observing_orbit = sh.god.summons(observer.parent_orbit)
            return (
                observing_orbit.perihelion_distance,
                observing_orbit.aphelion_distance,
            )
        raise sh.core.exceptions.NoOrbitRelationError

    def apparent_size(self, observer_id: str) -> tuple[float]:
        distances = self.distances_from_orbit(observer_id)
        return (
            photometry.angular_diameter(self.radius, distances[0]),
            photometry.angular_diameter(self.radius, distances[1]),
        )

    def apparent_brightness(self, observer_id: str) -> tuple[float]:
        distances = self.distances_from_orbit(observer_id)
        return (
            photometry.inverse_square_flux(self.luminosity, distances[0]),
            photometry.inverse_square_flux(self.luminosity, distances[1]),
        )

    def apparent_magnitude(self, observer_id: str) -> float:
        distances_pc = [
            d / nd_constants.PARSEC for d in self.distances_from_orbit(observer_id)
        ]
        return (
            photometry.apparent_magnitude(self.magnitude, distances_pc[0]),
            photometry.apparent_magnitude(self.magnitude, distances_pc[1]),
        )
