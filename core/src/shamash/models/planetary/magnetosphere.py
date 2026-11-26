import math
from dataclasses import dataclass, field

import shamash as sh
from naturedynamics.astrophysics import magnetism


# Heuristic: Artifexian's ovals are 3-6 deg wide; no primary source for a width found.
AURORAL_OVAL_WIDTH = math.radians(5.0)


@dataclass(kw_only=True, repr=False)
class Magnetosphere(sh.models.Metaphysical):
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

    magnetic_pole_offset: float = field(
        default=0.0,
        metadata={
            "domain": sh.utils.span(0, 180, sh.utils.units.AngleUnit.DEG),
            "si_unit": sh.utils.units.AngleUnit.RAD,
            "export_unit": sh.utils.units.AngleUnit.DEG,
            "description": "Angle between the magnetic dipole's north pole "
            "and the spin axis, 0-180°. Earth ≈ 9.4° (IGRF-13, 2020). 0 puts "
            "the magnetic poles on the geographic ones.",
        },
    )
    magnetic_pole_longitude: float = field(
        default=0.0,
        metadata={
            "domain": sh.utils.span(-180, 180, sh.utils.units.AngleUnit.DEG),
            "si_unit": sh.utils.units.AngleUnit.RAD,
            "export_unit": sh.utils.units.AngleUnit.DEG,
            "description": "Longitude the north magnetic pole leans towards, "
            "-180-180°. Earth ≈ -72.7° (IGRF-13, 2020), north of Canada. Only "
            "matters once magnetic_pole_offset is above 0°.",
        },
    )

    def _body_and_star(self):
        body = sh.god.summons(self.parent_moon_or_planet)
        return body, sh.god.summons(body.parent_star)

    def _require_wind(self, star) -> None:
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
        "one hangs off this as a fitted multiplier. Earth: 9.5 planetary "
        "radii against an observed ~10.",
    )
    def magnetopause_standoff(self) -> float:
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
        "derived quantity. Earth: 12.4 planetary radii against an "
        "observed ~13.",
    )
    def bow_shock_distance(self) -> float:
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
        body, _ = self._body_and_star()
        return self.magnetopause_standoff > body.radius

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AngleUnit.RAD,
        export_unit=sh.utils.units.AngleUnit.DEG,
        description="(lat, lon) where the magnetic dipole's northern axis "
        "meets the surface, from magnetic_pole_offset and "
        "magnetic_pole_longitude. Earth: 80.6°N 72.7°W.",
    )
    def north_magnetic_pole(self) -> tuple[float, float]:
        return (math.pi / 2 - self.magnetic_pole_offset, self.magnetic_pole_longitude)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AngleUnit.RAD,
        export_unit=sh.utils.units.AngleUnit.DEG,
        description="(lat, lon) of the southern magnetic pole: antipodal to "
        "north_magnetic_pole, since the field is a dipole. Earth: 80.6°S "
        "107.3°E.",
    )
    def south_magnetic_pole(self) -> tuple[float, float]:
        lat, lon = self.north_magnetic_pole
        return (-lat, lon + math.pi if lon <= 0 else lon - math.pi)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.AngleUnit.RAD,
        export_unit=sh.utils.units.AngleUnit.DEG,
        description="The auroral oval's (equatorward, poleward) edges in "
        "magnetic latitude, around both magnetic poles. The poleward edge is "
        "the last closed dipole field line, which crosses the equator at the "
        "magnetopause; the oval is a fixed 5° wide (Artifexian's 3-6°). "
        "Earth: 66.1-71.1° against an observed ~67° at midnight to ~76° at "
        "noon. Null for an unshielded body.",
        sources=(sh.utils.sources.POLAR_CAP_2025,),
    )
    def auroral_oval(self) -> tuple[float, float] | None:
        if not self.shielded:
            return None
        body, _ = self._body_and_star()
        poleward = math.pi / 2 - magnetism.polar_cap_colatitude(
            body.radius, self.magnetopause_standoff
        )
        return (poleward - AURORAL_OVAL_WIDTH, poleward)
