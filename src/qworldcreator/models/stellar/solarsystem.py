from dataclasses import dataclass
import omniastro
from qworldcreator.models.base import Metadata
from qworldcreator.models.star import Star


@dataclass(kw_only=True, repr=False)
class SolarSystem:
    stars: list[Star]

    @property
    def star_habitable_zone(self) -> tuple[float, float]:
        return (
            round((self.luminosity / 1.1) ** 0.5, 4),
            round((self.luminosity / 0.53) ** 0.5, 4),
        )

    # TODO This property must also take into account if it is a multi-star system
    @property
    def star_supports_earthlike_life(self) -> bool:
        if not (0.5 <= self.mass <= 1.4):
            return False
        return self.age >= 3.5
