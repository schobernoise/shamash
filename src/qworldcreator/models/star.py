from dataclasses import dataclass
import omniastro
from qworldcreator.models.base import Metadata
from qworldcreator.models.variable import Constant, Variable


@dataclass
class Star:
    metadata: Metadata
    planets: list[Planet]
    properties: StarProperties

    @dataclass
    class StarProperties:
        mass: Constant
        age: Constant
        luminosity: Luminosity
        radius: Radius
        density: Density
        temperature: Temperature
        max_age: MaxAge
        habitable_zone: HabitableZone
        supports_earthlike_life: bool

        @dataclass
        class Luminosity(Variable):
            def calculation(self, x: int) -> float:
                pass

        @dataclass
        class Radius(Variable):
            def calculation(self, x: int) -> float:
                pass

        @dataclass
        class Density(Variable):
            def calculation(self, x: int) -> float:
                pass

        @dataclass
        class Temperature(Variable):
            def calculation(self, x: int) -> int:
                pass

        @dataclass
        class MaxAge(Variable):
            def calculation(self, x: int) -> float:
                pass

        @dataclass
        class HabitableZone(Variable):
            def calculation(self, x: int) -> list[float]:
                pass
