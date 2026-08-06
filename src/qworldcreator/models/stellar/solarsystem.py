from dataclasses import dataclass, field
from qworldcreator.models.god import god

@dataclass(kw_only=True, repr=False)
class SolarSystem:
    star: str # Is a requirement for a Solar System! 


    @property
    def habitable_zone(self) -> tuple[float, float]:
        star = god.summons(self.star)
        return (
            round((star.luminosity / 1.1) ** 0.5, 4),
            round((star.luminosity / 0.53) ** 0.5, 4),
        )

    @property
    def star_supports_earthlike_life(self) -> bool:
        if not (0.5 <= self.mass <= 1.4):
            return False
        return self.age >= 3.5

    def add_star(self):

