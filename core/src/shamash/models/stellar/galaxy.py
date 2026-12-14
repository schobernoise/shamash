import math
from dataclasses import dataclass, field

import shamash as sh

KPC = sh.utils.units.LengthUnit.KPC
SPIRALS = ("Sa", "Sab", "Sb", "Sbc", "Sc", "Scd", "Sd")
HUBBLE_TYPES = ("E", "S0", *SPIRALS, *("SB" + t[1:] for t in SPIRALS), "Irr")


def coordinate(axis: str):
    return field(
        default=0.0,
        metadata={
            # the Local Group is about 3 Mpc across: McConnachie 2012, https://doi.org/10.1088/0004-6256/144/1/4
            "plausible": sh.utils.span(-1500, 1500, KPC),
            "si_unit": sh.utils.units.LengthUnit.M,
            "export_unit": KPC,
            "docs": "Galaxy/galaxy-position",
            "description": "The galaxy's {} coordinate in the stellar "
            "neighbourhood, in kpc. The Local Group's Milky Way sits at the "
            "origin.".format(axis),
        },
    )


@dataclass(kw_only=True, repr=False)
class Galaxy(sh.models.Metaphysical, sh.models.Physical):
    mass: float = field(
        metadata={
            # Segue 1, 340 MSol (McConnachie 2012, https://doi.org/10.1088/0004-6256/144/1/4), to the largest ellipticals (unverified)
            "plausible": sh.utils.span(3e2, 1e13, sh.utils.units.MassUnit.MSOL, "log"),
            "si_unit": sh.utils.units.MassUnit.KG,
            "export_unit": sh.utils.units.MassUnit.MSOL,
            "required": True,
            "description": "The mass of the galaxy's stars, in solar masses. "
            "The Milky Way holds about 6e10 M☉.",
        }
    )
    morphology: str = field(
        default="Sbc",
        metadata={
            "choices": tuple((kind, kind) for kind in HUBBLE_TYPES),
            "description": "The galaxy's Hubble type: E elliptical, S0 "
            "lenticular, Sa to Sd spirals from tightly to loosely wound, SB "
            "the same with a bar, Irr irregular.",
        },
    )
    spiral_arms: int = field(
        default=2,
        metadata={
            "plausible": (1, 6, "linear"),
            "description": "How many spiral arms the galaxy has. Only a "
            "spiral's drawing uses it.",
        },
    )
    scale_length: float | None = field(
        default=None,
        metadata={
            # the Milky Way's 2.6 kpc sits mid-range (Bland-Hawthorn & Gerhard 2016, https://doi.org/10.1146/annurev-astro-081915-023441); the ends unverified
            "plausible": sh.utils.span(0.3, 20, KPC, "log"),
            "si_unit": sh.utils.units.LengthUnit.M,
            "export_unit": KPC,
            "description": "The radius over which the disc's stars thin out "
            "by a factor of e. The Milky Way: 2.6 kpc. Optional -- only the "
            "surface density at a star needs it.",
        },
    )
    x: float = coordinate("x")
    y: float = coordinate("y")
    z: float = coordinate("z")

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="Ids of the Stars whose parent_galaxy is this galaxy.",
    )
    def solar_systems(self) -> list[str]:
        return [
            star._id
            for star in sh.god.summons_all_of_type(sh.models.Star)
            if star.parent_galaxy == self._id
        ]

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=KPC,
        description="Straight-line distance to the galaxy the world's solar "
        "systems are in.",
    )
    def distance_from_home(self) -> float:
        return math.dist(self.position(), self.home().position())

    def position(self) -> tuple[float, float, float]:
        return (self.x, self.y, self.z)

    def home(self):
        homes = [
            galaxy
            for galaxy in sh.god.summons_all_of_type(Galaxy)
            if galaxy.solar_systems
        ]
        if len(homes) != 1:
            raise sh.core.exceptions.MissingModelDataError(
                self._id,
                ["one galaxy holding the solar systems, not {}".format(len(homes))],
                kind="a home galaxy",
            )
        return homes[0]
