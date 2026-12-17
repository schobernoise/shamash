import math
from dataclasses import dataclass, field

import shamash as sh
from naturedynamics.astrophysics import orbital, planetary, stellar

ASOL = sh.utils.units.LengthUnit.ASOL
YEAR = sh.utils.units.TimeUnit.YEAR


@dataclass(kw_only=True, repr=False)
class Comet(sh.models.Metaphysical):
    parent_star: str = field(
        metadata={
            "required": True,
            "parent_needs": ("planets",),
            "description": "Id of the Star the comet circles. Listed in the "
            "star's asteroid belt when it has one, else in the Solar system "
            "lens.",
        }
    )
    perihelion: float = field(
        default=8.77e10,
        metadata={
            # sungrazers to the outer planets (unverified)
            "plausible": sh.utils.span(0.005, 40, ASOL, "log"),
            "si_unit": sh.utils.units.LengthUnit.M,
            "export_unit": ASOL,
            "exclusive_minimum": 0.0,
            "description": "Closest distance to the star, in ASol. Halley: "
            "0.586 AU.",
        },
    )
    eccentricity: float = field(
        default=0.967,
        metadata={
            "minimum": 0.0,
            "maximum": 0.999,
            "plausible": sh.utils.span(0.3, 0.999),
            "description": "How elliptical the orbit is; below 1, so the "
            "comet returns. Halley: 0.967.",
        },
    )
    argument_of_perihelion: float = field(
        default=0.0,
        metadata={
            "domain": sh.utils.span(0, 360, sh.utils.units.AngleUnit.DEG),
            "si_unit": sh.utils.units.AngleUnit.RAD,
            "export_unit": sh.utils.units.AngleUnit.DEG,
            "description": "Direction of perihelion seen from the star, "
            "0-360° counter-clockwise from the reference direction; it turns "
            "the orbit in the system's plane. Halley: 111°.",
        },
    )
    perihelion_time: float = field(
        default=0.0,
        metadata={
            "si_unit": sh.utils.units.TimeUnit.S,
            "export_unit": YEAR,
            "description": "When the comet first passes perihelion, in years "
            "after the star's formation; "
            "it returns every orbital_period after.",
        },
    )
    nucleus_radius: float = field(
        default=5_000.0,
        metadata={
            # 67P's 2 km to Hale-Bopp's 30 km (unverified)
            "plausible": sh.utils.span(0.5, 30, sh.utils.units.LengthUnit.KM, "log"),
            "si_unit": sh.utils.units.LengthUnit.M,
            "export_unit": sh.utils.units.LengthUnit.KM,
            "exclusive_minimum": 0.0,
            "description": "Radius of the nucleus, in km. Halley: about 5.5 km.",
        },
    )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=ASOL,
        description="Half the long axis of the orbit: perihelion / (1 - e).",
    )
    def semi_major_axis(self) -> float:
        return orbital.semi_major_axis_from_periapsis(
            self.perihelion, self.eccentricity
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=ASOL,
        description="Farthest distance from the star. Halley: 35 AU.",
    )
    def aphelion_distance(self) -> float:
        return stellar.aphelion_distance(self.semi_major_axis, self.eccentricity)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.TimeUnit.S,
        export_unit=YEAR,
        description="Time between returns (Kepler's third law). Halley: 76 years.",
    )
    def orbital_period(self) -> float:
        star = sh.god.summons(self.parent_star)
        return planetary.kepler_third_law(self.semi_major_axis, star.mass)

    def returns(self, start: float, end: float) -> list[float]:
        period = self.orbital_period
        first = (
            self.perihelion_time
            + math.ceil((start - self.perihelion_time) / period) * period
        )
        return [
            first + k * period for k in range(max(0, math.ceil((end - first) / period)))
        ]
