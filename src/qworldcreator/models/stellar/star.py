from dataclasses import dataclass, field
from qworldcreator.models.existence import Object
from qworldcreator.models.stellar.planet import Planet
from qworldcreator.naturedynamics.naturedynamics.astrophysics import stellar


@dataclass(kw_only=True)
class Star(Object):
    planets: list[Planet] = field(default_factory=list)
    age: float = 0.0
    temperature: float = field(init=False)
    luminosity: float = field(init=False)
    max_age: float = field(init=False)
    habitable_zone: tuple[float, float] = field(init=False)
    supports_earthlike_life: bool = field(init=False)

    # TODO Maybe give this its own function called refresh or something
    def __post_init__(self):
        self.temperature: float = stellar.virial_temperature(self.mass, self.radius)
        self.luminosity: float = stellar.stellar_luminosity(
            self.mass, self.temperature, self.radius
        )
        # density: float
        self.max_age: float = stellar.main_sequence_lifetime(self.mass)
        self.habitable_zone: tuple[float] = self.calc_habitable_zone()
        self.supports_earthlike_life: bool = self.calc_earthlike_life_support()

    def calc_earthlike_life_support(self) -> bool:
        if not (0.5 <= self.mass <= 1.4):
            return False
        return self.age >= 3.5

    def calc_habitable_zone(self) -> tuple:
        return (
            round((self.luminosity / 1.1) ** 0.5, 4),
            round((self.luminosity / 0.53) ** 0.5, 4),
        )
