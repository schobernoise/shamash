from dataclasses import dataclass, field
from qworldcreator.models.existence import Object
from qworldcreator.models.stellar.planet import Planet
from qworldcreator.naturedynamics.naturedynamics.astrophysics import stellar


@dataclass(kw_only=True, repr=False)
class Star(Object):
    planets: list[Planet] = field(default_factory=list)
    age: float = field(default_factory=float)

    @property
    def temperature(self) -> float:
        return stellar.virial_temperature(self.mass, self.radius)

    @property
    def luminosity(self) -> float:
        return stellar.stellar_luminosity(self.mass, self.temperature, self.radius)

    @property
    def max_age(self) -> float:
        return stellar.main_sequence_lifetime(self.mass)

    # TODO This must produce logging WARNING if no Habitable Zone is set
    @property
    def star_habitable_zone(self) -> tuple[float, float]:
        return (
            round((self.luminosity / 1.1) ** 0.5, 4),
            round((self.luminosity / 0.53) ** 0.5, 4),
        )

    # TODO This must also take habitable zone into account
    @property
    def star_supports_earthlike_life(self) -> bool:
        if not (0.5 <= self.mass <= 1.4):
            return False
        return self.age >= 3.5
