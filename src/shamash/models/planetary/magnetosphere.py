from dataclasses import dataclass, field

import shamash as sh
from naturedynamics.astrophysics import magnetism


@dataclass(kw_only=True, repr=False)
class Magnetosphere(sh.models.Metaphysical):
    """The cavity a body's magnetic field carves out of its star's wind.

    The dynamo itself lives on the parent body (`Planet.magnetic_moment` and
    the surface field it implies); this class is only the external structure
    that follows from balancing that field against the wind.

    Two of the four boundaries are real physics and two are fitted ratios.
    The magnetopause comes out of a genuine pressure balance and lands at
    9.6 planetary radii for Earth against an observed ~10. The bow shock,
    magnetosheath and magnetotail all hang off it through empirical
    solar-system multipliers held in naturedynamics.constants -- useful, but
    calibration rather than derivation, and the model's weakest part.
    """

    parent_moon_or_planet: str = field(
        metadata={
            "required": True,
            "parent_needs": ("parent_star", "magnetic_moment"),
            "description": "Id of the body this magnetosphere shields. "
            "Needs the body's own dynamo (magnetic_moment) and its "
            "parent_star's mass_loss_rate/wind_velocity -- a star with "
            "no wind data raises MissingModelDataError.",
        }
    )

    def _body_and_star(self):
        """The parent body and the star it orbits.

        A Moon parent has no parent_star, so a moon's magnetosphere raises
        AttributeError -- the same limitation Atmosphere.temperature has.
        """
        body = sh.god.summons(self.parent_moon_or_planet)
        return body, sh.god.summons(body.parent_star)

    def _require_wind(self, star) -> None:
        """Raise unless the star carries the wind data the standoff needs."""
        missing = [
            name
            for name in ("mass_loss_rate", "wind_velocity")
            if getattr(star, name) is None
        ]
        if missing:
            raise sh.core.exceptions.MissingModelDataError(
                star._id, missing, kind="stellar wind data"
            )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.DensityUnit.KG_M3,
        export_unit=sh.utils.units.DensityUnit.KG_M3,
        description="Stellar wind density at the body's mean orbital "
        "distance, from mass continuity. Solar values: 6.7 particles/cm³ "
        "at 1 AU against a real ~7.",
    )
    def stellar_wind_density(self) -> float:
        """Wind density (kg/m^3) at the body's orbit, from mass continuity.

        Uses the orbital *mean* distance rather than the (perihelion,
        aphelion) pair the rest of the repo carries, matching the choice
        Biosphere.surface_irradiance() makes: one magnetosphere, not two.
        Solar values give 6.7 particles/cm^3 at 1 AU against a real ~7.
        """
        body, star = self._body_and_star()
        self._require_wind(star)
        orbit = sh.god.summons(body.parent_orbit)
        mean_distance = (orbit.perihelion_distance + orbit.aphelion_distance) / 2.0
        return magnetism.stellar_wind_density(
            star.mass_loss_rate, star.wind_velocity, mean_distance
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.PressureUnit.PA,
        export_unit=sh.utils.units.PressureUnit.PA,
        description="Ram pressure the wind exerts head-on (ρ·v²) -- what "
        "magnetopause_standoff balances against the planet's own "
        "magnetic pressure.",
    )
    def stellar_wind_pressure(self) -> float:
        """Ram pressure (Pa) the wind exerts head-on, rho*v^2."""
        _, star = self._body_and_star()
        self._require_wind(star)
        return magnetism.stellar_wind_pressure(
            self.stellar_wind_density, star.wind_velocity
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.REARTH,
        description="Subsolar magnetopause distance -- where the "
        "planet's dipole magnetic pressure matches the wind's ram "
        "pressure. The only genuinely-derived boundary here; every other "
        "one hangs off this as a fitted multiplier. Earth: 9.6 planetary "
        "radii against an observed ~10.",
    )
    def magnetopause_standoff(self) -> float:
        """Subsolar magnetopause distance (m) from the body's centre.

        Where the dipole's magnetic pressure matches the wind's ram
        pressure. Real physics, and the number every other boundary here is
        derived from. Earth: 9.6 planetary radii against an observed ~10.
        """
        body, star = self._body_and_star()
        self._require_wind(star)
        return magnetism.magnetopause_standoff(
            body.surface_magnetic_field_equatorial,
            body.radius,
            self.stellar_wind_density,
            star.wind_velocity,
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.REARTH,
        description="Where the solar wind first goes subsonic, ahead of "
        "the magnetopause. An empirical 1.3x the standoff, not a "
        "derived quantity. Earth: 12.5 planetary radii against an "
        "observed ~13.",
    )
    def bow_shock_distance(self) -> float:
        """Bow shock distance (m), where the wind first goes subsonic.

        An empirical 1.3x the standoff, not a derived quantity. Earth: 12.5
        planetary radii against an observed ~13.
        """
        return magnetism.bow_shock_distance(self.magnetopause_standoff)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.REARTH,
        description="Thickness of the shocked-wind layer between the "
        "bow shock and the magnetopause: bow_shock_distance minus "
        "magnetopause_standoff.",
    )
    def magnetosheath_thickness(self) -> float:
        """Shocked-wind layer (m) between bow shock and magnetopause."""
        return self.bow_shock_distance - self.magnetopause_standoff

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.REARTH,
        description="How far the magnetosphere's antisunward tail "
        "stretches. The loosest number in this model -- a fixed "
        "multiple of the standoff; real tails are observed over a wide "
        "range with no agreed endpoint even for Earth's own.",
    )
    def magnetotail_length(self) -> float:
        """Antisunward tail length (m). The loosest number here by far.

        A fixed multiple of the standoff; real tails are observed over a
        wide range and Earth's has no agreed endpoint.
        """
        return magnetism.magnetotail_length(self.magnetopause_standoff)

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="Whether the magnetopause clears the body's surface. "
        "False means the wind strikes the atmosphere directly, as at "
        "Venus and Mars -- the case where an atmosphere erodes rather "
        "than persists.",
    )
    def shielded(self) -> bool:
        """Whether the magnetopause clears the body's surface.

        False means the wind strikes the atmosphere directly, as at Venus
        and Mars -- the case where an atmosphere erodes rather than
        persists. Dimensionless, so it exports plain.
        """
        body, _ = self._body_and_star()
        return self.magnetopause_standoff > body.radius
