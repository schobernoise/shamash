import math
from dataclasses import dataclass, field

import shamash as sh
from naturedynamics import constants as nd_constants
from naturedynamics.geophysics import convection

EARTH_RADIUS = 6.371e6
EARTH_CORE_RADIUS = 3.48e6
EARTH_GRAVITY = 9.81
EARTH_MANTLE_DENSITY = 4500.0
EARTH_MANTLE_MASS = 4.0e24
EARTH_MANTLE_VISCOSITY = 1e21
EARTH_TEMPERATURE_CONTRAST = 1300.0
EARTH_PLATE_SPEED = 50.0
EARTH_YIELD_STRESS = 100e6
CELL_ASPECT_RATIO = 1.5
LID_BREAKING_SHARE = 0.6


def _earth_heat_flow() -> float:
    return (
        convection.radiogenic_heat_production(convection.EARTH_AGE)
        * EARTH_MANTLE_MASS
        / (4 * math.pi * EARTH_RADIUS**2)
    )


def _rayleigh(density, gravity, contrast, depth, viscosity) -> float:
    return convection.rayleigh_number(
        density,
        gravity,
        nd_constants.MANTLE_THERMAL_EXPANSIVITY,
        contrast,
        depth,
        nd_constants.MANTLE_THERMAL_DIFFUSIVITY,
        viscosity,
    )


EARTH_MANTLE_DEPTH = EARTH_RADIUS - EARTH_CORE_RADIUS
EARTH_RAYLEIGH = _rayleigh(
    EARTH_MANTLE_DENSITY,
    EARTH_GRAVITY,
    EARTH_TEMPERATURE_CONTRAST,
    EARTH_MANTLE_DEPTH,
    EARTH_MANTLE_VISCOSITY,
)
EARTH_CONVECTIVE_STRESS = (
    EARTH_MANTLE_VISCOSITY * EARTH_PLATE_SPEED / EARTH_MANTLE_DEPTH
)


@dataclass(kw_only=True, repr=False)
class Tectonics(sh.models.Metaphysical):
    parent_moon_or_planet: str = field(
        metadata={
            "required": True,
            "parent_needs": ("core_radius", "mantle_density", "parent_star"),
            "description": "Id of the body whose mantle this describes. Needs "
            "the body's core (core_mass_fraction, core_density) for the "
            "mantle's depth and density, and its star for its age.",
        }
    )
    mantle_viscosity: float = field(
        default=EARTH_MANTLE_VISCOSITY,
        metadata={
            # Earth's upper to lowest mantle, https://arxiv.org/pdf/2602.02267, https://arxiv.org/pdf/1304.2909
            "plausible": sh.utils.span(1e20, 1e23, scale="log"),
            "si_unit": sh.utils.units.IdentityUnit.VISCOSITY,
            "export_unit": sh.utils.units.IdentityUnit.VISCOSITY,
            "description": "Mean viscosity of the convecting mantle. Earth's "
            "is about 1e21 Pa·s; a hotter or wetter mantle is runnier, and "
            "convects faster.",
        },
    )
    radiogenic_abundance: float = field(
        default=1.0,
        metadata={
            # thorium in solar twins, Unterborn 2015, https://arxiv.org/abs/1505.00280
            "plausible": sh.utils.span(0.59, 2.51),
            "description": "Uranium, thorium and potassium the body formed "
            "with, relative to Earth's: the heat that drives its mantle.",
        },
    )
    yield_stress: float = field(
        default=EARTH_YIELD_STRESS,
        metadata={
            # 400 MPa: a dry, Venus-like lithosphere (test_physics); 10 MPa chosen
            "plausible": sh.utils.span(10, 400, sh.utils.units.PressureUnit.MPA, "log"),
            "si_unit": sh.utils.units.PressureUnit.PA,
            "export_unit": sh.utils.units.PressureUnit.MPA,
            "description": "Stress at which the lithosphere breaks into "
            "plates. Earth's, weakened by water, is taken as 100 MPa; a dry "
            "lithosphere like Venus' is stronger and holds as one lid.",
        },
    )
    continental_fraction: float = field(
        default=0.3,
        metadata={
            "domain": sh.utils.span(0, 1),
            "description": "Share of the surface that is continent, standing "
            "above the sea in the generated terrain. Earth: about 0.3 (0.4 with "
            "the drowned continental shelves).",
        },
    )

    def _body(self):
        return sh.god.summons(self.parent_moon_or_planet)

    def _age_years(self) -> float:
        star = sh.god.summons(self._body().parent_star)
        return sh.utils.units.convert(
            star.current_age, sh.utils.units.TimeUnit.S, sh.utils.units.TimeUnit.YEAR
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.KM,
        description="Depth of the convecting mantle, from the surface to "
        "the core. Earth: 2890 km.",
    )
    def mantle_depth(self) -> float:
        body = self._body()
        return body.radius - body.core_radius

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.HEAT_PRODUCTION,
        export_unit=sh.utils.units.IdentityUnit.HEAT_PRODUCTION,
        description="Heat the mantle's uranium, thorium and potassium make "
        "per kg at the body's age (its star's). Earth today: 5.0e-12 W/kg, "
        "20 TW in all.",
        sources=(
            sh.utils.sources.TURCOTTE_SCHUBERT_2014,
            sh.utils.sources.MCDONOUGH_SUN_1995,
        ),
    )
    def radiogenic_heating(self) -> float:
        return convection.radiogenic_heat_production(
            self._age_years(), self.radiogenic_abundance
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TemperatureUnit.K,
        export_unit=sh.utils.units.TemperatureUnit.K,
        description="Temperature difference that drives the convection, "
        "where carrying the radiogenic heat out balances making it. "
        "Scaled from Earth's 1300 K.",
        sources=(sh.utils.sources.TURCOTTE_SCHUBERT_2014,),
    )
    def mantle_temperature_contrast(self) -> float:
        body = self._body()
        mantle_mass = body.mass - body.core_mass
        heat_flow = (
            self.radiogenic_heating * mantle_mass / (4 * math.pi * body.radius**2)
        )
        stiffness = (
            (self.mantle_viscosity / EARTH_MANTLE_VISCOSITY)
            * (EARTH_MANTLE_DENSITY * EARTH_GRAVITY)
            / (body.mantle_density * body.surface_gravity)
        )
        return (
            EARTH_TEMPERATURE_CONTRAST
            * (heat_flow / _earth_heat_flow()) ** 0.75
            * stiffness**0.25
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="How vigorously the mantle convects: buoyancy against "
        "viscosity and diffusion. Earth's is about 4e7; convection stops "
        "below about 1e3.",
        sources=(sh.utils.sources.TURCOTTE_SCHUBERT_2014,),
    )
    def rayleigh_number(self) -> float:
        body = self._body()
        return _rayleigh(
            body.mantle_density,
            body.surface_gravity,
            self.mantle_temperature_contrast,
            self.mantle_depth,
            self.mantle_viscosity,
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.IdentityUnit.FLUX,
        export_unit=sh.utils.units.IdentityUnit.FLUX,
        description="Heat flowing out of the mantle through the surface, "
        "by boundary-layer scaling. Earth: about 60 mW/m², against a "
        "measured ~70 from the mantle.",
        sources=(sh.utils.sources.TURCOTTE_SCHUBERT_2014,),
    )
    def surface_heat_flux(self) -> float:
        return convection.convective_heat_flux(
            nd_constants.MANTLE_THERMAL_CONDUCTIVITY,
            self.mantle_temperature_contrast,
            self.mantle_depth,
            convection.nusselt_number(self.rayleigh_number),
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.VelocityUnit.M_S,
        export_unit=sh.utils.units.VelocityUnit.MM_YR,
        description="Typical speed of the plates, scaled from Earth's "
        "50 mm/yr as the boundary-layer speed (κ/d)·Ra^(2/3).",
        sources=(sh.utils.sources.TURCOTTE_SCHUBERT_2014,),
    )
    def plate_speed(self) -> float:
        speed = (
            EARTH_PLATE_SPEED
            * (EARTH_MANTLE_DEPTH / self.mantle_depth)
            * (self.rayleigh_number / EARTH_RAYLEIGH) ** (2 / 3)
        )
        return sh.utils.units.convert(
            speed, sh.utils.units.VelocityUnit.MM_YR, sh.utils.units.VelocityUnit.M_S
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="Spherical-harmonic degree of the convection cells: how "
        "many rising-and-sinking pairs fit around the globe, for cells 1.5 "
        "times as wide as the mantle is deep. Earth: 5.",
    )
    def convection_degree(self) -> int:
        return convection.convection_degree(
            self._body().radius, self.mantle_depth, CELL_ASPECT_RATIO
        )

    # Moresi & Solomatov 1998, https://doi.org/10.1046/j.1365-246X.1998.00521.x
    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="'mobile lid' where the convection's stress breaks the "
        "lithosphere into plates, 'stagnant lid' where the lithosphere "
        "holds as one shell over it, as on Mars and Venus.",
        sources=(sh.utils.sources.MORESI_SOLOMATOV_1998,),
    )
    def tectonic_regime(self) -> str:
        speed = sh.utils.units.convert(
            self.plate_speed,
            sh.utils.units.VelocityUnit.M_S,
            sh.utils.units.VelocityUnit.MM_YR,
        )
        stress = self.mantle_viscosity * speed / self.mantle_depth
        driving = stress / EARTH_CONVECTIVE_STRESS
        resisting = self.yield_stress / EARTH_YIELD_STRESS
        return (
            "mobile lid"
            if driving >= LID_BREAKING_SHARE * resisting
            else "stagnant lid"
        )
